"""
sizing_mc.py  -  Monte Carlo sizing study for the breakout book (analysis only, changes nothing).

Takes the breakout book's daily results since 2023 (history test, research prices), rescales
them to several yearly-volatility targets, and draws 5,000 one-year paths by resampling
20-day blocks (keeps streaks of good and bad days together). Reports, for each target, the
typical year, a bad year (5th percentile) and the chance of a 20 % or 30 % drop.

Because a history test flatters a rule, it also runs a cautious case with half the edge
(the average daily profit cut in half, same ups and downs).

    python sizing_mc.py      writes results/research/sizing.md
"""
import os

import numpy as np
import pandas as pd

import research
from doom import engine

TARGETS = [0.10, 0.15, 0.20, 0.30]
PATHS, DAYS, BLOCK, SEED = 5000, 365, 20, 11


def paths(x, rng):
    n = len(x)
    starts = rng.integers(0, n - BLOCK, size=(PATHS, DAYS // BLOCK + 1))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(PATHS, -1)[:, :DAYS]
    return x[idx]


def summary(r):
    eq = np.cumprod(1 + np.clip(r, -0.99, None), axis=1)
    dd = (eq / np.maximum.accumulate(eq, axis=1) - 1).min(axis=1)
    yr = eq[:, -1] - 1
    return {"median": np.median(yr) * 100, "bad": np.percentile(yr, 5) * 100,
            "p_loss": (yr < 0).mean() * 100, "p_dd20": (dd <= -0.20).mean() * 100,
            "p_dd30": (dd <= -0.30).mean() * 100}


def main():
    P = research.research_panel(engine.COINS)
    w = engine.max_breakout(P, 20, "max")
    start = P["close"].index[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    base = engine.run(w, P, engine.DAY, 0.10)
    pnl = base["pnl"].loc[start:].values
    vol = pnl.std() * np.sqrt(365)
    lines = ["# Sizing study: breakout book (Monte Carlo, history test)", "",
             f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC from {len(pnl)} days "
             f"({start:%Y-%m-%d} to {P['close'].index[-1]:%Y-%m-%d}). Realised yearly volatility at the 10 % "
             f"target: {vol * 100:.1f} %. Most leverage used at 10 %: {float(base['gross'].max()):.2f}x.", "",
             f"{PATHS:,} one-year paths, 20-day blocks. Scaling is linear (costs scale too); the 30x and "
             "margin caps were never close at these sizes.", ""]
    for label, cut in (("As tested", 1.0), ("Cautious: half the edge", 0.5)):
        x = pnl - (1 - cut) * pnl.mean()
        lines += [f"## {label}", "", "| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year "
                  "| Chance of a 20 % drop | Chance of a 30 % drop |", "|---|---|---|---|---|---|"]
        for t in TARGETS:
            rng = np.random.default_rng(SEED)
            s = summary(paths(x * (t / 0.10), rng))
            lines.append(f"| {t * 100:.0f} % | {s['median']:+.1f} % | {s['bad']:+.1f} % | {s['p_loss']:.0f} % "
                         f"| {s['p_dd20']:.1f} % | {s['p_dd30']:.1f} % |")
        lines.append("")
    lines += ["Reading: the safety line suggested on Dec 13 was a chance of a 30 % drop below about 5 %. "
              "Paper books stay at 10 % until forward days confirm the edge; this table only says how far "
              "size could go later."]
    out = "\n".join(lines) + "\n"
    os.makedirs(research.OUT, exist_ok=True)
    with open(os.path.join(research.OUT, "sizing.md"), "w", encoding="utf-8") as f:
        f.write(out)
    print(out)


if __name__ == "__main__":
    main()
