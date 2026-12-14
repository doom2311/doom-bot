"""
selftest.py  -  checks that run in the workflow BEFORE any book is updated.
If one fails, the daily run writes nothing but a failed line in results/runs.csv.

    python selftest.py
"""
import os
import shutil
import sys
import tempfile

import numpy as np
import pandas as pd

import json

from doom import books, engine, ideas, prices  # noqa: F401

FAILS = []


def check(name, ok, detail=""):
    print(f"{'PASS' if ok else 'FAIL'}  {name}{('  ' + detail) if detail and not ok else ''}")
    if not ok:
        FAILS.append(name)


def synthetic(n_coins=8, days=420, seed=7, end="2026-12-13"):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(end=end, periods=days, freq="1D", tz="UTC")
    coins = engine.COINS[:n_coins]
    drift = rng.normal(0, 0.002, n_coins)
    r = rng.normal(0, 0.035, (days, n_coins))
    for t in range(1, days):                       # some momentum so rules trade
        r[t] += 0.15 * r[t - 1] + drift
    close = pd.DataFrame(100 * np.exp(np.cumsum(r, axis=0)), index=idx, columns=coins)
    close.iloc[:60, -1] = np.nan                   # one coin lists later
    ret = close / close.shift(1) - 1
    listed = close.notna() & close.shift(1).notna()
    hi = close * (1 + np.abs(rng.normal(0, 0.02, close.shape)))
    lo = close * (1 - np.abs(rng.normal(0, 0.02, close.shape)))
    prev = close.shift(1)
    return {"close": close, "ret": ret.where(listed),
            "funding": pd.DataFrame(rng.normal(0.0003, 0.0002, close.shape), index=idx, columns=coins),
            "high_move": hi / prev - 1, "low_move": lo / prev - 1,
            "volume": pd.DataFrame(rng.lognormal(10, 0.5, close.shape), index=idx, columns=coins).where(close.notna())}


def cut(P, k):
    return {key: v.iloc[:k] for key, v in P.items()}


SPECS = {
    "champion/max_breakout": {"family": "max_breakout", "settings": {"lookback": 20, "variant": "max"},
                              "target_vol": 0.10, "start": "2026-10-01", "start_cash": 1000,
                              "version": "t", "role": "champion", "name": "max_breakout"},
    "champion/tsmom_28_5": {"family": "tsmom_28_5_sliced", "settings": {}, "target_vol": 0.10,
                            "start": "2026-10-01", "start_cash": 1000,
                            "version": "t", "role": "champion", "name": "tsmom_28_5"},
}


def test_no_lookahead(P):
    n = len(P["close"])
    for spec in SPECS.values():
        f = engine.FAMILIES[spec["family"]]
        full_w = f(P, **spec["settings"])
        full = engine.run(full_w, P, engine.DAY, spec["target_vol"])
        for k in (150, 260, n - 7):
            Pk = cut(P, k)
            wk = f(Pk, **spec["settings"])
            rk = engine.run(wk, Pk, engine.DAY, spec["target_vol"])
            same_w = np.allclose(full_w.iloc[:k].values, wk.values, equal_nan=True)
            same_p = np.allclose(full["pnl"].iloc[:k].values, rk["pnl"].values)
            same_s = np.allclose(full["weights"].iloc[:k].values, rk["weights"].values)
            check(f"no lookahead: {spec['name']} cut at day {k}", same_w and same_p and same_s)
        # a wild change on the last day must not change any earlier decision
        Q = {key: v.copy() for key, v in P.items()}
        Q["close"].iloc[-1] *= 3.0
        Q["ret"] = Q["close"] / Q["close"].shift(1) - 1
        wq = f(Q, **spec["settings"])
        check(f"no lookahead: {spec['name']} ignores a shock on the newest day",
              np.allclose(wq.iloc[:-1].values, full_w.iloc[:-1].values))


