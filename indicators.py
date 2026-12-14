"""
indicators.py  -  the usual chart indicators, written plainly.

Every function only looks at the past (no peeking at future candles).
Input: a pandas Series of prices.  Output: a pandas Series.
"""
import pandas as pd


def ema(close, period):
    """Exponential moving average: an average that cares more about recent prices."""
    return close.ewm(span=period, adjust=False).mean()


def sma(close, period):
    """Simple moving average: plain average of the last `period` prices."""
    return close.rolling(period).mean()


def rsi(close, period=14):
    """Relative Strength Index, 0-100. Below 30 = 'oversold', above 70 = 'overbought'."""
    change = close.diff()
    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)
    # Wilder's smoothing (same as most charting sites)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def bollinger(close, period=20, k=2.0):
    """Bollinger bands: middle = SMA, upper/lower = middle +- k standard deviations."""
    middle = sma(close, period)
    std = close.rolling(period).std()
    return middle - k * std, middle, middle + k * std


def atr(df, period=14):
    """Average True Range: how much price usually moves in one candle. Used for stop-loss distance."""
    prev_close = df["close"].shift(1)
    true_range = pd.concat([
        df["high"] - df["low"],
        (df["high"] - prev_close).abs(),
        (df["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / period, adjust=False).mean()
