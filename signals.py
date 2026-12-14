"""
signals.py  -  Doom Bot 2.0: the signal-strength bar and the "1000 similar days" forecast.

Two honest numbers per coin, both from daily candles (they change once a day, after
00:00 UTC). Neither one is a promise; the dashboard says how well each did in the past.

1. TREND AGREEMENT (0 to 100 %)
   Six simple checks, each "up" or "not up":
       price above its level 7, 14, 28, 56 and 112 days ago   (5 checks)
       price at its highest close of the last 20 days          (1 check, max_breakout's idea)
   Strength = checks that say up / 6. 100 % = every time frame points up.
   Our two paper strategies (max_breakout, 28-day trend) only buy coins in an
   up-trend, so a low number means "the bot stays out of this coin".
   These six checks were fixed on Dec 13 2026 BEFORE looking at any result.

2. SIMILAR-DAYS FORECAST (your "1000 possibilities" idea, made testable)
   Find the 1000 past coin-days that looked most like today and see what happened
   over the next 3 days. Out of those 1000: how many went up (P(up)), the middle
   move, and the range that held 80 % of them (10th to 90th percentile).
   "Looked like today" = six numbers, fixed Dec 13 2026 before any test:
       7-day move and 28-day move (each divided by the coin's own volatility),
       short vs long volatility (10-day / 90-day),
       distance below the 50-day high (in volatility units),
       7 days of funding (are longs paying a lot?),
       BTC's own 28-day move (the whole market's mood).
   Only past days whose 3-day outcome was already known are used, so the
   forecast never peeks at the future.

   Random price paths alone can't tell direction: they only replay the spread of
   past moves. Matching on "days like today" is the version that can be tested.

   THE TEST (calibration): on every 3rd day since 2022, make the forecast using
   only earlier days, then check it. Brier score = average of (P(up) - what
   happened)^2; lower is better. It must beat "always say the long-run share of up
   days" both before AND inside the last 12 months. Only then does the dashboard
   show P(up) as a confidence number. Otherwise it shows the range only (that is
   still useful for stops and sizing) and says "no forecasting skill found".
   "Beat" means a Brier score at least 0.5 % better in both periods (fixed Dec 13,
   because nearby days and coins move together, so tiny gains are often noise).

Nothing here trades. Used by nightly.py (once a day) and shown by the dashboard.
"""
import math

import numpy as np
import pandas as pd

TREND_LAGS = [7, 14, 28, 56, 112]
HIGH_DAYS = 20
K = 1000                 # how many similar past days ("1000 possibilities")
HORIZON = 3              # days ahead
TEST_FROM = "2022-01-01"
TEST_EVERY = 3           # test on every 3rd day (saves time; still thousands of checks)
MIN_SKILL = 0.5         # % better than the no-skill answer, needed in BOTH periods (fixed Dec 13)
FEATURES = ["r7", "r28", "vol_ratio", "from_high", "funding7", "btc_r28"]


# ---------------------------------------------------------------
# 1. Trend agreement
# ---------------------------------------------------------------
def trend_checks(close):
    """close: daily closes (rows = days, columns = coins).
    Returns {check name: True/False table}. Only uses prices up to each day."""
    out = {}
    for lag in TREND_LAGS:
        out[f"above {lag}d ago"] = close > close.shift(lag)
    out[f"{HIGH_DAYS}d high"] = close >= close.rolling(HIGH_DAYS, min_periods=HIGH_DAYS).max()
    return out


def trend_score(close):
    """Share of the six checks that say up, 0..1, per day and coin (NaN until a coin has 112 days)."""
    checks = trend_checks(close)
    n = sum(c.astype(float) for c in checks.values())
    enough = close.shift(max(TREND_LAGS)).notna()
    return (n / len(checks)).where(enough)