def test_costs(P):
    for spec in SPECS.values():
        w = engine.FAMILIES[spec["family"]](P, **spec["settings"])
        a = engine.run(w, P, engine.DAY, spec["target_vol"], cost_mult=1.0)
        b = engine.run(w, P, engine.DAY, spec["target_vol"], cost_mult=0.0)
        W = a["weights"]
        c = engine.costs_for(W.columns)
        mine = ((W - W.shift(1)).abs().fillna(W.abs()) * c).sum(axis=1).shift(1).fillna(0.0)
        check(f"costs charged: {spec['name']} pays spread on every change",
              a["trade_cost"].sum() > 0 and np.allclose(b["pnl"] - a["pnl"], mine))
        # funding: a long pays it
        Pf = dict(P, funding=P["funding"] * 0 + 0.001)
        P0 = dict(P, funding=P["funding"] * 0)
        x = engine.run(w, Pf, engine.DAY, None)["pnl"]
        y = engine.run(w, P0, engine.DAY, None)["pnl"]
        held = w.reindex_like(P["ret"]).fillna(0).where(P["ret"].notna(), 0).shift(1).fillna(0)
        check(f"funding charged: {spec['name']} longs pay funding",
              np.allclose(y - x, held.sum(axis=1) * 0.001) and (y - x).sum() > 0)


def test_second_engine(P):
    for spec in SPECS.values():
        w = engine.FAMILIES[spec["family"]](P, **spec["settings"])
        res = engine.run(w, P, engine.DAY, spec["target_vol"])
        a, b = res["pnl"], engine.second_engine(res["weights"], P)
        check(f"second engine agrees: {spec['name']}", a.corr(b) > 0.999, f"corr {a.corr(b):.5f}")


def test_caps(P):
    w = engine.FAMILIES["max_breakout"](P, lookback=20, variant="max") * 1000   # absurd size
    res = engine.run(w, P, engine.DAY, None)
    W = res["weights"]
    lev = pd.Series({c: engine.max_lev(c) for c in W.columns})
    check("leverage cap: never above 30x in total", float(W.abs().sum(axis=1).max()) <= 30.0 + 1e-9)
    check("margin cap: never above 90 % of the account",
          float(W.abs().div(lev, axis=1).sum(axis=1).max()) <= 0.9 + 1e-9)


def test_catch_up(P):
    tmp = tempfile.mkdtemp()
    try:
        a, b, c = (os.path.join(tmp, x) for x in "abc")
        n = len(P["close"])
        quiet = lambda *_: None
        books.update(cut(P, n - 6), SPECS, a, quiet)        # ran, then missed 5 days
        books.update(P, SPECS, a, quiet)
        books.update(P, SPECS, b, quiet)                    # one fresh run
        start = P["close"].index.get_loc(pd.Timestamp("2026-10-01", tz="UTC"))
        for k in range(start - 3, n + 1):                   # every single day
            books.update(cut(P, k), SPECS, c, quiet)
        la, lb, lc = (open(os.path.join(x, "log.csv")).read() for x in (a, b, c))
        check("catch-up: missed days give the same log as running every day", la == lb == lc)
        log = books.read_log(os.path.join(a, "log.csv"))
        days = pd.to_datetime(log["date"]).dt.tz_localize("UTC")
        check("catch-up: every day from the start is in the log",
              all(log.groupby("book").size() == (P["close"].index[-1] - pd.Timestamp("2026-09-30", tz="UTC")).days + 1)
              and days.max() == P["close"].index[-1])
    finally:
        shutil.rmtree(tmp)


def test_whole_days():
    today = pd.Timestamp("2026-12-14", tz="UTC")
    day = 86_400_000
    t0 = int(pd.Timestamp("2026-12-12", tz="UTC").timestamp() * 1000)
    cand = [{"t": t0 + k * day, "open": 1, "high": 2, "low": 0.5, "close": 1.5, "volume": 1} for k in range(3)]
    fund = [(t0 + h * 3_600_000, 1e-5) for h in range(60)]
    d = prices._to_daily(cand, fund, today)
    check("whole days only: the day still running is dropped", list(d.index) == list(
        pd.date_range("2026-12-12", periods=2, freq="1D", tz="UTC")))
    check("funding: hourly rates add up per day", abs(d["funding"].iloc[0] - 24e-5) < 1e-12)
    check("funding unit: fraction vs percent detected",
          prices.funding_scale(1.25e-5)[1] == "fraction" and prices.funding_scale(1.25e-3)[1] == "percent")


