"""
leverage_mc.py  -  Leverage check for the BTC-only live bot (analysis only, changes nothing).

Question (Dec 18): with $15 on Lighter, how risky is the 2.2 bot at its current size (one $10
BTC order, about 0.7x) compared with 2x and 3x?

How it works
- Signal: the champion's breakout rule on BTC alone (close at its 20-day high), decided at the
  day's close, held the next day, exactly like 2.2.
- Size, set when a position opens and kept (coin amount fixed) while it is held:
    current: Lighter's smallest order, $10 (2.2 today)
    2x / 3x: 2 or 3 times the account's value at that moment, rounded DOWN to Lighter's BTC step.
             If that is below $10 (Lighter's minimum), the bot can't open and stays in cash.
- Costs: the engine's spread cost on every open and close, plus funding every day held.
- Lighter's real BTC margin rules (read by the 2.1 GitHub check from orderBookDetails):
  maintenance margin 1.2 % of the position, smallest order max(0.00007 BTC, $10).
  Cross margin: liquidated when value at the day's lowest price falls to the maintenance margin.
  A liquidation is counted as losing everything (cautious).
- 30 % total stop, like 2.2: checked once a day at the close (the bot runs once a day). At or
  below $10.50 it closes and stops for the rest of the year. Inside a day nothing watches it.
- Monte Carlo: 5,000 one-year paths built from 20-day blocks of history days. Cautious case:
  BTC's average return on days the bot held it cut in half, same ups and downs.

    python leverage_mc.py      writes results/research/leverage_15usd.md
"""
import os

import numpy as np
import pandas as pd

import research
from doom import engine

START, MIN_ORDER, MAINT, STOP = 15.0, 10.0, 0.012, 0.30
PATHS, DAYS, BLOCK, SEED = 5000, 365, 20, 7
CASES = (("Current (one $10 order)", None), ("2x", 2.0), ("3x", 3.0))


