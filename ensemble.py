"""
ensemble.py  -  "doom_mix": Doom Bot's own strategy, a weighted vote of many rules.

The idea (from the research, see README):
  * Slow trend following has the best evidence on BTC (hundreds of hours of
    lookback). Fast intraday rules mostly lose to costs.
  * Mean reversion only works in quiet markets.
  * Funding and news are weak on their own, so they are used as small votes
    or as a filter, never alone.

Each "component" votes +1 (long), 0 or -1 (short) on every candle:
  trend_30d      price higher than 30 days ago?
  breakout_14d   Donchian breakout of the 14-day high/low
  ema_100_400    EMA crossover
  sma200_daily   price above the 200-day SMA (your SMA 200)
  trendline_7d   slope of a straight line through the last 7 days, if clearly up/down
  swing_zones    break of the last swing high / swing low (a simple version of
                 supply and demand zones)
  rsi_dips       RSI(14) below 30 / above 70, only with the 200 EMA trend (your RSI)
  calm_bands     Bollinger reversion, only when volatility is low
  funding_fade   bet against extreme funding

How the weights are chosen (no peeking):
  For every walk-forward window, each component is backtested on the TRAINING
  period only. Components that made money there get a vote weight equal to
  their training Sharpe; the rest get 0. The combined score is the weighted
  average of the votes (-1 to +1). We trade when the score is above
  `threshold` (long) or below -threshold (short).
  Optional news filter: flat from 2 h before to 2 h after FOMC and jobs reports.

The report shows how often each component earned a vote, so you can see
which ideas helped and which got dropped.
"""
import numpy as np
import pandas as pd

import config
from backtester import backtest
from events import blackout_mask
from indicators import sma


def _s():
    """The basic rules live in strategies.py (imported here, late, to avoid a loop)."""
    import strategies
    return strategies


def sma200_daily(df, **_):
    line = sma(df["close"], 200 * 24)
    sig = pd.Series(np.where(df["close"] > line, 1, -1), index=df.index)
    sig[line.isna()] = 0
    return sig


def trendline(df, bars=168, t_needed=2.0, **_):
    """Sign of a least-squares line through the last `bars` log prices, if the slope is clear."""
    y = np.log(df["close"])
    x = pd.Series(np.arange(len(df)), index=df.index, dtype=float)
    cov = (x * y).rolling(bars).mean() - x.rolling(bars).mean() * y.rolling(bars).mean()
    var_x = (bars ** 2 - 1) / 12
    slope = cov / var_x
    resid_var = (y.rolling(bars).var(ddof=0) - slope ** 2 * var_x).clip(lower=1e-12)
    t = slope / np.sqrt(resid_var / (bars * var_x))
    sig = pd.Series(0, index=df.index)
    sig[t > t_needed] = 1
    sig[t < -t_needed] = -1
    return sig


def swing_zones(df, side_bars=24, **_):
    """
    A swing high is a candle whose high is the highest of `side_bars` candles on
    each side. We only know it is a swing high `side_bars` candles later, so the
    level is used only after that. Long above the last swing high, short below
    the last swing low, hold until the opposite level breaks.
    """
    w = 2 * side_bars + 1
    high, low, close = df["high"], df["low"], df["close"].values
    is_hi = high == high.rolling(w, center=True).max()
    is_lo = low == low.rolling(w, center=True).min()
    last_hi = high.where(is_hi).ffill().shift(side_bars).values    # known side_bars later
    last_lo = low.where(is_lo).ffill().shift(side_bars).values
    sig = np.zeros(len(df), dtype=int)
    pos = 0
    for i in range(len(df)):
        if pos <= 0 and close[i] > last_hi[i]:
            pos = 1
        elif pos >= 0 and close[i] < last_lo[i]:
            pos = -1
        sig[i] = pos
    return pd.Series(sig, index=df.index)


COMPONENTS = {
    "trend_30d": lambda df: _s().momentum(df, lookback=720),
    "breakout_14d": lambda df: _s().donchian_breakout(df, n=336),
    "ema_100_400": lambda df: _s().ema_trend(df, fast=100, slow=400),
    "sma200_daily": sma200_daily,
    "trendline_7d": trendline,
    "swing_zones": swing_zones,
    "rsi_dips": lambda df: _s().rsi_reversion(df, period=14, low=30, trend_filter=True),
    "calm_bands": lambda df: _s().bollinger_calm(df, period=20, k=2.0),
    "funding_fade": lambda df: _s().funding_fade(df, quantile=0.95, hold=72),
}

