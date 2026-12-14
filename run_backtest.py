"""
run_backtest.py  -  tests every strategy honestly and writes a report.

Usually you don't run this directly: run_all.py does everything.
    python run_backtest.py data/binance_BTCUSDT_1h.csv
    python run_backtest.py --synthetic        # fake random prices (engine check)

Output:
    results/summary.json   (read by the dashboard and the paper trader)
    results/report.md      (plain-language report)
    results/equity_<strategy>.csv
"""
import json
import os
import sys

import config
import data
from synthetic import random_walk
from walkforward import walk_forward, benchmark, latest_pick
from strategies import STRATEGIES, settings_tried

RESULTS = config.RESULTS_DIR


def verdict(main, stressed, windows, spot_sharpe=None):
    """A strategy passes only if it clears ALL of these bars."""
    positive_windows = sum(w["test_return_pct"] > 0 for w in windows)
    checks = {
        "sharpe_at_least_0.8": bool(main["sharpe"] >= 0.8),
        "profitable_in_60pct_of_test_windows": bool(positive_windows >= 0.6 * len(windows)),
        "still_profitable_with_double_costs": bool(stressed["net_return_pct"] > 0),
        "drawdown_under_35pct": bool(main["max_drawdown_pct"] > -35),
    }
    if spot_sharpe is not None:
        # if simply holding the coin (spot, no funding) was better, the bot adds nothing
        checks["sharpe_above_spot_buy_and_hold"] = bool(main["sharpe"] > spot_sharpe)
    return ("EDGE" if all(checks.values()) else "NO EDGE"), checks


def test_strategy(df, name, spot_sharpe):
    """Walk-forward one strategy at normal, zero and double costs."""
    wf = walk_forward(df, name)
    free = walk_forward(df, name, cost_multiplier=0.0, chosen=wf["picks"])
    double = walk_forward(df, name, cost_multiplier=2.0, chosen=wf["picks"])
    label, checks = verdict(wf["stats"], double["stats"], wf["windows"], spot_sharpe)
    return wf, {
        "out_of_sample": wf["stats"],
        "zero_cost_return_pct": free["stats"]["net_return_pct"],
        "double_cost_return_pct": double["stats"]["net_return_pct"],
        "verdict": label, "checks": checks,
        "windows": wf["windows"],
    }


def leverage_table(df, name, picks):
    """
    Same strategy, same picks, different position sizes.
    Shows what leverage really does to the result (including liquidations).
    """
    rows = []
    for lev in config.FIXED_LEVERAGE_TESTS:
        r = walk_forward(df, name, chosen=picks, sizing="fixed", leverage=lev)["stats"]
        rows.append({"sizing": f"fixed {lev}x", **_lev_cols(r)})
    for risk in config.RISK_TESTS:
        for cap in config.LEVERAGE_CAPS:
            r = walk_forward(df, name, chosen=picks, sizing="risk",
                             risk_pct=risk, max_leverage=cap)["stats"]
            rows.append({"sizing": f"risk {risk:g}% per trade, cap {cap}x", **_lev_cols(r)})
    for vt in config.VOL_TESTS:
        r = walk_forward(df, name, chosen=picks, sizing="vol",
                         vol_target_pct=vt, max_leverage=max(config.LEVERAGE_CAPS))["stats"]
        rows.append({"sizing": f"volatility target {vt:g}%/yr, cap {max(config.LEVERAGE_CAPS)}x",
                     **_lev_cols(r)})
    return rows


def _lev_cols(s):
    return {k: s[k] for k in ("net_return_pct", "max_drawdown_pct", "sharpe", "trades",
                              "liquidations", "avg_leverage", "max_leverage_used",
                              "liq_before_stop_trades")}


def print_row(name, s, double_ret="", label=""):
    print(f"{name:22}{s['net_return_pct']:>11}{s['max_drawdown_pct']:>9}{s['sharpe']:>8}"
          f"{s['trades']:>8}{s['win_rate_pct']:>7}{double_ret:>10}  {label}")