def btc_days(P):
    """One row per day: held (decided at yesterday's close), return, worst low move, funding,
    opened today (cost), closed at today's close (cost)."""
    w = engine.max_breakout(P, 20, "max")["BTC"].fillna(0.0)
    sig = (w > 0).astype(float)
    held = sig.shift(1).fillna(0.0)
    d = pd.DataFrame({"held": held, "ret": P["ret"]["BTC"].fillna(0.0),
                      "low": P["low_move"]["BTC"].fillna(0.0).clip(upper=0.0),
                      "fund": P["funding"]["BTC"].fillna(0.0),
                      "sig": sig})
    start = P["close"].index[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    return d[d.index >= start]


def size(lev, equity):
    if lev is None:
        return MIN_ORDER
    n = lev * equity
    return n if n >= MIN_ORDER else 0.0


def run_path(x, lev, cost):
    """x: array (days, 5) of held, ret, low, fund, sig. Returns (equity curve, stopped, liquidated)."""
    eq, notl, stopped, liq = START, 0.0, False, False
    curve = np.empty(len(x))
    pos = False
    for t in range(len(x)):
        held, r, low, f, sig = x[t]
        if pos and not (stopped or liq):
            if eq + notl * low <= MAINT * notl * (1 + low):          # liquidated inside the day
                eq, notl, pos, liq = 0.0, 0.0, False, True
            else:
                eq += notl * r - notl * f
                notl *= 1 + r
        # decide at this close
        if not (stopped or liq):
            if eq <= START * (1 - STOP):                              # 30 % total stop
                if pos:
                    eq -= notl * cost
                notl, pos, stopped = 0.0, False, True
            elif sig and not pos:
                n = size(lev, eq)
                if n:
                    notl, pos = n, True
                    eq -= n * cost
            elif not sig and pos:
                eq -= notl * cost
                notl, pos = 0.0, False
        curve[t] = eq
    return curve, stopped, liq


def history(d, lev, cost):
    x = d[["held", "ret", "low", "fund", "sig"]].to_numpy()
    curve, stopped, liq = run_path(x, lev, cost)
    years = len(curve) / 365.0
    dd = (curve / np.maximum.accumulate(curve) - 1).min()
    return {"total": (curve[-1] / START - 1) * 100,
            "yearly": ((curve[-1] / START) ** (1 / years) - 1) * 100 if curve[-1] > 0 else -100.0,
            "dd": dd * 100, "stopped": stopped, "liq": liq, "end": curve[-1]}


def monte_carlo(d, lev, cost, cut):
    x = d[["held", "ret", "low", "fund", "sig"]].to_numpy().copy()
    on = x[:, 0] > 0
    x[on, 1] -= (1 - cut) * x[on, 1].mean()
    rng = np.random.default_rng(SEED)
    n = len(x)
    yr, dd30, gone, liqs = [], 0, 0, 0
    for _ in range(PATHS):
        starts = rng.integers(0, n - BLOCK, size=DAYS // BLOCK + 1)
        idx = (starts[:, None] + np.arange(BLOCK)).ravel()[:DAYS]
        curve, stopped, liq = run_path(x[idx], lev, cost)
        yr.append(curve[-1] / START - 1)
        dd30 += stopped
        liqs += liq
        gone += curve[-1] <= START * 0.10
    yr = np.array(yr)
    return {"median": np.median(yr) * 100, "bad": np.percentile(yr, 5) * 100, "p_loss": (yr < 0).mean() * 100,
            "stop": dd30 / PATHS * 100, "gone": gone / PATHS * 100, "liq": liqs / PATHS * 100}


def main():
    P = research.research_panel(engine.COINS)
    d = btc_days(P)
    cost = float(engine.cost_per_side("BTC"))
    worst_day = d["low"].min() * 100
    out = ["# Leverage check: $15 account, BTC only (history test + Monte Carlo)", "",
           f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. History {d.index[0]:%Y-%m-%d} to "
           f"{d.index[-1]:%Y-%m-%d} ({len(d)} days). BTC held on {d['held'].mean() * 100:.0f} % of days.",
           "Lighter's real BTC rules: smallest order $10, maintenance margin 1.2 %. Analysis only: 2.2's live "
           "settings are unchanged.",
           f"Worst BTC fall inside one day in this history: {worst_day:.1f} %.", "",
           "## History", "", "| Size | Total | Per year | Worst drop | Hit the 30 % stop | Liquidated |",
           "|---|---|---|---|---|---|"]
    for name, lev in CASES:
        h = history(d, lev, cost)
        out.append(f"| {name} | {h['total']:+.1f} % | {h['yearly']:+.1f} % | {h['dd']:.1f} % | "
                   f"{'yes' if h['stopped'] else 'no'} | {'yes' if h['liq'] else 'no'} |")
    for label, cut in (("As tested", 1.0), ("Cautious: half the edge", 0.5)):
        out += ["", f"## Monte Carlo, one year: {label}", "",
                "| Size | Typical year | Bad year (1 in 20) | Losing year | Hit the 30 % stop | Lose 90 %+ | Liquidated |",
                "|---|---|---|---|---|---|---|"]
        for name, lev in CASES:
            s = monte_carlo(d, lev, cost, cut)
            out.append(f"| {name} | {s['median']:+.1f} % | {s['bad']:+.1f} % | {s['p_loss']:.0f} % | "
                       f"{s['stop']:.1f} % | {s['gone']:.2f} % | {s['liq']:.2f} % |")
    out += ["", "Liquidation distance (whole $15 account behind one position, maintenance 1.2 %): "
            "at 2x BTC has to fall about 49 % in a day, at 3x about 33 %. The 30 % total stop is checked only "
            "once a day, so a big fall inside a day can go past it."]
    text = "\n".join(out) + "\n"
    os.makedirs(research.OUT, exist_ok=True)
    with open(os.path.join(research.OUT, "leverage_15usd.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
