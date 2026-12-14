"""Doom Bot 1.9, optional. Run: python bear_stress_1_9.py
Bear-year stress test (fake data only, no download): what does each 1.9 test do in a year shaped like 2026?
Plants a common market path in the last 365 days: -50% over 7 months, +35% over 2, -45% over 3.
The third market adds short squeezes: on about 1.5% of days each coin jumps +25% to +60% in a day
(the high of that day goes 30% further), then gives it all back over 5 days (so the year ends where it would have). Real coins do this,
and it is what hurts the short side most (AUT/ACFR paper, RESEARCH_1_9.md row 82)."""
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")   # folder with the bot's .py files
import panel
import portfolio_lab as L


def add_bear_year(P):
    n = len(P["ret"])
    drift = np.zeros(n)
    a = n - 365
    drift[a:a + 210] = np.log(0.50) / 210
    drift[a + 210:a + 270] = np.log(1.35) / 60
    drift[a + 270:] = np.log(0.55) / (n - a - 270)
    d = pd.Series(np.exp(drift) - 1, index=P["ret"].index)
    Q = dict(P)
    Q["ret"] = (1 + P["ret"]).mul(1 + d, axis=0) - 1
    first = P["close"].bfill().iloc[0]
    Q["close"] = (1 + Q["ret"].fillna(0)).cumprod() * first
    Q["close"] = Q["close"].where(P["close"].notna())
    Q["high_move"] = (1 + P["high_move"]).mul(1 + d, axis=0) - 1
    Q["low_move"] = (1 + P["low_move"]).mul(1 + d, axis=0) - 1
    return Q


def add_squeezes(P, seed, chance=0.015):
    """Sudden one-day jumps up in the last 365 days, all given back over the next 5 days."""
    rng = np.random.default_rng(seed)
    Q = dict(P)
    ret = P["ret"].copy()
    high = P["high_move"].copy()
    n = len(ret)
    for c in ret.columns:
        j = ret.columns.get_loc(c)
        for d in range(n - 365, n - 6):
            if np.isnan(ret.iat[d, j]) or rng.random() >= chance:
                continue
            jump = rng.uniform(0.25, 0.60)
            ret.iat[d, j] = (1 + ret.iat[d, j]) * (1 + jump) - 1
            high.iat[d, j] = (1 + high.iat[d, j]) * (1 + 1.3 * jump) - 1
            back = (1 + jump) ** (-1.0 / 5)            # give it all back over 5 days, so the year ends in the same place
            for k in range(1, 6):
                ret.iat[d + k, j] = (1 + ret.iat[d + k, j]) * back - 1
    Q["ret"] = ret
    Q["high_move"] = high
    first = P["close"].bfill().iloc[0]
    Q["close"] = ((1 + ret.fillna(0)).cumprod() * first).where(P["close"].notna())
    return Q


def last_year(res, n=365):
    pnl = res["pnl"].iloc[-n:]
    eq = (1 + pnl).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    g = res["gross"].iloc[-n:] if "gross" in res else pd.Series(np.nan)
    return 100 * (eq.iloc[-1] - 1), 100 * dd, float(g.mean()), float((g > 0.05).mean() * 100)


rows = []
for label, mom, squeeze in (("no edge", 0.0, False), ("trend edge", 0.6, False),
                            ("trend edge + squeezes", 0.6, True)):
    for seed in (21, 22, 23):
        P = add_bear_year(panel.synthetic_daily(n_coins=14, years=4, seed=seed, momentum=mom))
        if squeeze:
            P = add_squeezes(P, seed)
        mkt = (1 + P["ret"].iloc[-365:].mean(axis=1).fillna(0)).prod() - 1
        tests = {k: (v[0], v[1][0], v[4]) for k, v in L.FAMILIES_1_9.items() if k != "oi_aggressor"}
        tests["max_breakout@10%"] = (L.max_breakout, {"lookback": 20, "variant": "max"}, 0.10)
        for name, (fn, kw, tv) in tests.items():
            res = L.run(fn(P, **kw), P, L.DAY, tv)
            r, dd, g, inm = last_year(res)
            wiped = bool(res.get("wiped", False))
            rows.append((label, seed, name, round(100 * mkt, 1), round(r, 1), round(dd, 1), round(g, 2), round(inm),
                         int(wiped)))

df = pd.DataFrame(rows, columns=["market", "seed", "test", "coins_avg_%", "year_%", "worst_drop_%",
                                 "avg_gross", "days_in_%", "wiped"])
pd.set_option("display.width", 200)
print(df.groupby(["market", "test"])[["coins_avg_%", "year_%", "worst_drop_%", "avg_gross", "days_in_%", "wiped"]]
      .mean().round(1).to_string())
