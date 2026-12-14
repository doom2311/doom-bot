"""
strategies.py  -  the trading rules the bot can choose from.

Each strategy reads candles and answers ONE question for every candle:
    "After this candle closes, do I want to be long (+1), short (-1) or flat (0)?"

The backtester acts on that answer at the NEXT candle's open,
so a rule can never use a price it could not have known.

Each strategy has a small grid of settings to try. Grids are kept small
on purpose: the more settings you try, the more likely you find one that
only looked good by luck (overfitting).

Families:
  Doom Bot's own mix : doom_mix (see ensemble.py), a weighted vote of the rules below
  trend      : ema_trend, donchian_breakout, momentum, mtf_trend
  reversion  : rsi_reversion, bollinger_reversion, bollinger_calm (only in calm markets)
  funding    : funding_fade (bet against the crowd when funding is extreme)
  machine learning : ml_boosting (see ml_model.py; trained only on past data)

Common settings handled by the backtester (not by the rule itself):
  stop_atr : stop-loss distance in ATRs (0 = no stop)
  trail    : True = the stop follows the price (trailing stop)
  tp_atr   : take-profit distance in ATRs (0 = none)
"""
import itertools
import numpy as np
import pandas as pd

from indicators import ema, rsi, bollinger, atr


def _hold_state(enter_long, enter_short, exit_long, exit_short, warmup):
    """Small helper: turn entry/exit conditions into a +1/0/-1 position, candle by candle."""
    signal = np.zeros(len(enter_long), dtype=int)
    position = 0
    for i in range(warmup, len(signal)):
        if position == 1 and exit_long[i]:
            position = 0
        elif position == -1 and exit_short[i]:
            position = 0
        if position == 0:
            if enter_long[i]:
                position = 1
            elif enter_short[i]:
                position = -1
        signal[i] = position
    return signal


# ---------------------------------------------------------------
# TREND 1. EMA crossover
#    Long when the fast EMA is above the slow EMA, short when below.
# ---------------------------------------------------------------
def ema_trend(df, fast, slow, allow_short=True, **_):
    fast_line = ema(df["close"], fast)
    slow_line = ema(df["close"], slow)
    signal = pd.Series(0, index=df.index)
    signal[fast_line > slow_line] = 1
    if allow_short:
        signal[fast_line < slow_line] = -1
    signal.iloc[:slow] = 0          # wait until the slow EMA has enough data
    return signal


