"""
three_tests.py  -  Three ideas for more profit at the same ~5 % stop chance (analysis only, changes nothing).

Plan: strategies/three_tests_plan.md, written before any result.

    python three_tests.py      writes results/research/three_tests_15usd.md
"""
import os

import numpy as np
import pandas as pd

import leverage_mc as L
import research
from doom import engine

SIZES = (2.0, 2.5, 3.0, 3.5, 4.0)
STOP_OK = 5.5


def frac_signals(P, coin, lookbacks):
    c = P["close"][coin]
    parts = [(c >= c.rolling(n, min_periods=n).max()).astype(float) for n in lookbacks]
    return sum(parts) / len(parts)


def build(P, case):
    """Array (days, coins, 5): frac decided at this close, ret, low, funding, plus each coin's share of size."""
    start = P["close"].index[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    if case == "blend":
        coins, fr = ["BTC"], [frac_signals(P, "BTC", (10, 20, 50))]
    elif case == "split":
        coins, fr = ["BTC", "ETH"], [frac_signals(P, c, (20,)) for c in ("BTC", "ETH")]
    else:
        coins, fr = ["BTC"], [frac_signals(P, "BTC", (20,))]
    share = 1.0 / len(coins)
    arr = []
    for c, f in zip(coins, fr):
        d = pd.DataFrame({"frac": f.fillna(0.0), "ret": P["ret"][c].fillna(0.0),
                          "low": P["low_move"][c].fillna(0.0).clip(upper=0.0),
                          "fund": P["funding"][c].fillna(0.0), "share": share})
        arr.append(d[d.index >= start].to_numpy())
    idx = P["close"].index[P["close"].index >= start]
    return np.stack(arr, axis=1), idx


def run_path(x, lev, cost, hourly=None):
    """x: (days, coins, 5). Returns (equity curve, stopped)."""
    n_c = x.shape[1]
    eq, stopped = L.START, False
    notl = np.zeros(n_c)
    last_frac = np.zeros(n_c)
    curve = np.empty(len(x))
    stop_line = L.START * (1 - L.STOP)
    for t in range(len(x)):
        frac, r, low, f, share = (x[t, :, k] for k in range(5))
        if not stopped and notl.any():
            worst = eq + float(np.sum(notl * low))
            if hourly is not None and worst <= stop_line:            # hourly check catches it inside the day
                eq = stop_line - float(notl.sum()) * (hourly + cost)
                notl[:] = 0.0
                stopped = True
            elif worst <= L.MAINT * float(np.sum(notl * (1 + low))):
                eq, notl[:], stopped = 0.0, 0.0, True
            else:
                eq += float(np.sum(notl * r - notl * f))
                notl *= 1 + r
        if not stopped:
            if eq <= stop_line:                                       # the daily check at the close
                eq -= float(notl.sum()) * cost
                notl[:] = 0.0
                stopped = True
            else:
                unit = min(eq, L.START)
                for i in range(n_c):
                    tgt = lev * unit * share[i] * frac[i]
                    if tgt < L.MIN_ORDER:
                        tgt = 0.0
                    if notl[i] == 0.0 and tgt > 0:
                        notl[i] = tgt
                        eq -= tgt * cost
                    elif notl[i] > 0 and tgt == 0.0:
                        eq -= notl[i] * cost
                        notl[i] = 0.0
                    elif notl[i] > 0 and frac[i] != last_frac[i] and abs(tgt - notl[i]) >= L.MIN_ORDER:
                        eq -= abs(tgt - notl[i]) * cost
                        notl[i] = tgt
                last_frac = frac.copy()
        curve[t] = max(eq, 0.0)
    return curve, stopped


def history(x, lev, cost, hourly=None):
    curve, stopped = run_path(x, lev, cost, hourly)
    yrs = len(curve) / 365.0
    daily = pd.Series(curve).pct_change().fillna(0.0)
    return {"yearly": ((curve[-1] / L.START) ** (1 / yrs) - 1) * 100,
            "dd": (curve / np.maximum.accumulate(curve) - 1).min() * 100,
            "sharpe": daily.mean() / daily.std() * np.sqrt(365) if daily.std() else 0.0,
            "stopped": stopped, "daily": daily}


_CACHE = {}


def mc(x, lev, cost, cut, hourly=None):
    key = (id(x), lev, cut, hourly)
    if key in _CACHE:
        return _CACHE[key]
    _CACHE[key] = _mc(x, lev, cost, cut, hourly)
    return _CACHE[key]


def _mc(x, lev, cost, cut, hourly=None):
    x = x.copy()
    for i in range(x.shape[1]):
        on = x[:-1, i, 0] > 0                                          # held the next day
        if on.any():
            x[1:, i, 1][on] -= (1 - cut) * x[1:, i, 1][on].mean()
    rng = np.random.default_rng(L.SEED)
    n, yr, stop = len(x), [], 0
    for _ in range(L.PATHS):
        s = rng.integers(0, n - L.BLOCK, size=L.DAYS // L.BLOCK + 1)
        idx = (s[:, None] + np.arange(L.BLOCK)).ravel()[:L.DAYS]
        c, st = run_path(x[idx], lev, cost, hourly)
        yr.append(c[-1] / L.START - 1)
        stop += st
    yr = np.array(yr)
    return {"median": np.median(yr) * 100, "bad": np.percentile(yr, 5) * 100, "stop": stop / L.PATHS * 100}


def pick_size(x, cost, hourly=None):
    rows, best = [], None
    for lev in SIZES:
        m = mc(x, lev, cost, 1.0, hourly)
        rows.append((lev, m))
        if m["stop"] <= STOP_OK:
            best = lev
    return best, rows


def line(name, lev, h, m, mh):
    return (f"| {name} | {lev:g}x | {h['yearly']:+.1f} % | {h['dd']:.1f} % | {h['sharpe']:.2f} | "
            f"{m['median']:+.1f} % | {m['stop']:.1f} % | {mh['stop']:.1f} % |")


def main():
    P = research.research_panel(engine.COINS)
    cost = float(engine.cost_per_side("BTC"))
    xb, idx = build(P, "plain")
    out = ["# Three tests: more profit at the same ~5 % stop chance ($15, Lighter rules)", "",
           f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. History {idx[0]:%Y-%m-%d} to {idx[-1]:%Y-%m-%d}. "
           "Plan: strategies/three_tests_plan.md. Analysis only: 2.2.1 unchanged.",
           "Stop chance = chance of hitting the 30 % stop in a year (Monte Carlo). Size = largest of 2x-4x with a stop "
           f"chance of at most {STOP_OK} %.", "",
           "| Version | Size | Per year (history) | Worst drop | Sharpe | Typical year (MC) | Stop chance | Stop chance, half edge |",
           "|---|---|---|---|---|---|---|---|"]
    base_h = history(xb, 2.0, cost)
    out.append(line("Today: BTC, daily stop check", 2.0, base_h, mc(xb, 2.0, cost, 1.0), mc(xb, 2.0, cost, 0.5)))
    res = {}
    # 1. hourly stop
    for slip in (0.01, 0.02):
        h = history(xb, 2.0, cost, slip)
        out.append(line(f"1. Hourly stop check ({slip * 100:.0f} % slip), same size", 2.0, h,
                        mc(xb, 2.0, cost, 1.0, slip), mc(xb, 2.0, cost, 0.5, slip)))
    lev1, rows1 = pick_size(xb, cost, 0.01)
    if lev1:
        h = history(xb, lev1, cost, 0.01)
        res["hourly"] = (lev1, h)
        out.append(line("1. Hourly stop check (1 % slip), sized to ~5 %", lev1, h, mc(xb, lev1, cost, 1.0, 0.01),
                        mc(xb, lev1, cost, 0.5, 0.01)))
    # 2 and 3
    X = {k: build(P, k)[0] for k in ("blend", "split")}
    for key, name in (("blend", "2. 10/20/50-day blend on BTC"), ("split", "3. BTC + ETH, half each")):
        x = X[key]
        lev, rows = pick_size(x, cost)
        if not lev:
            out.append(f"| {name} | none fits | | | | | over {STOP_OK} % at 2x | |")
            continue
        h = history(x, lev, cost)
        res[key] = (lev, h)
        out.append(line(f"{name}, sized to ~5 %", lev, h, mc(x, lev, cost, 1.0), mc(x, lev, cost, 0.5)))
    out += ["", "## Pass or fail (ideas 2 and 3: beat today's BTC 2x on return and Sharpe, luck p < 0.025)", ""]
    for key, name in (("blend", "2. 10/20/50-day blend on BTC"), ("split", "3. BTC + ETH")):
        if key not in res:
            out.append(f"- {name}: no size keeps the stop chance near 5 %. NO EDGE.")
            continue
        lev, h = res[key]
        p = research.p_one_sided((h["daily"] - base_h["daily"]).iloc[1:])
        ok = h["yearly"] > base_h["yearly"] and h["sharpe"] > base_h["sharpe"] and p < 0.025
        out.append(f"- {name} at {lev:g}x: {h['yearly']:+.1f} %/yr vs {base_h['yearly']:+.1f} %, Sharpe {h['sharpe']:.2f} vs "
                   f"{base_h['sharpe']:.2f}, luck p = {p:.3f}. **{'PASS (paper candidate)' if ok else 'NO EDGE'}**")
    out += ["", "## Size search (stop chance as tested)", ""]
    for name, rows in (("1. Hourly stop (1 % slip)", rows1),):
        out.append(f"- {name}: " + ", ".join(f"{l:g}x {m['stop']:.1f} %" for l, m in rows))
    for key, name in (("blend", "2. Blend"), ("split", "3. BTC + ETH")):
        _, rows = pick_size(X[key], cost)
        out.append(f"- {name}: " + ", ".join(f"{l:g}x {m['stop']:.1f} %" for l, m in rows))
    _, rows0 = pick_size(xb, cost)
    out.append("- Today's BTC, daily check: " + ", ".join(f"{l:g}x {m['stop']:.1f} %" for l, m in rows0))
    text = "\n".join(out) + "\n"
    with open(os.path.join(research.OUT, "three_tests_15usd.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
