"""
smc_research.py  -  Doom Bot 1.6: do smart-money ideas or market data beat doom_mix?

    python smc_research.py

What it does, in order:
  1. Loads BTC, ETH and SOL (hourly, from 2020) and downloads Binance's free
     open-interest history for them (a few minutes the first time, seconds
     after that).
  2. Tests your 5 strategies (black box, value-area trap, sniper entry,
     liquidation heatmap, order blocks) alone, all 26 mixes of them, each of
     them as a filter on the 1.5 setup, and the other smart-money ideas.
     Every idea in smc.py runs as a 3-coin portfolio, exactly like 1.5:
     same walk-forward (pick settings on the past year, trade the next 90
     days), Lighter costs, a re-run at double costs, the same gate, 1 % risk
     per trade, 5x cap. doom_mix_book2r (the 1.5 setup) runs in the same
     test so the comparison is fair.
  3. For the 1.5 setup and the best new ideas, shows what you would have made
     per month at 0.5, 1, 2, 3 and 5 % risk per trade (cap 5x), with the
     worst month and the worst drop.
  4. Luck check: every setting ever tried counts, the new ones included.

"Beats doom_mix_book2r" means: passes the gate AND its Sharpe is at least
0.05 higher. Decided before running.

If the laptop switches off halfway, run it again: ideas already finished are
kept in results/smc_research_partial.json and skipped.

The liquidation heatmap is an ESTIMATE built from open interest (see liqmap.py);
it only exists from the date Binance's open-interest files start.

Results: results/smc_research.md and .json
"""
import json
import os
import time

import pandas as pd

import config
import data
import portfolio
import smc
from backtester import stats
from run_backtest import verdict
from sizing_research import luck_bar, longest_losing_run
from strategies import STRATEGIES
from walkforward import walk_forward, benchmark

OUT = config.RESULTS_DIR
TRIED_BEFORE_1_6 = 486            # 479 up to 1.4, plus 7 sizings in 1.5
CAP = 5.0
TEST_RISK = 1.0                   # every idea is judged at 1 % risk per trade
RISK_LEVELS = [0.5, 1.0, 2.0, 3.0, 5.0]
BEAT_BY = 0.05                    # Sharpe margin needed to "beat" the 1.5 setup
TOP_NEW = 2                       # new ideas that also get the risk table
PARTIAL = os.path.join(OUT, "smc_research_partial.json")


# ---------------------------------------------------------------
# Data
# ---------------------------------------------------------------
def add_open_interest(mk, say=print):
    """Download open interest and put it on the candles as column "oi" (empty where missing)."""
    for sym, df in mk.items():
        try:
            data.download_metrics(sym, say=say)
        except Exception as e:                       # no internet / blocked: ideas that need OI stay flat
            say(f"  {sym}: could not download open interest ({e}). OI ideas will stay out for {sym}.")
        oi = data.load_oi(sym)
        if oi is None or oi.empty:
            df["oi"] = float("nan")
            continue
        df["oi"] = df["time"].map(oi.set_index("time")["oi_usd"])
        have = df["oi"].notna()
        say(f"  {sym}: open interest on {have.mean() * 100:.0f} % of candles"
            + (f", from {df['time'][have].iloc[0].date()}" if have.any() else ""))
    return mk