# ---------------------------------------------------------------
# TREND 2. Donchian channel breakout (the classic "turtle" rule)
#    Buy when price closes above the highest high of the last n candles.
#    Sell when it closes below the lowest low of the last n/2 candles.
#    Shorts are the mirror image.
# ---------------------------------------------------------------
def donchian_breakout(df, n, allow_short=True, **_):
    close = df["close"].values
    hi_n = df["high"].rolling(n).max().shift(1).values        # shift: only past candles
    lo_n = df["low"].rolling(n).min().shift(1).values
    hi_x = df["high"].rolling(n // 2).max().shift(1).values
    lo_x = df["low"].rolling(n // 2).min().shift(1).values
    enter_long = close > hi_n
    enter_short = (close < lo_n) & allow_short
    signal = _hold_state(enter_long, enter_short,
                         exit_long=close < lo_x, exit_short=close > hi_x, warmup=n + 1)
    return pd.Series(signal, index=df.index)


# ---------------------------------------------------------------
# TREND 3. Time-series momentum
#    Long if price is higher than `lookback` candles ago, short (or flat) if lower.
# ---------------------------------------------------------------
def momentum(df, lookback, allow_short=True, **_):
    change = df["close"] / df["close"].shift(lookback) - 1
    signal = pd.Series(0, index=df.index)
    signal[change > 0] = 1
    if allow_short:
        signal[change < 0] = -1
    signal.iloc[:lookback] = 0
    return signal


# ---------------------------------------------------------------
# TREND 4. Multi-timeframe trend
#    Same EMA crossover, but only trade in the direction of the big trend
#    (price vs a very slow EMA, e.g. 1200 hours = 50 days).
# ---------------------------------------------------------------
def mtf_trend(df, fast, slow, big, **_):
    close = df["close"]
    up_small = ema(close, fast) > ema(close, slow)
    up_big = close > ema(close, big)
    signal = pd.Series(0, index=df.index)
    signal[up_small & up_big] = 1
    signal[~up_small & ~up_big] = -1
    signal.iloc[:big] = 0
    return signal


# ---------------------------------------------------------------
# REVERSION 1. RSI
#    Buy when RSI is very low, sell back when it returns to 50.
#    Short when RSI is very high, cover when it returns to 50.
#    Optional trend filter: only buy dips above the 200 EMA, short rallies below it.
# ---------------------------------------------------------------
def rsi_reversion(df, period, low, trend_filter, **_):
    high = 100 - low
    r = rsi(df["close"], period).values
    up = (df["close"] > ema(df["close"], 200)).values
    ok_long = up if trend_filter else np.ones(len(df), bool)
    ok_short = ~up if trend_filter else np.ones(len(df), bool)
    signal = _hold_state(enter_long=(r < low) & ok_long, enter_short=(r > high) & ok_short,
                         exit_long=r >= 50, exit_short=r <= 50, warmup=200)
    return pd.Series(signal, index=df.index)


# ---------------------------------------------------------------
# REVERSION 2. Bollinger bands
#    Buy below the lower band, short above the upper band, exit at the middle.
#    calm_only=True: only open trades when volatility is below its usual level
#    (mean reversion tends to fail in strong, fast trends).
# ---------------------------------------------------------------
def bollinger_reversion(df, period, k, calm_only=False, **_):
    lower, middle, upper = bollinger(df["close"], period, k)
    close = df["close"].values
    calm = np.ones(len(df), bool)
    if calm_only:
        atr_pct = atr(df) / df["close"]
        calm = (atr_pct < atr_pct.rolling(24 * 30).median()).values
    signal = _hold_state(enter_long=(close < lower.values) & calm,
                         enter_short=(close > upper.values) & calm,
                         exit_long=close >= middle.values, exit_short=close <= middle.values,
                         warmup=period)
    return pd.Series(signal, index=df.index)


def bollinger_calm(df, period, k, **_):
    return bollinger_reversion(df, period, k, calm_only=True)


# ---------------------------------------------------------------
# FUNDING. Fade extreme funding
#    When longs have been paying unusually high funding for 3 days, the crowd
#    is very long: go short (and get paid funding). Mirror for very negative funding.
#    "Unusual" = above the 90th (or 95th) percentile of the past 180 days.
#    Hold for `hold` candles, then go flat.
# ---------------------------------------------------------------
def funding_fade(df, quantile, hold, **_):
    if "funding_rate" not in df or df["funding_rate"].abs().sum() == 0:
        return pd.Series(0, index=df.index)
    f3d = df["funding_rate"].rolling(72).sum()
    history = f3d.shift(1).rolling(24 * 180, min_periods=24 * 60)
    too_high = (f3d > history.quantile(quantile)) & (f3d > 0)
    too_low = (f3d < history.quantile(1 - quantile)) & (f3d < 0)
    signal = np.zeros(len(df), dtype=int)
    left, side = 0, 0
    th, tl = too_high.values, too_low.values
    for i in range(len(df)):
        if th[i]:
            side, left = -1, hold
        elif tl[i]:
            side, left = 1, hold
        if left > 0:
            signal[i] = side
            left -= 1
    return pd.Series(signal, index=df.index)


# ---------------------------------------------------------------
# Buy and hold: the benchmark every strategy has to beat.
# ---------------------------------------------------------------
def buy_and_hold(df, **_):
    return pd.Series(1, index=df.index)


def _grid(**options):
    """Turn {'a': [1,2], 'b': [3]} into [{'a':1,'b':3}, {'a':2,'b':3}]."""
    keys = list(options)
    return [dict(zip(keys, values)) for values in itertools.product(*options.values())]


# stop choices every strategy is tested with: none, fixed 3-ATR stop, trailing 3-ATR stop
STOPS = [{"stop_atr": 0, "trail": False}, {"stop_atr": 3, "trail": False},
         {"stop_atr": 3, "trail": True}]


def _with_stops(grid, stops=STOPS):
    return [{**p, **s, "tp_atr": 0} for p in grid for s in stops]


# name -> (function, list of settings to try)
STRATEGIES = {
    "ema_trend": (ema_trend, _with_stops(_grid(
        fast=[20, 50], slow=[100, 200], allow_short=[True, False]))),
    "donchian_breakout": (donchian_breakout, _with_stops(_grid(
        n=[48, 168, 336], allow_short=[True, False]))),
    "momentum": (momentum, _with_stops(_grid(
        lookback=[168, 720, 2160], allow_short=[True, False]))),
    "mtf_trend": (mtf_trend, _with_stops(_grid(
        fast=[20, 50], slow=[100, 200], big=[1200]))),
    "rsi_reversion": (rsi_reversion, _with_stops(_grid(
        period=[14], low=[20, 30], trend_filter=[True, False]), STOPS[:2])),
    "bollinger_reversion": (bollinger_reversion, _with_stops(_grid(
        period=[20, 50], k=[2.0, 2.5]), STOPS[:2])),
    "bollinger_calm": (bollinger_calm, _with_stops(_grid(
        period=[20, 50], k=[2.0, 2.5]), STOPS[:2])),
    "funding_fade": (funding_fade, _with_stops(_grid(
        quantile=[0.9, 0.95], hold=[24, 72]), STOPS[:2])),
}

# Doom Bot's own mix of all the ideas above (see ensemble.py). Listed first in reports.
# doom_mix_news (1.1): the same mix with the news filter always on, used by the portfolio.
# doom_regime (1.0.1) is kept in ensemble.py but no longer tested: on real BTC it made
# every result worse (Sharpe about 0.1).
from ensemble import doom_mix, MIX_GRID
MIX_NEWS_GRID = [p for p in MIX_GRID if p["news_filter"]]
STRATEGIES = {"doom_mix": (doom_mix, MIX_GRID), "doom_mix_news": (doom_mix, MIX_NEWS_GRID), **STRATEGIES}

# Machine-learning strategy: only added if scikit-learn is installed.
try:
    from ml_model import ml_boosting, ML_GRID
    STRATEGIES["ml_boosting"] = (ml_boosting, ML_GRID)
except ImportError:
    pass


def settings_tried():
    """How many different rule settings the report tested (for the luck warning)."""
    return sum(len(grid) for _, grid in STRATEGIES.values())