# ---------------------------------------------------------------
# 2. Similar-days forecast
# ---------------------------------------------------------------
def features(D):
    """One row per (day, coin) with the six numbers, plus the 3-day outcome.
    Everything in a row is known at that day's close, except the outcome."""
    close, ret = D["close"], D["ret"]
    vol = ret.rolling(30, min_periods=20).std()
    f = {
        "r7": (close / close.shift(7) - 1) / (vol * math.sqrt(7)),
        "r28": (close / close.shift(28) - 1) / (vol * math.sqrt(28)),
        "vol_ratio": np.log(ret.rolling(10, min_periods=8).std() / ret.rolling(90, min_periods=60).std()),
        "from_high": (close / close.rolling(50, min_periods=50).max() - 1) / vol,
        "funding7": D["funding"].rolling(7, min_periods=5).sum() * 365 / 7,   # yearly rate
    }
    btc = "BTCUSDT" if "BTCUSDT" in close else close.columns[0]
    b28 = f["r28"][btc]
    f["btc_r28"] = pd.DataFrame({c: b28 for c in close.columns})
    fwd = close.shift(-HORIZON) / close - 1                  # the outcome (future)
    rows = []
    for c in close.columns:
        t = pd.DataFrame({k: v[c] for k, v in f.items()})
        t["coin"], t["fwd"] = c, fwd[c]
        t["vol"] = vol[c]
        rows.append(t)
    X = pd.concat(rows).replace([np.inf, -np.inf], np.nan)
    X.index.name = "day"
    X = X.dropna(subset=FEATURES).reset_index()
    for k in FEATURES:                                        # tame extreme values (a 10x pump is one row)
        X[k] = X[k].clip(-6, 6) if k != "funding7" else X[k].clip(-3, 3)
    return X


def _scaled(X, ref):
    """Put each feature on the same scale, using only the reference (past) rows."""
    mu, sd = ref[FEATURES].mean(), ref[FEATURES].std().replace(0, 1)
    return ((X[FEATURES] - mu) / sd).to_numpy()


def forecast_rows(past, now, k=K):
    """past: rows with a known outcome; now: rows to forecast. Returns a table per row of now."""
    if len(past) < k:
        return None
    P = _scaled(past, past)
    Q = _scaled(now, past)
    out = []
    y = past["fwd"].to_numpy()
    for i in range(0, len(Q), 256):                           # in chunks, to keep memory small
        q = Q[i:i + 256]
        d = ((q[:, None, :] - P[None, :, :]) ** 2).sum(axis=2)
        idx = np.argpartition(d, k - 1, axis=1)[:, :k]
        moves = y[idx]
        for m in moves:
            out.append({"p_up": float((m > 0).mean()), "median": float(np.median(m)),
                        "low": float(np.quantile(m, 0.10)), "high": float(np.quantile(m, 0.90))})
    return pd.DataFrame(out, index=now.index)


def calibration(D, holdout_start, say=print, k=K, every=TEST_EVERY, test_from=TEST_FROM):
    """Walk forward: every `every`-th day from test_from, forecast all coins using only
    days whose outcome was known by then. Returns a summary dict (see the top)."""
    X = features(D)
    days = sorted(X["day"].unique())
    test_days = [d for d in days if d >= pd.Timestamp(test_from, tz=days[0].tz)][::every]
    rows = []
    for j, day in enumerate(test_days):
        past = X[(X["day"] <= day - pd.Timedelta(days=HORIZON)) & X["fwd"].notna()]
        now = X[(X["day"] == day) & X["fwd"].notna()]
        if len(now) == 0:
            continue
        fc = forecast_rows(past, now, k)
        if fc is None:
            continue
        base = float((past["fwd"] > 0).mean())                # the "no skill" answer
        t = now[["day", "coin", "fwd"]].join(fc)
        t["base"] = base
        rows.append(t)
        if j and j % 100 == 0:
            say(f"  similar-days check: {j} of {len(test_days)} test days done")
    if not rows:
        return {"status": "not enough data"}
    R = pd.concat(rows)
    R["up"] = (R["fwd"] > 0).astype(float)

    def part(t):
        if len(t) < 50:
            return None
        brier = float(((t["p_up"] - t["up"]) ** 2).mean())
        brier_base = float(((t["base"] - t["up"]) ** 2).mean())
        inside = float(((t["fwd"] >= t["low"]) & (t["fwd"] <= t["high"])).mean())
        buckets = []
        for lo, hi in ((0, .45), (.45, .5), (.5, .55), (.55, .6), (.6, 1.01)):
            b = t[(t["p_up"] >= lo) & (t["p_up"] < hi)]
            if len(b) >= 20:
                buckets.append({"said": f"{int(lo * 100)}-{min(int(hi * 100), 100)} %",
                                "n": int(len(b)), "came_true_pct": round(float(b["up"].mean()) * 100, 1),
                                "avg_move_pct": round(float(b["fwd"].mean()) * 100, 2)})
        return {"n": int(len(t)), "brier": round(brier, 4), "brier_base": round(brier_base, 4),
                "skill_pct": round((1 - brier / brier_base) * 100, 2) if brier_base else None,
                "range_held_pct": round(inside * 100, 1), "buckets": buckets}

    before = part(R[R["day"] < holdout_start])
    last12 = part(R[R["day"] >= holdout_start])
    skill = bool(before and last12 and before["skill_pct"] >= MIN_SKILL and last12["skill_pct"] >= MIN_SKILL)
    return {"status": "tested", "k": k, "horizon_days": HORIZON, "before": before, "last_12_months": last12,
            "has_skill": skill,
            "plain": ("The similar-days forecast beat the no-skill answer both before and inside the "
                      "last 12 months, so the dashboard shows its P(up)." if skill else
                      "No forecasting skill found: on past days its P(up) was no better than always "
                      "saying the usual share of up days. The dashboard shows only the range of moves.")}