# ---------------------------------------------------------------
# One idea as a 3-coin portfolio
# ---------------------------------------------------------------
def portfolio_test(mk, name, bounds, spot_sharpe, risk_pct=TEST_RISK, picks=None):
    sizing = {"sizing": "risk", "risk_pct": risk_pct, "max_leverage": CAP}
    wf = {k: walk_forward(v, name, chosen=(picks or {}).get(k), **sizing) for k, v in mk.items()}
    picks = {k: w["picks"] for k, w in wf.items()}
    dbl = {k: walk_forward(v, name, cost_multiplier=2.0, chosen=picks[k], **sizing) for k, v in mk.items()}
    eq, win = portfolio.combine({k: w["equity"] for k, w in wf.items()}, bounds)
    eq2, _ = portfolio.combine({k: w["equity"] for k, w in dbl.items()}, bounds)
    trades = pd.concat([w["trades"] for w in wf.values()], ignore_index=True)
    p, p2 = stats(eq, trades, config.TIMEFRAME), stats(eq2, trades, config.TIMEFRAME)
    label, checks = verdict(p, p2, [{"test_return_pct": x} for x in win], spot_sharpe)
    m = portfolio.month_stats(eq, name) or {}
    months = max(m.get("months", 1), 1)
    per_month = ((eq.iloc[-1] / eq.iloc[0]) ** (1 / months) - 1) * 100 if eq.iloc[-1] > 0 else -100.0
    lev = trades["leverage"] if "leverage" in trades else pd.Series(dtype=float)
    row = {"name": name, "risk_pct": risk_pct, "verdict": label, "checks": checks,
           "sharpe": p["sharpe"], "return_pct": p["net_return_pct"], "max_drawdown_pct": p["max_drawdown_pct"],
           "double_cost_return_pct": p2["net_return_pct"], "trades": p.get("trades"),
           "win_rate_pct": p.get("win_rate_pct"),
           "windows_profitable": f"{sum(x > 0 for x in win)}/{len(win)}",
           "per_month_pct": round(per_month, 2),
           "trades_per_month": round((p.get("trades") or 0) / months, 1), "median_month_pct": m.get("median_pct"),
           "worst_month_pct": m.get("worst_pct"), "months_up_pct": m.get("profitable_pct"),
           "avg_leverage": round(float(lev.mean()), 2) if len(lev) else 0.0,
           "liquidations": int((trades["reason"] == "liquidated").sum()) if "reason" in trades else 0,
           "longest_losing_run": longest_losing_run(trades),
           "per_coin_sharpe": {k: w["stats"]["sharpe"] for k, w in wf.items()}}
    return row, picks


YOUR_FIVE = ["blackbox", "va_trap", "sniper", "liq_heatmap", "smc_order_block"]


def heatmap_years(mk, bounds, oi_start):
    """Years of unseen test windows in which the heatmap had open-interest data
    (it needs its first year of map history for training, like everything else)."""
    firsts = [pd.Timestamp(d, tz="UTC") for d in oi_start.values() if d]
    if not firsts:
        return 0.0
    first = max(firsts)
    covered = sum((b - max(a, first + pd.Timedelta(days=365))).days for a, b in bounds
                  if b > first + pd.Timedelta(days=365))
    return round(max(covered, 0) / 365.25, 1)


def group_of(name):
    if name in YOUR_FIVE:
        return "your 5"
    if name.startswith("five_"):
        return "mix of your 5"
    if name.startswith("book2r_"):
        return "filter on 1.5 setup"
    if name == "doom_mix_book2r":
        return "1.5 setup"
    return "other 1.6 idea"


def _load_partial(key):
    try:
        with open(PARTIAL) as f:
            saved = json.load(f)
        return saved["rows"] if saved.get("key") == key else {}
    except (OSError, ValueError, KeyError):
        return {}