def test_all(df, source, names=None, quiet=False):
    """Test every strategy (or just `names`) on one dataset. Returns the summary dict."""
    names = names or list(STRATEGIES)
    os.makedirs(RESULTS, exist_ok=True)
    # Two benchmarks:
    #   spot buy and hold = buy the coin and keep it (no funding). The one to beat.
    #   perp buy and hold = hold a 1x perpetual long, paying funding every 8 h.
    spot = benchmark(df.assign(funding_rate=0.0))
    perp = benchmark(df)
    summary = {"source": source,
               "from": str(df["time"].iloc[0].date()),
               "to": str(df["time"].iloc[-1].date()),
               "costs": {"taker_fee": config.TAKER_FEE,
                         "half_spread_bps": config.HALF_SPREAD_BPS,
                         "slippage_bps": config.SLIPPAGE_BPS,
                         "latency_s": config.LATENCY_SECONDS},
               "buy_and_hold": spot["stats"] if spot else None,
               "buy_and_hold_perp": perp["stats"] if perp else None,
               "settings_tried": settings_tried(),
               "strategies": {}, "_picks": {}}

    if not quiet:
        header = (f"{'strategy':22}{'return%':>11}{'maxDD%':>9}{'sharpe':>8}{'trades':>8}"
                  f"{'win%':>7}{'2x cost%':>10}  verdict")
        print(header)
        print("-" * len(header))
    spot_sharpe = spot["stats"]["sharpe"] if spot else None
    if spot and not quiet:
        print_row("spot buy & hold", spot["stats"], "", "benchmark to beat")
        print_row("perp buy & hold", perp["stats"], "", "pays funding")

    for name in names:
        wf, result = test_strategy(df, name, spot_sharpe)
        summary["strategies"][name] = result
        summary["_picks"][name] = wf["picks"]
        wf["equity"].to_csv(os.path.join(RESULTS, f"equity_{name}.csv"), header=["equity"])
        if not quiet:
            print_row(name, result["out_of_sample"], result["double_cost_return_pct"],
                      result["verdict"])
    return summary


def best_strategy(summary):
    """The passing strategy with the highest Sharpe, or (None, best non-passing one)."""
    ranked = sorted(summary["strategies"].items(),
                    key=lambda kv: kv[1]["out_of_sample"]["sharpe"], reverse=True)
    passing = [n for n, r in ranked if r["verdict"] == "EDGE"]
    return (passing[0] if passing else None), (ranked[0][0] if ranked else None)


def save_summary(summary):
    clean = {k: v for k, v in summary.items() if not k.startswith("_")}
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(clean, f, indent=2, default=str)
    write_report(clean)


