"""
pyramid_mc.py  -  Adding to winners on the live BTC bot ($15), risk numbers only (changes nothing).

Plan: strategies/pyramid_test_plan.md, part B. Same data, costs, Lighter rules (smallest order $10,
maintenance 1.2 %), once-a-day 30 % stop and Monte Carlo as leverage_mc.py.
- Plain 2x: open at 2x the account (at most $15), hold until the signal ends (today's 2.2.1).
- Pyramid: open at 2x, add 1x of the account when the trade is `step` up from entry, another 1x at
  2 x `step` up, so at most 4x. Adds are kept until the trade closes. Never adds to a losing trade.

    python pyramid_mc.py      writes results/research/pyramid_15usd.md
"""
import os

import numpy as np
import pandas as pd

import leverage_mc as L
import research
from doom import engine

CASES = (("Plain 2x (today)", None), ("2x, add at +5 %, up to 4x", 0.05), ("2x, add at +10 %, up to 4x", 0.10))


def run_path(x, step, cost):
    eq, notl, pos, stopped, liq = L.START, 0.0, False, False, False
    unit, gain, adds = 0.0, 0.0, 0
    curve = np.empty(len(x))
    for t in range(len(x)):
        held, r, low, f, sig = x[t]
        if pos and not (stopped or liq):
            if eq + notl * low <= L.MAINT * notl * (1 + low):
                eq, notl, pos, liq = 0.0, 0.0, False, True
            else:
                eq += notl * r - notl * f
                notl *= 1 + r
                gain = (1 + gain) * (1 + r) - 1
        if not (stopped or liq):
            if eq <= L.START * (1 - L.STOP):
                if pos:
                    eq -= notl * cost
                notl, pos, stopped = 0.0, False, True
            elif sig and not pos:
                unit = min(eq, L.START)
                n = 2.0 * unit
                if n >= L.MIN_ORDER:
                    notl, pos, gain, adds = n, True, 0.0, 0
                    eq -= n * cost
            elif not sig and pos:
                eq -= notl * cost
                notl, pos = 0.0, False
            elif pos and step and adds < 2 and gain >= step * (adds + 1) and unit >= L.MIN_ORDER:
                notl += unit
                adds += 1
                eq -= unit * cost
        curve[t] = eq
    return curve, stopped, liq


def stats_history(d, step, cost):
    x = d[["held", "ret", "low", "fund", "sig"]].to_numpy()
    curve, stopped, liq = run_path(x, step, cost)
    yrs = len(curve) / 365.0
    daily = pd.Series(curve).pct_change().dropna()
    return {"yearly": ((curve[-1] / L.START) ** (1 / yrs) - 1) * 100, "dd": (curve / np.maximum.accumulate(curve) - 1).min() * 100,
            "sharpe": daily.mean() / daily.std() * np.sqrt(365) if daily.std() else 0.0, "stopped": stopped}


def mc(d, step, cost, cut):
    x = d[["held", "ret", "low", "fund", "sig"]].to_numpy().copy()
    on = x[:, 0] > 0
    x[on, 1] -= (1 - cut) * x[on, 1].mean()
    rng = np.random.default_rng(L.SEED)
    n, yr, stop, liq = len(x), [], 0, 0
    for _ in range(L.PATHS):
        s = rng.integers(0, n - L.BLOCK, size=L.DAYS // L.BLOCK + 1)
        idx = (s[:, None] + np.arange(L.BLOCK)).ravel()[:L.DAYS]
        c, st, lq = run_path(x[idx], step, cost)
        yr.append(c[-1] / L.START - 1); stop += st; liq += lq
    yr = np.array(yr)
    return {"median": np.median(yr) * 100, "bad": np.percentile(yr, 5) * 100, "stop": stop / L.PATHS * 100,
            "liq": liq / L.PATHS * 100}


def main():
    P = research.research_panel(engine.COINS)
    d = L.btc_days(P)
    cost = float(engine.cost_per_side("BTC"))
    out = ["# Adding to winners: live BTC bot on $15 (history test + Monte Carlo)", "",
           f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. History {d.index[0]:%Y-%m-%d} to {d.index[-1]:%Y-%m-%d}. "
           "Plan: strategies/pyramid_test_plan.md part B. Analysis only: 2.2.1 unchanged.", "",
           "## History", "", "| Size | Per year | Worst drop | Sharpe | Hit the 30 % stop |", "|---|---|---|---|---|"]
    for name, step in CASES:
        h = stats_history(d, step, cost)
        out.append(f"| {name} | {h['yearly']:+.1f} % | {h['dd']:.1f} % | {h['sharpe']:.2f} | {'yes' if h['stopped'] else 'no'} |")
    for label, cut in (("As tested", 1.0), ("Cautious: half the edge", 0.5)):
        out += ["", f"## Monte Carlo, one year: {label}", "",
                "| Size | Typical year | Bad year (1 in 20) | Hit the 30 % stop | Liquidated |", "|---|---|---|---|---|"]
        for name, step in CASES:
            s = mc(d, step, cost, cut)
            out.append(f"| {name} | {s['median']:+.1f} % | {s['bad']:+.1f} % | {s['stop']:.1f} % | {s['liq']:.2f} % |")
    text = "\n".join(out) + "\n"
    with open(os.path.join(research.OUT, "pyramid_15usd.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