_votes_cache = {}
_weights_cache = {}
WEIGHT_LOG = []          # (fit_from, fit_to, weights) for the report


def votes(df):
    key = (id(df), len(df))
    if key not in _votes_cache:
        _votes_cache.clear()
        _votes_cache[key] = pd.DataFrame({name: f(df).values for name, f in COMPONENTS.items()},
                                         index=df.index)
        _votes_cache[key]["_news"] = blackout_mask(df).values
    return _votes_cache[key]


def weights(df, fit_from, fit_to):
    """Training Sharpe of each component on [fit_from, fit_to); losers get 0."""
    key = (id(df), len(df), fit_from, fit_to)
    if key in _weights_cache:
        return _weights_cache[key]
    v = votes(df)
    part = df.iloc[fit_from:fit_to].reset_index(drop=True)
    w = {}
    for name in COMPONENTS:
        sig = v[name].iloc[fit_from:fit_to].reset_index(drop=True)
        if (sig != 0).sum() < 24 or len(part) < 500:
            w[name] = 0.0
            continue
        s = backtest(part, sig)["stats"]["sharpe"]
        w[name] = max(float(s), 0.0)
    if len(_weights_cache) > 500:
        _weights_cache.clear()
    _weights_cache[key] = w
    WEIGHT_LOG.append((fit_from, fit_to, w))
    return w


def doom_mix(df, fit_from, fit_to, pred_from, pred_to,
             threshold=0.3, long_only=False, news_filter=False, **_):
    """Signal for rows [pred_from, pred_to), with weights learned on [fit_from, fit_to)."""
    w = weights(df, fit_from, fit_to)
    total = sum(w.values())
    v = votes(df).iloc[pred_from:pred_to]
    if total == 0:
        return pd.Series(np.zeros(len(v), dtype=int))
    score = sum(v[name] * wt for name, wt in w.items()) / total
    sig = np.where(score > threshold, 1, np.where(score < -threshold, -1, 0))
    if long_only:
        sig = np.maximum(sig, 0)
    if news_filter:
        sig = np.where(v["_news"].values, 0, sig)
    return pd.Series(sig.astype(int))


doom_mix.trained = True
doom_mix.horizon = 0

MIX_GRID = [
    {"threshold": t, "long_only": lo, "news_filter": nf,
     "stop_atr": stop, "trail": stop > 0, "tp_atr": 0}
    for t in (0.2, 0.5) for lo in (False, True) for nf in (False, True) for stop in (0, 3)
]


# ---------------------------------------------------------------
# doom_regime (Doom Bot 1.0.1): the same mix, but only when the market is trending.
# ---------------------------------------------------------------
# Trend rules lose money in choppy, sideways markets. The "efficiency ratio" says
# how straight the last 30 days were: |price change| / (sum of every hourly move).
# 1.0 = a straight line, near 0 = lots of back and forth for nothing.
# We call it a TREND when today's ratio is above its own level over the past year
# (regime_q = 0.5 means "above the past year's median"). Otherwise we stay flat.
# Both numbers only look backwards, so there is no peeking.
_regime_cache = {}


def trend_regime(df, days=30, q=0.5):
    key = (id(df), len(df), days, q)
    if key not in _regime_cache:
        _regime_cache.clear()
        n = days * 24
        close = df["close"]
        er = (close - close.shift(n)).abs() / close.diff().abs().rolling(n).sum()
        level = er.rolling(365 * 24, min_periods=90 * 24).quantile(q)
        _regime_cache[key] = (er > level).fillna(False)
    return _regime_cache[key]


def doom_regime(df, fit_from, fit_to, pred_from, pred_to, regime_q=0.5, **p):
    """doom_mix signal, set to flat whenever the market is not trending."""
    sig = doom_mix(df, fit_from, fit_to, pred_from, pred_to, **p)
    trending = trend_regime(df, q=regime_q).iloc[pred_from:pred_to].values
    return pd.Series(np.where(trending, sig.values, 0).astype(int))


doom_regime.trained = True
doom_regime.horizon = 0

REGIME_GRID = [{**p, "regime_q": q} for p in MIX_GRID for q in (0.33, 0.5)]


def component_report(window_fits):
    """How often each component earned a vote in the walk-forward windows."""
    used = {name: [] for name in COMPONENTS}
    for fit in window_fits:
        for name, wt in fit.items():
            used[name].append(wt)
    return {name: {"windows_with_vote_pct": float(round(100 * np.mean([x > 0 for x in ws]))) if ws else 0,
                   "avg_weight": round(float(np.mean(ws)), 2) if ws else 0}
            for name, ws in used.items()}
