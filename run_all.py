"""
run_all.py  -  the one command. Run it from the trading-bot folder:

    python run_all.py

What it does, in order:
  1. Self-tests the backtester (stops if anything is wrong).
  2. Downloads BTC history from Binance's public archive (only new months
     after the first run).
  3. Tests every strategy walk-forward, out of sample, after costs and funding.
  4. Re-tests the best one on ETH with the same rules (luck check).
  5. Tests the best one at different leverage settings, liquidations included.
  6. Writes results/report.md, results/summary.json and dashboard.html,
     and prints a short verdict.

The paper trader only starts with a strategy that passed steps 3 AND 4.
Nothing here places orders or needs an API key.

    python run_all.py --skip-download     # reuse the data you already have
    python run_all.py --synthetic         # fake prices, to check the engine only
"""
import json
import os
import sys
import time

import config
import data
from run_backtest import (test_all, best_strategy, leverage_table, save_summary,
                          verdict, test_strategy, RESULTS)
from walkforward import benchmark, latest_pick


def step(n, text):
    print(f"\n=== {n}. {text} ===")


def run_self_tests():
    import test_backtester
    failed = test_backtester.run_all()
    if failed:
        print("\nSelf-test failed, so results can't be trusted. Send me a screenshot of this.")
        sys.exit(1)


def eth_check(name, synthetic=False):
    """Run the same strategy (same settings grid, same rules) on ETH."""
    if synthetic:
        from synthetic import random_walk
        df = random_walk(years=5, seed=11)
    else:
        try:
            path = data.download_binance(config.CHECK_SYMBOL)
        except Exception:
            path = data.binance_path(config.CHECK_SYMBOL)   # offline: use what we have
        df = data.load(path)
    spot = benchmark(df.assign(funding_rate=0.0))
    spot_sharpe = spot["stats"]["sharpe"]
    _, r = test_strategy(df, name, spot_sharpe)
    return {"symbol": config.CHECK_SYMBOL, "strategy": name, "spot_sharpe": spot_sharpe,
            "spot_return_pct": spot["stats"]["net_return_pct"], **r}


def mix_breakdown(df, picks):
    """Which ideas earned a vote in Doom Bot's mix, and did the news filter help?"""
    import ensemble
    from walkforward import windows, walk_forward
    fits = [ensemble.weights(df, a, b) for a, b, c in windows(df)][:len(picks)]
    parts = ensemble.component_report(fits)
    news = {}
    for flag in (False, True):
        chosen = [dict(p, news_filter=flag) if p else p for p in picks]
        news["on" if flag else "off"] = walk_forward(df, "doom_mix", chosen=chosen)["stats"]
    print("\nDoom mix: how often each idea earned a vote (out of all test windows)")
    for name, r in sorted(parts.items(), key=lambda kv: -kv[1]["windows_with_vote_pct"]):
        print(f"  {name:16}{r['windows_with_vote_pct']:>5.0f} %   average weight {r['avg_weight']}")
    print(f"  news filter off: Sharpe {news['off']['sharpe']}, return {news['off']['net_return_pct']} %")
    print(f"  news filter on : Sharpe {news['on']['sharpe']}, return {news['on']['net_return_pct']} %")
    return {"components": parts,
            "news_filter": {k: {"sharpe": v["sharpe"], "net_return_pct": v["net_return_pct"],
                                "max_drawdown_pct": v["max_drawdown_pct"]} for k, v in news.items()}}


