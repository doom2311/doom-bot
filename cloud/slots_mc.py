"""
slots_mc.py  -  Size check for a small live account (analysis only, changes nothing).

Question (Dec 15): with $15 on Lighter, how risky is it to hold 1, 2, 3 or 5 positions of a
fixed $10 each (Lighter's smallest order is $10 of position, not $10 of margin), picked from
the champion's breakout signals?

How it works
- Signal: max_breakout(20, max) on the 18 research coins, decided at the day's close and held
  the next day, exactly like the champion. A coin is a candidate only on days it closes at its
  20-day high.
- Slots: when more coins signal than there are slots, the bot takes the ones the champion
  itself would weight most (its weight is 1 / 30-day volatility, so calmer coins first).
- Each position opens at $10 at the close and keeps its coin amount while held (no topping up).
  Funding and the engine's spread costs are charged on every open and close.
- Margin: cross margin, the whole account behind all positions. The account is liquidated when
  equity, at the worst intraday low of the day, falls to the maintenance margin. Maintenance is
  ASSUMED to be half the initial margin at Lighter's max leverage for the coin (1 % for BTC/ETH,
  5 % for 10x coins). Lighter's real numbers are not checked from here.
- Daily stop (optional): like Doom Bot 2.1, one stop per position, set so all of them together
  lose at most the day's allowance ($0.30). A hit position is closed for the day at the stop
  price minus 0.1 % slippage and can reopen at that day's close.
- Monte Carlo: 5,000 one-year paths, 20-day blocks of the history days, as in sizing_mc.py.
  Cautious case: the average daily profit cut in half, same ups and downs.

    python slots_mc.py      writes results/research/slots_15usd.md
"""
import os

import numpy as np
import pandas as pd

import research
from doom import engine

START_CASH, NOTIONAL, STOP_USD, SLIP = 15.0, 10.0, 0.30, 0.001
PATHS, DAYS, BLOCK, SEED = 5000, 365, 20, 11


def mm_rate(c):
    return 0.5 / engine.max_lev(c)


