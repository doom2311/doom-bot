"""
chart.py  -  candles for the dashboard's price chart (2.0.1).

The 2.0 dashboard was rebuilt without the 1.9 price chart. This brings it back:
any coin the bot trades, at 15m / 1h / 4h / 1d, from Lighter (the exchange we would
trade on), with Binance as backup. Read-only public data, no keys.
"""
import threading
import time

import pandas as pd
import requests

import data
import panel

RES_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
COINS = [c.replace("USDT", "") for c in panel.COINS]
_cache, _lock = {}, threading.Lock()
_markets = {"at": 0.0, "ids": {}}


def _market_ids():
    """{coin: Lighter market id}, read at most once an hour."""
    if time.time() - _markets["at"] > 3600 or not _markets["ids"]:
        try:
            _markets["ids"] = {str(s).upper(): mid for s, mid, *_ in data.lighter_markets()}
        except Exception as e:
            print(f"chart: Lighter market list not available ({type(e).__name__})")
        _markets["at"] = time.time()
    return _markets["ids"]


def _binance(coin, res, count):
    r = requests.get(data.BINANCE_FAPI + "/fapi/v1/klines", timeout=10,
                     params={"symbol": coin + "USDT", "interval": res, "limit": min(count, 1500)})
    r.raise_for_status()
    rows = r.json()
    return pd.DataFrame({"time": pd.to_datetime([k[0] for k in rows], unit="ms", utc=True),
                         "open": [float(k[1]) for k in rows], "high": [float(k[2]) for k in rows],
                         "low": [float(k[3]) for k in rows], "close": [float(k[4]) for k in rows]})


def candles(coin="BTC", res="1h", count=300):
    """Recent candles as [{time (seconds, UTC), open, high, low, close}], newest last."""
    coin = str(coin).upper()
    if coin not in COINS:
        raise ValueError("unknown coin")
    if res not in RES_SECONDS:
        raise ValueError("unknown resolution")
    count = max(20, min(int(count), 1000))
    key = (coin, res, count)
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < (15 if res == "15m" else 60):
            return hit[1]
    end = int(time.time() * 1000)
    start = end - count * RES_SECONDS[res] * 1000
    source, df = None, None
    mid = _market_ids().get(coin)
    if mid is not None:
        try:
            df = data.lighter_candles(mid, res, start, end)
            source = "Lighter" if len(df) else None
        except Exception as e:
            print(f"chart: Lighter candles for {coin} failed ({type(e).__name__}), using Binance")
    if not source:
        df = _binance(coin, res, count)
        source = "Binance"
    bars = [{"time": int(t.timestamp()), "open": float(o), "high": float(h), "low": float(l), "close": float(c)}
            for t, o, h, l, c in zip(df["time"], df["open"], df["high"], df["low"], df["close"])]
    out = {"coin": coin, "res": res, "source": source, "candles": bars[-count:]}
    with _lock:
        _cache[key] = (time.time(), out)
    return out
