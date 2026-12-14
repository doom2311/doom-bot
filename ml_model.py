"""
ml_model.py  -  a machine-learning strategy, tested the honest way.

What it does:
  1. Describes every candle with a few numbers ("features"): recent returns,
     RSI, distance from the 50 and 200 EMA, volatility and recent funding.
  2. Learns from PAST candles only whether price was higher 24 hours later.
     The model is gradient boosting (many small decision trees), from scikit-learn.
  3. Goes long when it is fairly sure price will be higher (probability above
     `threshold`), short when fairly sure it will be lower, and exits when its
     confidence drops back to 50/50.

Why it can't cheat:
  The model for each test window is trained only on candles that ended at
  least 24 hours BEFORE the window starts, so the answers it learned from
  were already known at that time. walkforward.py calls fit_predict() once
  per window.

ML on price data overfits easily. Treat it like any other strategy:
it only counts if it passes the same out-of-sample checks.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from indicators import ema, rsi, atr

HORIZON = 24            # predict the next 24 candles (24 hours on 1h data)
_feature_cache = {}
_prob_cache = {}


def features(df):
    """One row of numbers per candle, using only the past."""
    key = (id(df), len(df))
    if key in _feature_cache:
        return _feature_cache[key]
    close = df["close"]
    logp = np.log(close)
    f = pd.DataFrame(index=df.index)
    for n in (1, 4, 24, 72, 168):
        f[f"ret_{n}"] = logp.diff(n)
    f["rsi"] = rsi(close, 14)
    f["dist_ema50"] = close / ema(close, 50) - 1
    f["dist_ema200"] = close / ema(close, 200) - 1
    f["atr_pct"] = atr(df) / close
    f["vol_24"] = logp.diff().rolling(24).std()
    f["vol_ratio"] = f["vol_24"] / logp.diff().rolling(24 * 30).std()
    if "funding_rate" in df:
        f["funding_3d"] = df["funding_rate"].rolling(72).sum()
    _feature_cache.clear()
    _feature_cache[key] = f
    return f


def predict_proba(df, fit_from, fit_to, pred_from, pred_to):
    """Train on rows [fit_from, fit_to), return P(up) for rows [pred_from, pred_to)."""
    key = (id(df), len(df), fit_from, fit_to, pred_from, pred_to)
    if len(_prob_cache) > 1000:
        _prob_cache.clear()
    if key in _prob_cache:
        return _prob_cache[key]
    f = features(df)
    future = np.log(df["close"]).shift(-HORIZON) - np.log(df["close"])
    train_x = f.iloc[fit_from:fit_to]
    train_y = future.iloc[fit_from:fit_to]
    ok = train_x.notna().all(axis=1) & train_y.notna()
    probs = np.full(pred_to - pred_from, 0.5)
    if ok.sum() > 500:
        model = HistGradientBoostingClassifier(
            max_iter=150, learning_rate=0.05, max_leaf_nodes=15,
            min_samples_leaf=200, l2_regularization=1.0, random_state=0)
        model.fit(train_x[ok], (train_y[ok] > 0).astype(int))
        x = f.iloc[pred_from:pred_to]
        good = x.notna().all(axis=1).values
        if good.any():
            probs[good] = model.predict_proba(x[good])[:, 1]
    _prob_cache[key] = probs
    return probs


def ml_boosting(df, fit_from, fit_to, pred_from, pred_to, threshold, allow_short=True, **_):
    """Signal (+1/0/-1) for rows [pred_from, pred_to), trained on [fit_from, fit_to)."""
    p = predict_proba(df, fit_from, fit_to, pred_from, pred_to)
    signal = np.zeros(len(p), dtype=int)
    position = 0
    for i, prob in enumerate(p):
        if position == 1 and prob < 0.5:
            position = 0
        elif position == -1 and prob > 0.5:
            position = 0
        if position == 0:
            if prob > threshold:
                position = 1
            elif allow_short and prob < 1 - threshold:
                position = -1
        signal[i] = position
    return pd.Series(signal)


ml_boosting.trained = True            # tells walkforward.py to train it per window
ml_boosting.horizon = HORIZON

ML_GRID = [
    {"threshold": t, "allow_short": s, "stop_atr": stop, "trail": stop > 0, "tp_atr": 0}
    for t in (0.55, 0.60) for s in (True, False) for stop in (0, 3)
]
