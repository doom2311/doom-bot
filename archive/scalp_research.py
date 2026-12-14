"""
scalp_research.py  -  Doom Bot 1.3 research: can fast limit-order trades
make money on Lighter, where limit orders cost no fee?

    python scalp_research.py               (strict fills, the real test)
    python scalp_research.py --optimistic  (upper bound only: a touch fills
                                            our limit, no adverse selection;
                                            stops and time exits still pay
                                            the spread and the 300 ms delay)

What it does:
  1. Downloads 1-minute BTC and ETH candles from Binance's free archive
     (from January 2023; about 2 to 3 MB per month per coin, only the
     first run is slow).
  2. Tests two rule families, fixed in advance (32 settings in total):
       scalp_reversion : price stretched far from its average -> bid below /
                         offer above, aim back at the average
       scalp_momentum  : new 1-hour or 4-hour high/low -> join on a small dip
     with the strict limit-order simulator in scalp.py (fills only when the
     price trades THROUGH our order, adverse selection charged, 300 ms
     cancel delay, market-order stops).
  3. Same walk-forward as every other strategy: pick settings on one year,
     trade the next 90 days unseen, slide, repeat. Same gate (Sharpe 0.8,
     60 % of windows profitable, profitable at double costs, drawdown under
     35 %, better than holding). A rule must pass on BTC AND on ETH.
  4. Writes results/scalp_research.md and .json, and prints a short table.

Nothing here places orders or needs an API key.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import data
import portfolio
import scalp
from backtester import stats
from run_backtest import verdict
from walkforward import windows

OUT = config.RESULTS_DIR
START = "2023-01"                   # 1-minute history starts here (4 years, 12 test windows)
COINS = ["BTCUSDT", "ETHUSDT"]
TRIED_BEFORE_1_3 = 165
OPTIMISTIC = False                  # set by --optimistic; never used to pick a strategy


def windows_ns(df):
    """The walk-forward windows (train year, then 90 days), as nanosecond times."""
    grid = pd.DataFrame({"time": pd.date_range(df["time"].iloc[0].ceil("h"),
                                               df["time"].iloc[-1].floor("h"), freq="1h")})
    t = grid["time"]
    last = int(t.iloc[-1].value) + 3_600_000_000_000
    out = []
    for a, b, c in windows(grid):
        out.append((int(t.iloc[a].value), int(t.iloc[b].value) if b < len(t) else last,
                    int(t.iloc[c].value) if c < len(t) else last))
    return out


def spot_benchmark(df, start_ns, end_ns):
    """Buy and hold the coin over exactly the test periods."""
    c = df.set_index("time")["close"].resample("1h").last().dropna()
    c = c[(c.index >= pd.Timestamp(start_ns, tz="UTC")) & (c.index <= pd.Timestamp(end_ns, tz="UTC"))]
    eq = config.START_EQUITY * c / c.iloc[0]
    return eq, stats(eq, pd.DataFrame(), "1h")


def test_rule(df, m, rule, wins, say=print):
    cache = {}
    wf = scalp.walk_forward(m, rule, wins, cache=cache)
    dbl = scalp.walk_forward(m, rule, wins, cost_mult=2.0, chosen=wf["picks"], cache=cache)
    free = scalp.walk_forward(m, rule, wins, cost_mult=0.0, chosen=wf["picks"], cache=cache)
    s = stats(wf["equity"], scalp.trade_table(wf["trades"]), "1h")
    s2 = stats(dbl["equity"], scalp.trade_table(dbl["trades"]), "1h")
    s0 = stats(free["equity"], scalp.trade_table(free["trades"]), "1h")
    _, spot = spot_benchmark(df, wins[0][1], wins[-1][2])
    label, checks = verdict(s, s2, [{"test_return_pct": r} for r in wf["windows"]], spot["sharpe"])
    tr = wf["trades"]
    days = max((wins[-1][2] - wins[0][1]) / 8.64e13, 1)
    extra = {
        "trades_per_day": round(len(tr) / days, 1),
        "fill_rate_pct": round(len(tr) / wf["orders"] * 100, 1) if wf["orders"] else None,
        "avg_trade_bps": round(float(tr["r"].mean() * 1e4), 2) if len(tr) else None,
        "avg_trade_before_costs_bps": round(float(tr["gross_r"].mean() * 1e4), 2) if len(tr) else None,
        # the same per unit of position (notional), so leverage is taken out
        "avg_position_bps": round(float(tr["pos_r"].mean() * 1e4), 2) if len(tr) else None,
        "avg_position_before_costs_bps": round(float(tr["pos_gross_r"].mean() * 1e4), 2) if len(tr) else None,
        "avg_leverage": round(float(tr["leverage"].mean()), 2) if len(tr) else None,
        "target_exits_pct": round(float((tr["reason"] == "take_profit").mean() * 100), 1) if len(tr) else None,
        "profitable_trades_pct": round(float((tr["r"] > 0).mean() * 100), 1) if len(tr) else None,
    }
    up = sum(r > 0 for r in wf["windows"])
    return {"rule": rule, "verdict": label, "checks": checks, "stats": s,
            "double_cost_return_pct": s2["net_return_pct"], "zero_cost_return_pct": s0["net_return_pct"],
            "spot_sharpe": spot["sharpe"], "windows": wf["windows"], "windows_profitable": f"{up}/{len(wf['windows'])}",
            "picks": [None if p is None else scalp.GRIDS[rule][p] for p in wf["picks"]],
            "monthly": portfolio.month_stats(wf["equity"], f"{rule} {df.attrs.get('symbol', '')}"),
            **extra}


def run(markets=None, say=print):
    """markets: {symbol: 1-minute DataFrame}; downloaded when not given."""
    if markets is None:
        markets = {}
        for sym in COINS:
            say(f"Getting {sym} 1-minute history (first run: a few minutes)...")
            try:
                data.download_binance_1m(sym, START, say=lambda *a: None)
            except Exception as e:
                say(f"  could not download new months ({type(e).__name__}); using what is on this computer")
            markets[sym] = data.load_1m(sym, START)
    results = {}
    for sym, df in markets.items():
        df.attrs["symbol"] = sym
        m = scalp.prepare(df)
        wins = windows_ns(df)
        if not wins:
            say(f"{sym}: not enough history for one walk-forward window")
            continue
        say(f"\n{sym}: {len(df):,} one-minute candles, {len(wins)} test windows of {config.TEST_DAYS} days")
        for rule in scalp.GRIDS:
            t0 = time.time()
            r = test_rule(df, m, rule, wins, say)
            results.setdefault(rule, {})[sym] = r
            say(f"  {rule:16} {r['verdict']:8} Sharpe {r['stats']['sharpe']:>6}  return {r['stats']['net_return_pct']:>8}%  "
                f"max DD {r['stats']['max_drawdown_pct']:>7}%  {r['trades_per_day']:>6} trades/day  "
                f"({time.time() - t0:.0f}s)")
            say(f"  {'':16} per trade: {r['avg_trade_bps']} bps of the account = {r['avg_position_bps']} bps of the "
                f"position at {r['avg_leverage']}x average leverage (before costs {r['avg_position_before_costs_bps']} bps)")
    tried = TRIED_BEFORE_1_3 + scalp.SETTINGS_COUNT
    passed = [rule for rule, by in results.items()
              if len(by) == len(markets) and all(r["verdict"] == "EDGE" for r in by.values())]
    if OPTIMISTIC:
        msg = ("OPTIMISTIC UPPER BOUND (touch fills, no adverse selection). Not a test result and never "
               "used to pick a strategy. " + ("Even this loses on every coin: fast limit trading on these "
               "rules is dead on candle data." if not any(r["stats"]["net_return_pct"] > 0 for by in results.values()
                                                          for r in by.values())
                                         else "Some rows make money only with these unrealistic fills."))
    elif passed:
        msg = (f"PASSED on {' and '.join(markets)}: {', '.join(passed)}. {tried} settings tried in total "
               f"across all versions, so this is a lead to forward test, not proof.")
    else:
        msg = (f"No fast limit-order rule passed on {' and '.join(markets)} after costs. "
               f"{tried} settings tried in total across all versions.")
    return {"tested_at": time.strftime("%Y-%m-%d %H:%M"), "version": f"{config.BOT_NAME} {config.VERSION}",
            "start": START, "results": results, "passed": passed, "tried_total": tried, "message": msg,
            "optimistic": OPTIMISTIC,
            "cost_model": {"touch_fills": scalp.TOUCH_FILLS, "through_bps": scalp.THROUGH_BPS, "adverse_bps": scalp.ADVERSE_BPS,
                           "latency_bps": scalp.LATENCY_BPS, "half_spread_bps": config.HALF_SPREAD_BPS,
                           "slippage_bps": config.SLIPPAGE_BPS, "order_life_min": scalp.ORDER_LIFE,
                           "risk_pct": scalp.RISK_PCT, "max_leverage": scalp.MAX_LEVERAGE}}


def save(res):
    os.makedirs(OUT, exist_ok=True)
    name = "scalp_research_optimistic" if res.get("optimistic") else "scalp_research"
    with open(os.path.join(OUT, name + ".json"), "w") as f:
        json.dump(res, f, indent=2, default=str)
    cm = res["cost_model"]
    fills = ("OPTIMISTIC UPPER BOUND: limit orders fill on a touch" if cm["touch_fills"]
             else f"Limit orders fill only if the price trades {cm['through_bps']} bp through them")
    lines = [f"# {res['version']}: fast limit-order research (1-minute candles from {res['start']})", "",
             f"Tested {res['tested_at']}. All numbers are out of sample (walk-forward). {fills}; every fill pays {cm['adverse_bps']} bp "
             f"for adverse selection; stops and time exits are market orders paying the spread, slippage and "
             f"{cm['latency_bps']} bp for the 300 ms delay. Risk {cm['risk_pct']}% per trade, cap {cm['max_leverage']}x. "
             f"'account bps' is the change in the account per trade; 'position bps' is the same per unit of "
             f"position (account bps divided by leverage).", "",
             "| rule | coin | verdict | Sharpe | return % | max DD % | at 2x costs % | with no costs % | windows up | trades/day | account bps | position bps | position bps before costs | avg leverage | fill rate % |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    months = []
    for rule, by in res["results"].items():
        for sym, r in by.items():
            s = r["stats"]
            lines.append(f"| {rule} | {sym} | {r['verdict']} | {s['sharpe']} | {s['net_return_pct']} | "
                         f"{s['max_drawdown_pct']} | {r['double_cost_return_pct']} | {r['zero_cost_return_pct']} | "
                         f"{r['windows_profitable']} | {r['trades_per_day']} | {r['avg_trade_bps']} | "
                         f"{r['avg_position_bps']} | {r['avg_position_before_costs_bps']} | {r['avg_leverage']} | "
                         f"{r['fill_rate_pct']} |")
            if r["monthly"]:
                months.append(r["monthly"])
    if months:
        lines += ["", "## Month by month", ""] + portfolio.month_lines(months)
    lines += ["", f"Settings tried in total, all versions: {res['tried_total']}", "", res["message"]]
    with open(os.path.join(OUT, name + ".md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    global OPTIMISTIC
    if "--optimistic" in sys.argv:
        OPTIMISTIC = True
        scalp.TOUCH_FILLS = True        # a touch fills our limit
        scalp.THROUGH_BPS = 0.0
        scalp.ADVERSE_BPS = 0.0         # no adverse selection
        print("OPTIMISTIC UPPER BOUND: touch fills, no adverse selection. Stops and time exits still pay "
              "the spread and the 300 ms delay. Not a test result.\n")
    print(f"{config.BOT_NAME} {config.VERSION}: fast limit-order research. Fixed in advance: "
          f"{scalp.SETTINGS_COUNT} settings, same walk-forward and gate.\n")
    res = run()
    save(res)
    months = [r["monthly"] for by in res["results"].values() for r in by.values() if r["monthly"]]
    if months:
        portfolio.print_months(months)
    print("\n" + res["message"])
    print(f"Saved results/{'scalp_research_optimistic' if OPTIMISTIC else 'scalp_research'}.md. "
          f"Send a screenshot of this window.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("stopped")
        sys.exit(1)