def simulate(P, w, coins, slots, stop_usd=None):
    C = P["close"][coins]
    R = P["ret"][coins].fillna(0.0)
    L = P["low_move"][coins].fillna(0.0)
    F = P["funding"][coins].fillna(0.0)
    W = w[coins]
    idx = C.index
    start = idx[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    held, entry, low_since = {}, {}, {}
    rows, episodes = [], []
    for t in range(1, len(idx)):
        pnl = worst = notl = maint = init = 0.0
        stopped = set()
        if held:
            prev = C.iloc[t - 1]
            notl = sum(b * prev[c] for c, b in held.items())
            d = stop_usd / notl if (stop_usd and notl) else None
            for c, b in held.items():
                n0 = b * prev[c]
                maint += n0 * mm_rate(c)
                init += n0 / engine.max_lev(c)
                pnl -= n0 * F[c].iloc[t]
                lm = L[c].iloc[t]
                low_since[c] = min(low_since[c], prev[c] * (1 + lm))
                if d is not None and lm <= -d:
                    pnl -= n0 * (d + SLIP)
                    worst -= n0 * (d + SLIP)
                    stopped.add(c)
                else:
                    pnl += n0 * R[c].iloc[t]
                    worst += n0 * min(lm, 0.0)
        # decide at this close
        today = W.iloc[t]
        cand = today[today > 0].sort_values(ascending=False)
        target = list(cand.index[:slots])
        px = C.iloc[t]
        for c in list(held):
            if c in stopped or c not in target:
                if c not in stopped:
                    pnl -= held[c] * px[c] * engine.cost_per_side(c)
                episodes.append((c, entry[c], low_since[c] / entry[c] - 1, idx[t] >= start))
                del held[c], entry[c], low_since[c]
        for c in target:
            if c not in held and pd.notna(px[c]):
                held[c] = NOTIONAL / px[c]
                entry[c] = low_since[c] = px[c]
                pnl -= NOTIONAL * engine.cost_per_side(c)
        if idx[t] >= start:
            rows.append((pnl, worst, notl, maint, init, len(stopped)))
    return np.array(rows), episodes


def paths(x, rng):
    n = len(x)
    starts = rng.integers(0, n - BLOCK, size=(PATHS, DAYS // BLOCK + 1))
    idx = (starts[:, :, None] + np.arange(BLOCK)).reshape(PATHS, -1)[:, :DAYS]
    return x[idx]


def monte_carlo(rows, cut):
    x = rows.copy()
    x[:, 0] = x[:, 0] - (1 - cut) * x[:, 0].mean()
    X = paths(x, np.random.default_rng(SEED))
    pnl, worst, maint, init = X[..., 0], X[..., 1], X[..., 3], X[..., 4]
    eq = np.full(PATHS, START_CASH)
    peak = eq.copy()
    dd = np.zeros(PATHS)
    dead = np.zeros(PATHS, bool)
    for t in range(DAYS):
        can = (~dead) & (eq * engine.MARGIN_USE >= init[:, t])        # cannot open what margin won't carry
        liq = can & (eq + worst[:, t] <= maint[:, t]) & (maint[:, t] > 0)
        eq = np.where(liq, 0.0, np.where(can, eq + pnl[:, t], eq))
        dead |= liq | (eq <= 0)
        eq = np.maximum(eq, 0.0)
        peak = np.maximum(peak, eq)
        dd = np.minimum(dd, eq / peak - 1)
    yr = eq / START_CASH - 1
    return {"median": np.median(yr) * 100, "bad": np.percentile(yr, 5) * 100,
            "p_loss": (yr < 0).mean() * 100, "dd30": (dd <= -0.30).mean() * 100,
            "dd50": (dd <= -0.50).mean() * 100, "lost90": (yr <= -0.90).mean() * 100,
            "liq": dead.mean() * 100}


def history(rows):
    pnl = rows[:, 0]
    eq = START_CASH + np.cumsum(pnl)
    dd = (eq / np.maximum.accumulate(np.maximum(eq, 1e-9)) - 1).min()
    return {"total": (eq[-1] / START_CASH - 1) * 100, "dd": dd * 100,
            "days_in": (rows[:, 2] > 0).mean() * 100, "avg_lev": rows[:, 2].mean() / START_CASH,
            "max_lev": rows[:, 2].max() / START_CASH, "stops": int((rows[:, 5] > 0).sum())}


def main():
    P = research.research_panel(engine.COINS)
    w = engine.max_breakout(P, 20, "max")
    coins = list(P["close"].columns)
    start = P["close"].index[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    cases = [("1 position", coins, 1), ("2 positions", coins, 2), ("3 positions", coins, 3),
             ("5 positions", coins, 5), ("BTC only, 1 position", ["BTC"], 1)]
    res = {}
    for name, cs, n in cases:
        for stop in (None, STOP_USD):
            rows, eps = simulate(P, w, cs, n, stop)
            res[(name, stop)] = (rows, eps)

    out = ["# Size check: $15 account, fixed $10 positions (history test + Monte Carlo)", "",
           f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. History {start:%Y-%m-%d} to "
           f"{P['close'].index[-1]:%Y-%m-%d} ({len(res[cases[0][0], None][0])} days), 18 coins, research prices.",
           "Assumptions are in slots_mc.py. Maintenance margin is assumed, not read from Lighter.", "",
           "## History (no Monte Carlo)", "",
           "| Case | Daily stop | Total | Worst drop | Days holding | Avg / max leverage | Days a stop hit |",
           "|---|---|---|---|---|---|---|"]
    for name, _, n in cases:
        for stop in (None, STOP_USD):
            h = history(res[(name, stop)][0])
            out.append(f"| {name} | {'$0.30' if stop else 'none'} | {h['total']:+.1f} % | {h['dd']:.1f} % | "
                       f"{h['days_in']:.0f} % | {h['avg_lev']:.2f}x / {h['max_lev']:.2f}x | {h['stops']} |")
    for label, cut in (("As tested", 1.0), ("Cautious: half the edge", 0.5)):
        out += ["", f"## Monte Carlo, one year: {label}", "",
                "| Case | Daily stop | Typical year | Bad year (1 in 20) | Losing year | 30 % drop | 50 % drop "
                "| Lose over 90 % | Liquidated |", "|---|---|---|---|---|---|---|---|---|"]
        for name, _, n in cases:
            for stop in (None, STOP_USD):
                s = monte_carlo(res[(name, stop)][0], cut)
                out.append(f"| {name} | {'$0.30' if stop else 'none'} | {s['median']:+.1f} % | {s['bad']:+.1f} % | "
                           f"{s['p_loss']:.0f} % | {s['dd30']:.1f} % | {s['dd50']:.1f} % | {s['lost90']:.2f} % | "
                           f"{s['liq']:.2f} % |")
    # liquidation distance per position, and how often history went that far
    out += ["", "## Per position: liquidation distance and how often history got there", "",
            "Isolated $2 margin at 5x on a $10 position: liquidated when the price falls 20 % minus the "
            "maintenance margin (about 19 % for BTC/ETH, 18 % for 20x coins, 15 % for 10x coins).", "",
            "| Case | Positions opened | Worst fall from entry | Fell 10 %+ | Fell 15 %+ (10x coins liquidated) | Fell 19 %+ |",
            "|---|---|---|---|---|---|"]
    for name, _, n in cases:
        eps = [e for e in res[(name, None)][1] if e[3]]
        falls = np.array([e[2] for e in eps])
        out.append(f"| {name} | {len(eps)} | {falls.min() * 100:.1f} % | {(falls <= -0.10).sum()} | "
                   f"{(falls <= -0.15).sum()} | {(falls <= -0.19).sum()} |")
    text = "\n".join(out) + "\n"
    os.makedirs(research.OUT, exist_ok=True)
    with open(os.path.join(research.OUT, "slots_15usd.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