def pipeline(skip_tests=False, skip_download=False, synthetic=False):
    """Everything except printing. Also used by the paper trader's monthly re-tune."""
    t0 = time.time()
    if not skip_tests:
        step(1, "Self-test")
        run_self_tests()

    print(f"{config.BOT_NAME} {config.VERSION}")
    step(2, "Price history")
    if synthetic:
        from synthetic import random_walk
        df, source = random_walk(years=6, seed=7), "SYNTHETIC random prices"
    else:
        if not skip_download:
            try:
                data.download_binance()
            except Exception as e:             # no internet: test the data we already have
                if not os.path.exists(data.binance_path()):
                    raise
                print(f"Could not download new data ({e.__class__.__name__}); "
                      f"testing the data already on this computer.")
        df, source = data.load(data.binance_path()), os.path.basename(data.binance_path())
    print(f"{source}: {len(df)} candles, {df['time'].iloc[0].date()} to {df['time'].iloc[-1].date()}")

    step(3, "Testing every strategy (takes a few minutes)")
    summary = test_all(df, source)
    passing, best = best_strategy(summary)
    focus = passing or best
    if "doom_mix" in summary["strategies"]:
        summary["doom_mix_parts"] = mix_breakdown(df, summary["_picks"]["doom_mix"])

    step(4, f"Same rules on {config.CHECK_SYMBOL}")
    eth = None
    if passing:
        try:
            eth = eth_check(passing, synthetic)
            summary["eth_check"] = eth
            print(f"{passing} on {config.CHECK_SYMBOL}: return {eth['out_of_sample']['net_return_pct']} %, "
                  f"Sharpe {eth['out_of_sample']['sharpe']} (spot {eth['spot_sharpe']}) -> {eth['verdict']}")
        except Exception as e:                       # no internet, archive down...
            print(f"{config.CHECK_SYMBOL} check skipped: {e}")
    else:
        print("skipped: no strategy passed on BTC")

    step(5, f"Leverage test for {focus}")
    rows = leverage_table(df, focus, summary["_picks"][focus])
    summary["leverage_table"] = {"strategy": focus, "rows": rows}
    print(f"{'position size':34}{'return%':>11}{'maxDD%':>9}{'sharpe':>8}{'liquid.':>8}{'avg lev':>8}")
    for r in rows:
        print(f"{r['sizing']:34}{r['net_return_pct']:>11}{r['max_drawdown_pct']:>9}"
              f"{r['sharpe']:>8}{r['liquidations']:>8}{r['avg_leverage']:>8}")

    # ---- the decision ----
    is_candidate = bool(passing and eth and eth["verdict"] == "EDGE")
    s = summary["strategies"][focus]["out_of_sample"]
    spot = summary["buy_and_hold"]
    if is_candidate:
        msg = (f"CANDIDATE: {passing} passed every check on BTC and on {config.CHECK_SYMBOL}. "
               f"It is worth paper trading for at least 4 weeks before any real money.")
    elif passing and eth is None:
        msg = (f"{passing} passed on BTC, but the {config.CHECK_SYMBOL} check could not run. "
               f"Not a candidate until it does.")
    elif passing:
        msg = (f"NO CANDIDATE: {passing} passed on BTC but failed on {config.CHECK_SYMBOL}, "
               f"so its BTC result was probably luck.")
    else:
        msg = (f"NO CANDIDATE: no strategy passed. Best was {best} with Sharpe {s['sharpe']} "
               f"(spot buy and hold: {spot['sharpe'] if spot else '?'}).")
    summary["candidate"] = {
        "strategy": passing if is_candidate else None, "best": best,
        "is_candidate": is_candidate, "message": msg,
        "settings": latest_pick(df, passing) if is_candidate else None,
        "best_settings": latest_pick(df, best) if best else None,
        "version": f"{config.BOT_NAME} {config.VERSION}",
        "checked_until": str(df["time"].iloc[-1].date()),
        "tested_at": time.strftime("%Y-%m-%d %H:%M"),
        "sizing": {"sizing": config.SIZING, "risk_pct": config.RISK_PER_TRADE_PCT,
                   "max_leverage": config.MAX_LEVERAGE, "vol_target_pct": config.VOL_TARGET_PCT},
    }
    save_summary(summary)
    try:
        import dashboard
        dashboard.build(None, summary["candidate"].get("settings"))
    except Exception as e:
        print("dashboard not updated:", e)
    summary["_seconds"] = round(time.time() - t0)
    return summary


def main():
    summary = pipeline(skip_tests="--skip-tests" in sys.argv,
                       skip_download="--skip-download" in sys.argv,
                       synthetic="--synthetic" in sys.argv)
    if "--synthetic" not in sys.argv and "--no-research" not in sys.argv:
        step("R", "Research: the same rules on BTC, ETH, SOL (and gold), one portfolio, same gate")
        import research
        df = data.load(data.binance_path())
        research.apply_to_summary(research.run(df), df)
        with open(os.path.join(research.OUT, "summary.json")) as f:
            summary["candidate"] = json.load(f)["candidate"]
    c = summary["candidate"]
    import learner
    learner.after_monthly_retest()          # sets or checks the champion
    print("\n" + "=" * 70)
    print(c["message"])
    print(f"{summary['settings_tried']} rule settings tried. Full report: results{os.sep}report.md")
    print("Next: python app.py   (live dashboard; Start = paper trading, fake money)")
    print(f"Took {summary['_seconds'] // 60} min {summary['_seconds'] % 60} s")
    print("=" * 70)


if __name__ == "__main__":
    main()