def today(D, k=K):
    """Forecast for the newest day, every coin (uses every past day with a known outcome)."""
    X = features(D)
    if X.empty:
        return {}
    last = X["day"].max()
    past = X[(X["day"] <= last - pd.Timedelta(days=HORIZON)) & X["fwd"].notna()]
    now = X[X["day"] == last]
    fc = forecast_rows(past, now, k)
    if fc is None:
        return {}
    t = now[["coin"]].join(fc)
    return {r["coin"].replace("USDT", ""): {"p_up": round(r["p_up"] * 100, 1),
                                            "median_pct": round(r["median"] * 100, 2),
                                            "low_pct": round(r["low"] * 100, 2),
                                            "high_pct": round(r["high"] * 100, 2)}
            for _, r in t.iterrows()}


# ---------------------------------------------------------------
# Did stronger trend readings do better? (checked once a day by nightly.py)
# ---------------------------------------------------------------
def strength_check(D, holdout_start):
    """Average next-3-day move for each trend reading (0 to 6 checks up),
    before and inside the last 12 months. Pooled over coins."""
    close = D["close"]
    score = trend_score(close)
    fwd = close.shift(-HORIZON) / close - 1
    t = pd.DataFrame({"score": score.stack(), "fwd": fwd.stack()}).dropna()
    t["n_up"] = (t["score"] * 6).round().astype(int)
    day = t.index.get_level_values(0)
    out = {}
    for name, part in (("before", t[day < holdout_start]), ("last_12_months", t[day >= holdout_start])):
        rows = []
        for n, g in part.groupby("n_up"):
            rows.append({"checks_up": int(n), "days": int(len(g)),
                         "avg_move_pct": round(float(g["fwd"].mean()) * 100, 2),
                         "up_share_pct": round(float((g["fwd"] > 0).mean()) * 100, 1)})
        out[name] = rows

    def gap(rows):
        hi = [r for r in rows if r["checks_up"] >= 5]
        lo = [r for r in rows if r["checks_up"] <= 1]
        if not hi or not lo:
            return None
        w = lambda rs: sum(r["avg_move_pct"] * r["days"] for r in rs) / sum(r["days"] for r in rs)
        return round(w(hi) - w(lo), 2)
    g1, g2 = gap(out["before"]), gap(out["last_12_months"])
    out["gap_before"], out["gap_last_12"] = g1, g2
    if g1 is None or g2 is None:
        out["plain"] = "Not enough days to judge yet."
    elif g1 > 0 and g2 > 0:
        out["plain"] = (f"Strong readings (5-6 of 6 up) were followed by better 3-day moves than weak ones (0-1): "
                        f"{g1:+.2f} points before, {g2:+.2f} in the last 12 months.")
    else:
        out["plain"] = (f"Strong readings did NOT reliably do better: {g1:+.2f} points before, "
                        f"{g2:+.2f} in the last 12 months. Treat the bar as a description, not a prediction.")
    return out


def snapshot(D):
    """Today's trend checks per coin, for the dashboard."""
    close = D["close"]
    checks = trend_checks(close)
    score = trend_score(close)
    day = close.index[-1]
    out = {}
    for c in close.columns:
        s = score[c].iloc[-1]
        if pd.isna(s):
            continue
        out[c.replace("USDT", "")] = {"strength_pct": round(float(s) * 100),
                                      "checks": {k: bool(v[c].iloc[-1]) for k, v in checks.items()},
                                      "close": round(float(close[c].iloc[-1]), 6)}
    return {"day": f"{day:%Y-%m-%d}", "coins": out}