def _save_partial(key, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(PARTIAL, "w") as f:
        json.dump({"key": key, "rows": rows}, f, default=str)


# ---------------------------------------------------------------
# Main run
# ---------------------------------------------------------------
def run(markets=None, say=print, download_oi=True):
    import forward_test
    base = forward_test.BOOK2R
    added = {base: forward_test._book2r(), **smc.IDEAS, **smc.CONFLUENCE, **smc.FIVE_MIXES, **smc.FILTERS}
    STRATEGIES.update(added)                         # borrowed for this run only
    try:
        return _run(markets, base, say, download_oi)
    finally:
        for k in added:
            STRATEGIES.pop(k, None)


def _run(markets, base, say, download_oi):
    if markets is None:
        markets, _ = portfolio.load_markets(say=say)
    mk = portfolio.align({k: v for k, v in markets.items() if k in portfolio.COINS})
    if len(mk) < 2:
        raise SystemExit("Need at least 2 of BTC, ETH, SOL. Run python data.py first.")
    if download_oi:
        say("Open interest (Binance's free daily files):")
        add_open_interest(mk, say)
    oi_start = {}
    for k, v in mk.items():
        have = v["oi"].notna() if "oi" in v else pd.Series(False, index=v.index)
        oi_start[k] = str(v["time"][have].iloc[0].date()) if have.any() else None
    bounds = portfolio.window_bounds(mk)
    years = (bounds[-1][1] - bounds[0][0]).days / 365.25
    basket, _ = portfolio.combine({k: benchmark(v.assign(funding_rate=0.0))["equity"] for k, v in mk.items()}, bounds)
    b = stats(basket, pd.DataFrame(), config.TIMEFRAME)
    names = [base] + list(smc.IDEAS) + list(smc.CONFLUENCE) + list(smc.FIVE_MIXES) + list(smc.FILTERS)
    say(f"\n{len(names)} setups on {', '.join(mk)}, {len(bounds)} test windows, {years:.1f} years, "
        f"{TEST_RISK:g} % risk per trade, cap {CAP:g}x.\n")

    key = f"{config.VERSION}|{','.join(mk)}|{bounds[0][0]}|{bounds[-1][1]}"
    done = _load_partial(key)
    rows, picks = [], {}
    for n in names:
        t0 = time.time()
        if n in done:
            row, picks[n] = done[n]["row"], done[n]["picks"]
            note = "(kept from the last run)"
        else:
            row, picks[n] = portfolio_test(mk, n, bounds, b["sharpe"])
            done[n] = {"row": row, "picks": picks[n]}
            _save_partial(key, done)
            note = f"({time.time() - t0:.0f} s)"
        rows.append(row)
        say(f"  {n:20} Sharpe {row['sharpe']:>5}  per month {row['per_month_pct']:>6}%  "
            f"max DD {row['max_drawdown_pct']:>7}%  worst month {row['worst_month_pct']}%  "
            f"2x costs {row['double_cost_return_pct']}%  windows {row['windows_profitable']}  "
            f"{row['verdict']} {note}")
    say(f"  {'hold the coins':20} Sharpe {b['sharpe']:>5}  return {b['net_return_pct']}%  "
        f"max DD {b['max_drawdown_pct']}%")

    # ---- does anything beat the 1.5 setup? (rule fixed above) ----
    base_row = rows[0]
    new = rows[1:]
    winners = [r for r in new if r["verdict"] == "EDGE" and r["sharpe"] >= base_row["sharpe"] + BEAT_BY]
    winners.sort(key=lambda r: -r["sharpe"])
    if winners:
        w = winners[0]
        beat = (f"YES: {w['name']} passes the gate and beats {base} (Sharpe {w['sharpe']} vs "
                f"{base_row['sharpe']}, {w['per_month_pct']} % vs {base_row['per_month_pct']} % a month at 1 % risk). "
                f"Next version adds it as a forward test beside 1.5; a backtest alone is not proof.")
    else:
        best = max(new, key=lambda r: r["sharpe"])
        beat = (f"NO: nothing new beats {base} (Sharpe {base_row['sharpe']}). The best new setup was "
                f"{best['name']} (Sharpe {best['sharpe']}, {best['verdict']}). The 1.5 setup stays.")
    say("\n" + beat)

    mine = [r for r in rows if group_of(r["name"]) != "other 1.6 idea"]
    mine.sort(key=lambda r: (r["verdict"] != "EDGE", -(r["sharpe"] or -99)))
    say("\nYour 5, their mixes and the filters, best 10 (full list in results/smc_research.md):")
    for i, r in enumerate(mine[:10], 1):
        say(f"  {i:>2}. {r['name']:22} per month {r['per_month_pct']:>6}%  max DD {r['max_drawdown_pct']:>7}%  "
            f"worst month {r['worst_month_pct']}%  trades/month {r.get('trades_per_month')}  "
            f"Sharpe {r['sharpe']}  {r['verdict']}")

    # ---- the risk table: what each risk level would have made per month ----
    ranked = sorted(new, key=lambda r: (r["verdict"] != "EDGE", -r["sharpe"]))
    show = [base] + [r["name"] for r in ranked[:TOP_NEW]]
    say(f"\nRisk per trade (cap {CAP:g}x), same trades, only the size changes:")
    risk_rows = []
    for n in show:
        for rp in RISK_LEVELS:
            r, _ = portfolio_test(mk, n, bounds, b["sharpe"], risk_pct=rp, picks=picks[n])
            risk_rows.append(r)
            say(f"  {n:20} risk {rp:>3g} %  Sharpe {r['sharpe']:>5}  per month {r['per_month_pct']:>6}%  median month "
                f"{r['median_month_pct']}%  worst month {r['worst_month_pct']}%  max DD {r['max_drawdown_pct']}%  "
                f"avg lev {r['avg_leverage']}x  liquidations {r['liquidations']}  {r['verdict']}")

    tried = TRIED_BEFORE_1_6 + smc.SETTINGS_COUNT
    luck = (f"Luck check: {tried} settings tried in total ({smc.SETTINGS_COUNT} new in 1.6). A worthless "
            f"strategy could reach a Sharpe of about {luck_bar(tried, years)} by luck alone if every try were "
            f"independent, or about {luck_bar(40, years)} if they behave like ~40 separate ideas. Anything below "
            f"that is not proof; only the forward tests on live prices can confirm it.")
    say("\n" + luck)
    res = {"version": config.VERSION, "markets": list(mk), "years": round(years, 1), "baseline": base,
           "rows": rows, "risk_rows": risk_rows, "basket": b, "beats_baseline": bool(winners),
           "winner": winners[0]["name"] if winners else None, "message": beat, "luck": luck,
           "tried_total": tried, "oi_start": oi_start,
           "heatmap_years": heatmap_years(mk, bounds, oi_start)}
    save(res)
    try:
        os.remove(PARTIAL)
    except OSError:
        pass
    return res


def save(res):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "smc_research.json"), "w") as f:
        json.dump(res, f, indent=2, default=str)
    lines = [f"# {config.BOT_NAME} {res['version']}: smart-money ideas and market data", "",
             f"3-coin portfolio ({', '.join(res['markets'])}), {res['years']} years of unseen test windows, "
             f"{TEST_RISK:g} % risk per trade, cap {CAP:g}x, Lighter costs.", "",
             "| setup | Sharpe | per month % | worst month % | max DD % | 2x costs % | windows up | trades | BTC / ETH / SOL Sharpe | verdict |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        coins = " / ".join(str(v) for v in r["per_coin_sharpe"].values())
        lines.append(f"| {r['name']} | {r['sharpe']} | {r['per_month_pct']} | {r['worst_month_pct']} | "
                     f"{r['max_drawdown_pct']} | {r['double_cost_return_pct']} | {r['windows_profitable']} | "
                     f"{r['trades']} | {coins} | {r['verdict']} |")
    bk = res["basket"]
    lines += [f"| hold the coins | {bk['sharpe']} | | | {bk['max_drawdown_pct']} | | | | | |", "",
              res["message"], "",
              "## Your 5 strategies, their 26 mixes and the filters, ranked (1 % risk, cap 5x)", "",
              "Mix names: bb = black box, va = value-area trap, sn = sniper entry, liq = liquidation heatmap, "
              "ob = order blocks. book2r_agree_X = the 1.5 setup, only while X points the same way; "
              "book2r_veto_X = the 1.5 setup, except while X points the other way.", "",
              "| # | setup | group | per month % | max DD % | worst month % | trades a month | Sharpe | verdict |",
              "|---|---|---|---|---|---|---|---|---|"]
    mine = [r for r in res["rows"] if group_of(r["name"]) != "other 1.6 idea"]
    mine.sort(key=lambda r: (r["verdict"] != "EDGE", -(r["sharpe"] or -99)))
    for i, r in enumerate(mine, 1):
        lines.append(f"| {i} | {r['name']} | {group_of(r['name'])} | {r['per_month_pct']} | {r['max_drawdown_pct']} | "
                     f"{r['worst_month_pct']} | {r.get('trades_per_month')} | {r['sharpe']} | {r['verdict']} |")
    oi = ", ".join(f"{k} from {v}" for k, v in res.get("oi_start", {}).items())
    lines += ["", f"The liquidation heatmap is an ESTIMATE built from Binance open interest ({oi or 'not downloaded'}). "
              f"After its first year of training, it was tested on about {res.get('heatmap_years')} years; "
              f"everything else on {res['years']} years.", "", "## Per month at each risk level (cap 5x)", "",
              "| setup | risk per trade | Sharpe | per month % | median month % | worst month % | max DD % | avg leverage | liquidations | verdict |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["risk_rows"]:
        lines.append(f"| {r['name']} | {r['risk_pct']:g} % | {r['sharpe']} | {r['per_month_pct']} | {r['median_month_pct']} | "
                     f"{r['worst_month_pct']} | {r['max_drawdown_pct']} | {r['avg_leverage']}x | "
                     f"{r['liquidations']} | {r['verdict']} |")
    lines += ["", "More risk makes the good months and the bad months bigger together. It does not make the "
              "strategy better; the Sharpe stays about the same until the 5x cap starts to bind.", "",
              res["luck"]]
    with open(os.path.join(OUT, "smc_research.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    print(f"{config.BOT_NAME} {config.VERSION}: your 5 strategies, their 26 mixes, smart-money ideas, open interest, "
          f"funding. {smc.SETTINGS_COUNT} new settings. Takes about 1 to 3 hours; "
          "if the laptop stops, run it again and it carries on.\n")
    t0 = time.time()
    run()
    print(f"\nSaved results/smc_research.md ({(time.time() - t0) / 60:.0f} minutes)")


if __name__ == "__main__":
    main()
