"""
synthetic.py  -  fake price data for checking the backtester itself.

random_walk(): prices that move completely at random (like a coin flip).
    No rule can have a real edge here. If a strategy shows big profits
    on this data after costs, the backtester has a bug (for example it
    peeks at future prices).

trending(): prices with long, smooth up and down trends added.
    A trend-following rule SHOULD make money here. If it doesn't, the
    backtester has a bug the other way.
"""
import numpy as np
import pandas as pd


def _to_candles(close_path, seed, start="2021-01-01"):
    rng = np.random.default_rng(seed + 1)
    n = len(close_path) - 1
    close = close_path[1:]
    open_ = close_path[:-1]
    wiggle = np.abs(rng.normal(0, 0.003, n))            # intra-candle range
    high = np.maximum(open_, close) * (1 + wiggle)
    low = np.minimum(open_, close) * (1 - wiggle)
    times = pd.date_range(start, periods=n, freq="1h", tz="UTC")
    # small funding every 8 hours, around 0.01 % (typical for BTC)
    funding = np.where(times.hour % 8 == 0, rng.normal(0.0001, 0.0001, n), 0.0)
    return pd.DataFrame({"time": times, "open": open_, "high": high, "low": low,
                         "close": close, "volume": 1.0, "funding_rate": funding})


def random_walk(years=5, yearly_vol=0.6, seed=0, start_price=30_000):
    rng = np.random.default_rng(seed)
    n = int(years * 365 * 24)
    hourly_vol = yearly_vol / np.sqrt(365 * 24)
    steps = rng.normal(-0.5 * hourly_vol ** 2, hourly_vol, n + 1)
    return _to_candles(start_price * np.exp(np.cumsum(steps)), seed)


def trending(years=5, yearly_vol=0.6, seed=0, start_price=30_000):
    rng = np.random.default_rng(seed)
    n = int(years * 365 * 24)
    hourly_vol = yearly_vol / np.sqrt(365 * 24)
    t = np.arange(n + 1)
    drift = 0.0006 * np.sign(np.sin(2 * np.pi * t / (24 * 60)))   # 60-day up/down legs
    steps = rng.normal(0, hourly_vol, n + 1) + drift
    return _to_candles(start_price * np.exp(np.cumsum(steps)), seed)


def random_walk_1m(days=500, yearly_vol=0.5, seed=0, start_price=60_000, start="2023-01-01",
                   trend_strength=0.0, revert_strength=0.0):
    """
    1-minute candles for the Doom Bot 1.3 tests. Each minute is built from 10
    smaller steps, so highs and lows are realistic.
      trend_strength  > 0: small runs of minutes keep going the same way (momentum)
      revert_strength > 0: stretched prices drift back to their average (mean reversion)
    With both at 0 it is a coin flip and no rule may show an edge.
    """
    rng = np.random.default_rng(seed)
    n = int(days * 1440)
    sub = 10
    step_vol = yearly_vol / np.sqrt(365 * 1440 * sub)
    eps = rng.normal(0, step_vol, n * sub).reshape(n, sub)
    log_p = np.empty(n + 1)
    log_p[0] = np.log(start_price)
    highs, lows = np.empty(n), np.empty(n)
    drift, anchor = 0.0, log_p[0]
    minute_vol = yearly_vol / np.sqrt(365 * 1440)
    for i in range(n):
        path = log_p[i] + np.cumsum(eps[i] + drift / sub)
        highs[i], lows[i] = max(path.max(), log_p[i]), min(path.min(), log_p[i])
        log_p[i + 1] = path[-1]
        move = log_p[i + 1] - log_p[i]
        anchor = 0.98 * anchor + 0.02 * log_p[i + 1]
        drift = trend_strength * move - revert_strength * minute_vol * np.tanh((log_p[i + 1] - anchor) / (3 * minute_vol))
    times = pd.date_range(start, periods=n, freq="1min", tz="UTC")
    return pd.DataFrame({"time": times, "open": np.exp(log_p[:-1]), "high": np.exp(highs),
                         "low": np.exp(lows), "close": np.exp(log_p[1:])})