def write_report(summary):
    lines = [f"# {config.BOT_NAME} {config.VERSION}: backtest report", "",
             f"Data: {summary['source']} ({summary['from']} to {summary['to']})", "",
             "All numbers are OUT-OF-SAMPLE: each 90-day test period was traded with settings "
             "chosen only on the year before it. Main table at 1x, no leverage.", "",
             "| strategy | return % | max drawdown % | Sharpe | trades | win % | return at 0 cost | return at 2x cost | verdict |",
             "|---|---|---|---|---|---|---|---|---|"]
    b = summary["buy_and_hold"]
    if b:
        lines.append(f"| spot buy and hold | {b['net_return_pct']} | {b['max_drawdown_pct']} | {b['sharpe']} | 1 | - | - | - | benchmark to beat |")
    p = summary.get("buy_and_hold_perp")
    if p:
        lines.append(f"| perp buy and hold (pays funding) | {p['net_return_pct']} | {p['max_drawdown_pct']} | {p['sharpe']} | 1 | - | - | - | - |")
    for name, r in summary["strategies"].items():
        s = r["out_of_sample"]
        lines.append(f"| {name} | {s['net_return_pct']} | {s['max_drawdown_pct']} | {s['sharpe']} | "
                     f"{s['trades']} | {s['win_rate_pct']} | {r['zero_cost_return_pct']} | "
                     f"{r['double_cost_return_pct']} | {r['verdict']} |")
    lines += ["", "A strategy needs ALL of: Sharpe >= 0.8, profit in 60 % of test periods, "
              "profit even at double costs, drawdown smaller than 35 %, "
              "and a better Sharpe than spot buy and hold.",
              f"{summary.get('settings_tried', '?')} rule settings were tried in total, so one "
              "strategy can pass by luck. That is why the winner must also pass on ETH.", ""]

    cand = summary.get("candidate")
    if cand:
        lines += ["## Verdict", "", cand["message"], ""]
    eth = summary.get("eth_check")
    if eth:
        lines += [f"## Same rules on {eth['symbol']} (robustness check)", "",
                  f"{eth['strategy']}: return {eth['out_of_sample']['net_return_pct']} %, "
                  f"Sharpe {eth['out_of_sample']['sharpe']} vs spot {eth['spot_sharpe']}, "
                  f"drawdown {eth['out_of_sample']['max_drawdown_pct']} %, verdict {eth['verdict']}", ""]
    mix = summary.get("doom_mix_parts")
    if mix:
        lines += ["## Doom mix: which ideas earned a vote", "",
                  "Share of test windows where the idea made money in the training year "
                  "(and so got a vote), and its average vote weight.", "",
                  "| idea | earned a vote | average weight |", "|---|---|---|"]
        for name, c in sorted(mix["components"].items(), key=lambda kv: -kv[1]["windows_with_vote_pct"]):
            lines.append(f"| {name} | {c['windows_with_vote_pct']:.0f} % | {c['avg_weight']} |")
        nf = mix["news_filter"]
        lines += ["", f"News filter (flat 2 h around Fed decisions and jobs reports): "
                      f"off Sharpe {nf['off']['sharpe']}, on Sharpe {nf['on']['sharpe']}", ""]
    lev = summary.get("leverage_table")
    if lev:
        lines += [f"## Leverage test for {lev['strategy']}", "",
                  "| position size | return % | max drawdown % | Sharpe | liquidations | avg leverage | max leverage |",
                  "|---|---|---|---|---|---|---|"]
        for r in lev["rows"]:
            lines.append(f"| {r['sizing']} | {r['net_return_pct']} | {r['max_drawdown_pct']} | "
                         f"{r['sharpe']} | {r['liquidations']} | {r['avg_leverage']} | {r['max_leverage_used']} |")
        lines.append("")
    for name, r in summary["strategies"].items():
        lines.append(f"## {name}")
        lines.append("| test period | settings | train Sharpe | test Sharpe | test return % | trades |")
        lines.append("|---|---|---|---|---|---|")
        for w in r["windows"]:
            lines.append(f"| {w['test_from']} to {w['test_to']} | {w['settings']} | "
                         f"{w['train_sharpe']} | {w['test_sharpe']} | {w['test_return_pct']} | {w['test_trades']} |")
        lines.append("")
    with open(os.path.join(RESULTS, "report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    if "--synthetic" in sys.argv:
        df = random_walk(years=5, seed=7)
        source = "SYNTHETIC random prices (no real edge should be found)"
    else:
        path = sys.argv[1] if len(sys.argv) > 1 else data.binance_path()
        df = data.load(path)
        source = os.path.basename(path)
    print(f"Data: {source}, {len(df)} candles, "
          f"{df['time'].iloc[0].date()} to {df['time'].iloc[-1].date()}\n")
    summary = test_all(df, source)
    passing, best = best_strategy(summary)
    if passing:
        summary["latest_settings"] = {"strategy": passing, "settings": latest_pick(df, passing)}
    save_summary(summary)
    print(f"\nSaved results to {RESULTS}")


if __name__ == "__main__":
    main()