def test_panel_from_cache(P):
    tmp = tempfile.mkdtemp()
    try:
        for c in P["close"].columns[:3]:
            cl = P["close"][c].dropna()
            df = pd.DataFrame({"open": cl.shift(1).fillna(cl), "high": cl * 1.01, "low": cl * 0.99,
                               "close": cl, "volume": 1.0, "funding": 0.0001, "source": "test"})
            prices.save_cache(tmp, c, df)
        Q = prices.panel(list(P["close"].columns[:3]), tmp)
        ok = np.allclose(Q["ret"].dropna().values, P["ret"][list(P["close"].columns[:3])].dropna().values)
        check("cache: prices read back give the same daily returns", ok)
    finally:
        shutil.rmtree(tmp)


def test_ideas(P):
    """Every research idea: no lookahead, and the weekend rule does what it says."""
    q = books.read_json(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                     "strategies", "research_queue.json"), {"ideas": []})["ideas"]
    check("research queue: idea names are unique", len({i["name"] for i in q}) == len(q))
    n = len(P["close"])
    for i in q:
        f = engine.FAMILIES.get(i["family"])
        if f is None:
            check(f"research idea {i['name']}: family exists", False)
            continue
        full = f(P, **i["settings"])
        ok = True
        for k in (260, n - 9):
            wk = f(cut(P, k), **i["settings"])
            ok &= np.allclose(full.iloc[:k].values, wk.values, equal_nan=True)
        Q = {key: v.copy() for key, v in P.items()}
        Q["close"].iloc[-1] *= 3.0
        Q["ret"] = Q["close"] / Q["close"].shift(1) - 1
        ok &= np.allclose(f(Q, **i["settings"]).iloc[:-1].values, full.iloc[:-1].values)
        check(f"no lookahead: research idea {i['name']}", ok)
    base = engine.max_breakout(P, 20, "max")
    hold = ideas.weekday_only(P, "max_breakout", {"lookback": 20, "variant": "max"}, "hold")
    flat = ideas.weekday_only(P, "max_breakout", {"lookback": 20, "variant": "max"}, "flat")
    d = base.index.dayofweek
    fri = base.index[d == 4][3]
    thu = fri - pd.Timedelta(days=1)
    sat = fri + pd.Timedelta(days=1)
    check("weekend rule hold: Friday and Saturday keep Thursday's positions",
          np.allclose(hold.loc[fri], base.loc[thu]) and np.allclose(hold.loc[sat], base.loc[thu]))
    check("weekend rule flat: nothing held on Saturday and Sunday",
          float(flat[(d == 4) | (d == 5)].abs().sum().sum()) == 0.0
          and np.allclose(flat[d < 4].values, base[d < 4].values))
    rs = ideas.regime_short(P, 20, "trend", 28, 100, 5)
    btc = P["close"]["BTC"]
    bull = btc >= btc.rolling(100, min_periods=100).mean()
    lw = engine.max_breakout(P, 20, "max")
    check("regime short: no shorts while BTC is above its average, longs unchanged",
          float(rs[bull].clip(upper=0).abs().sum().sum()) == 0.0
          and np.allclose(rs[bull].values, lw[bull].values))
    check("regime short: shorts appear while BTC is below its average",
          float(rs[~bull].clip(upper=0).abs().sum().sum()) > 0.0)
    Pf = dict(P, funding=P["funding"] * 0 + 0.002)          # 73 %/year: every coin skipped
    check("funding filter: skips coins with costly funding",
          float(ideas.funding_filter(Pf, "max_breakout", {"lookback": 20, "variant": "max"}, 0.30)
                .iloc[10:].abs().sum().sum()) == 0.0)


def main():
    P = synthetic()
    test_no_lookahead(P)
    test_costs(P)
    test_second_engine(P)
    test_caps(P)
    test_catch_up(P)
    test_whole_days()
    test_panel_from_cache(P)
    test_ideas(P)
    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED: ' + ', '.join(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
