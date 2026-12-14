"""
sizing_research.py  -  Doom Bot 1.5: how much money should one trade risk?

    python sizing_research.py

The question was "is a 1 % stop-loss enough?". Two different things hide in it:

  * STOP DISTANCE: how far the price may move against us before we get out.
    Doom Bot does not pick this as a percent. It is 3 x ATR (the average
    hourly range), so it is wide when the market is wild and tight when
    the market is calm. On BTC that is often around 1.5 to 4 % of the price.
  * RISK PER TRADE: how much of the ACCOUNT we lose if that stop is hit.
    This is the "1 %". The bot sizes every trade so that hitting the stop
    costs about 1 % of the account (plus costs), never above 5x leverage.

So "1 %" is the money at risk, not the stop distance. This script tests
how much money to risk per trade on the only setup that passed the gate in
1.4: the 3-coin doom_mix portfolio (BTC, ETH, SOL), book part of the
profit at 2R, no time cap, guard off.

What it tests (fixed BEFORE seeing any result):
  risk per trade 0.5 %, 1 %, 1.5 %, 2 %            (cap 5x)
  volatility targeting at 20 %, 30 %, 40 % a year   (cap 5x)
     (size each trade so the position swings about that much in a year:
      bigger when the market is calm, smaller when it is wild; research
      shows this mostly cuts the worst crashes; see RESEARCH.md)

Same walk-forward, same costs, same gate as every earlier version. The
settings are picked in each training year at plain 1x, so every sizing
trades exactly the same signals; only the size changes.

How the winner is chosen (decided before running, money first):
  1. it must pass the gate (Sharpe >= 0.8, 60 % of windows up, profitable
     at double costs, drawdown better than -35 %, beats holding the coins);
  2. among those, take the SMALLEST risk whose Sharpe is within 0.05 of the
     best one. More risk only wins if it is clearly better, not just luckier.
  If nothing passes, keep 1 % (the 1.2 and 1.5 forward tests stay as they are).

Results: results/sizing_research.md and .json
"""
import json
import math
import os
import time

import numpy as np
import pandas as pd

import config
import portfolio
from backtester import stats
from run_backtest import verdict
from strategies import STRATEGIES
from walkforward import walk_forward, benchmark

OUT = config.RESULTS_DIR
TRIED_BEFORE_1_5 = 479            # every setting tried in versions 1.0 to 1.4
CAP = 5.0                         # leverage cap stays 5x
SIZINGS = (
    [{"label": f"risk {r:g} % per trade", "sizing": "risk", "risk_pct": r, "max_leverage": CAP}
     for r in (0.5, 1.0, 1.5, 2.0)]
    + [{"label": f"volatility target {v} % a year", "sizing": "vol", "vol_target_pct": v, "max_leverage": CAP}
       for v in (20, 30, 40)]
)
NEAR_BEST = 0.05                  # Sharpe gap that counts as "no real difference"


def luck_bar(n_tries, years):
    """
    How high a yearly Sharpe pure luck reaches when you try n_tries strategies
    that are all worth nothing (Bailey and Lopez de Prado, 2014). The tries in
    this project overlap a lot, so the real number of independent tries is far
    smaller than the count; we show both ends.
    """
    if n_tries < 2 or years <= 0:
        return 0.0
    from statistics import NormalDist
    z = NormalDist().inv_cdf
    g = 0.5772156649                                   # Euler's constant
    spread = 1 / math.sqrt(years)                      # how much a worthless Sharpe wobbles
    return round(spread * ((1 - g) * z(1 - 1 / n_tries) + g * z(1 - 1 / (n_tries * math.e))), 2)


def longest_losing_run(trades):
    """Most losing trades in a row across the whole portfolio (by exit time)."""
    if trades is None or trades.empty or "pnl" not in trades:
        return 0
    run = best = 0
    for p in trades.sort_values("exit_time")["pnl"]:
        run = run + 1 if p < 0 else 0
        best = max(best, run)
    return best


def run(markets=None, say=print):
    # borrow the 1.5 strategy (kept out of the normal strategy list on purpose)
    import forward_test
    name = forward_test.BOOK2R
    STRATEGIES[name] = forward_test._book2r()
    try:
        return _run(markets, name, say)
    finally:
        STRATEGIES.pop(name, None)


def _run(markets, name, say):
    if markets is None:
        markets, _ = portfolio.load_markets(say=say)
    mk = portfolio.align({k: v for k, v in markets.items() if k in portfolio.COINS})
    if len(mk) < 2:
        raise SystemExit("Need at least 2 of BTC, ETH, SOL. Run python data.py first.")
    bounds = portfolio.window_bounds(mk)
    years = (bounds[-1][1] - bounds[0][0]).days / 365.25
    basket, _ = portfolio.combine({k: benchmark(v.assign(funding_rate=0.0))["equity"] for k, v in mk.items()}, bounds)
    b = stats(basket, pd.DataFrame(), config.TIMEFRAME)
    say(f"3-coin portfolio ({', '.join(mk)}), {name}, {len(bounds)} test windows, {years:.1f} years.\n")

    picks, rows, curves = {}, [], {}
    for sz in SIZINGS:
        t0 = time.time()
        kw = {k: v for k, v in sz.items() if k != "label"}
        wf = {}
        for k, v in mk.items():
            # the settings are picked once at 1x; every sizing reuses those picks
            wf[k] = walk_forward(v, name, chosen=picks.get(k), **kw)
            picks.setdefault(k, wf[k]["picks"])
        dbl = {k: walk_forward(v, name, cost_multiplier=2.0, chosen=picks[k], **kw) for k, v in mk.items()}
        eq, win = portfolio.combine({k: w["equity"] for k, w in wf.items()}, bounds)
        eq2, _ = portfolio.combine({k: w["equity"] for k, w in dbl.items()}, bounds)
        trades = pd.concat([w["trades"] for w in wf.values()], ignore_index=True)
        p, p2 = stats(eq, trades, config.TIMEFRAME), stats(eq2, trades, config.TIMEFRAME)
        label, checks = verdict(p, p2, [{"test_return_pct": x} for x in win], b["sharpe"])
        m = portfolio.month_stats(eq, sz["label"]) or {}
        lev = trades["leverage"] if "leverage" in trades else pd.Series(dtype=float)
        liq = int((trades["reason"] == "liquidated").sum()) if "reason" in trades else 0
        r = {"label": sz["label"], "sizing": kw, "stats": p, "double_cost_return_pct": p2["net_return_pct"],
             "windows_profitable": f"{sum(x > 0 for x in win)}/{len(win)}", "verdict": label, "checks": checks,
             "worst_month_pct": m.get("worst_pct"), "best_month_pct": m.get("best_pct"),
             "months_up_pct": m.get("profitable_pct"),
             "avg_leverage": round(float(lev.mean()), 2) if len(lev) else 0.0,
             "max_leverage_used": round(float(lev.max()), 2) if len(lev) else 0.0,
             "liquidations": liq, "longest_losing_run": longest_losing_run(trades)}
        rows.append(r)
        curves[sz["label"]] = eq
        say(f"  {sz['label']:32} Sharpe {p['sharpe']:>5}  return {p['net_return_pct']:>8}%  "
            f"max DD {p['max_drawdown_pct']:>7}%  worst month {r['worst_month_pct']}%  "
            f"windows {r['windows_profitable']}  avg lev {r['avg_leverage']}x  {label}  "
            f"({time.time() - t0:.0f} s)")
    say(f"  {'hold the coins (spot basket)':32} Sharpe {b['sharpe']:>5}  return {b['net_return_pct']:>8}%  "
        f"max DD {b['max_drawdown_pct']:>7}%")

    # ---- pick the winner by the rule fixed above ----
    passed = [r for r in rows if r["verdict"] == "EDGE"]
    if passed:
        top = max(r["stats"]["sharpe"] for r in passed)
        near = [r for r in passed if r["stats"]["sharpe"] >= top - NEAR_BEST]
        # smallest money at risk first: risk sizes by %, vol targets ranked by their average leverage
        choice = min(near, key=lambda r: (r["avg_leverage"], r["stats"]["max_drawdown_pct"] * -1))
        msg = (f"CHOSEN: {choice['label']} (Sharpe {choice['stats']['sharpe']}, return "
               f"{choice['stats']['net_return_pct']}%, max drawdown {choice['stats']['max_drawdown_pct']}%, "
               f"worst month {choice['worst_month_pct']}%). {len(passed)} of {len(rows)} sizings passed.")
    else:
        choice = None
        msg = "No sizing passed the gate. Keeping 1 % risk per trade, cap 5x."

    tried = TRIED_BEFORE_1_5 + len(SIZINGS)
    lb_all, lb_fam = luck_bar(tried, years), luck_bar(30, years)
    luck = (f"Luck check: after {tried} settings in total, a worthless strategy could reach a Sharpe of about "
            f"{lb_all} by luck alone if every try were independent, or about {lb_fam} if they behave like ~30 "
            f"separate ideas (closer to the truth, since most tries are small changes of the same few ideas). "
            f"So a backtest Sharpe near 0.8 is NOT proof. The forward tests on live prices are the real judge.")
    say("\n" + msg)
    say(luck)
    res = {"strategy": name, "markets": list(mk), "years": round(years, 1), "rows": rows, "basket": b,
           "chosen": choice["label"] if choice else None, "message": msg, "luck": luck,
           "tried_total": tried, "monthly": [portfolio.month_stats(c, k) for k, c in curves.items()]
           + [portfolio.month_stats(basket, "hold the coins (spot basket)")]}
    save(res)
    return res


def save(res):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "sizing_research.json"), "w") as f:
        json.dump(res, f, indent=2, default=str)
    lines = [f"# {config.BOT_NAME} {config.VERSION}: how much to risk per trade", "",
             "1 % is the money lost if the stop is hit, not the stop distance. The stop is 3 x ATR away.", "",
             f"Setup: {res['strategy']} on {', '.join(res['markets'])}, {res['years']} years of test windows, cap 5x.", "",
             "| sizing | Sharpe | return % | max DD % | worst month % | windows up | 2x costs % | avg lev | liquidations | longest losing run | verdict |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        s = r["stats"]
        lines.append(f"| {r['label']} | {s['sharpe']} | {s['net_return_pct']} | {s['max_drawdown_pct']} | "
                     f"{r['worst_month_pct']} | {r['windows_profitable']} | {r['double_cost_return_pct']} | "
                     f"{r['avg_leverage']}x | {r['liquidations']} | {r['longest_losing_run']} | {r['verdict']} |")
    b = res["basket"]
    lines += [f"| hold the coins (spot basket) | {b['sharpe']} | {b['net_return_pct']} | {b['max_drawdown_pct']} | | | | 1x | | | |",
              "", res["message"], "", res["luck"], "", "## Month by month", ""]
    lines += portfolio.month_lines([m for m in res["monthly"] if m])
    with open(os.path.join(OUT, "sizing_research.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    print(f"{config.BOT_NAME} {config.VERSION}: risk per trade test. {len(SIZINGS)} sizings, "
          f"same walk-forward and gate. Takes about 10 to 25 minutes.\n")
    t0 = time.time()
    run()
    print(f"\nSaved results/sizing_research.md ({(time.time() - t0) / 60:.0f} minutes)")


if __name__ == "__main__":
    main()
