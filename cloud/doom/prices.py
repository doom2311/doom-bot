"""
prices.py  -  daily candles and funding from public exchange data (no keys, no accounts).

Sources, in order:
  1. Lighter  (the exchange the bot would trade on)   https://mainnet.zklighter.elliot.ai
  2. Hyperliquid (backup)                             https://api.hyperliquid.xyz/info
Binance is not used: it blocks requests from US servers, where GitHub's runners are.

Everything is cached in data/daily/<COIN>.csv, so each daily run only downloads the last
few days. One row per UTC day: open, high, low, close, volume, funding (the day's total
funding rate as a fraction; + means longs pay), source.
"""
import os
import time
from datetime import datetime, timezone

import pandas as pd
import requests

LIGHTER_URL = "https://mainnet.zklighter.elliot.ai"
HL_URL = "https://api.hyperliquid.xyz/info"
HISTORY_DAYS = 365          # enough for every rule and the volatility target to warm up
REFRESH_DAYS = 3            # always re-download the last few days (late corrections)
DAY_MS = 86_400_000
HOUR_MS = 3_600_000
TIMEOUT = 20
COLS = ["open", "high", "low", "close", "volume", "funding", "source"]
UA = {"User-Agent": "doom-bot-paper/1.0"}


def _get(url, params=None, tries=3):
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, params=params, timeout=TIMEOUT, headers=UA)
            if r.status_code == 429:
                time.sleep(2 + 3 * k)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last = e
            time.sleep(1 + k)
    raise last


def _post(body, tries=3):
    last = None
    for k in range(tries):
        try:
            r = requests.post(HL_URL, json=body, timeout=TIMEOUT, headers=UA)
            if r.status_code == 429:
                time.sleep(2 + 3 * k)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last = e
            time.sleep(1 + k)
    raise last


def _ms(x):
    x = float(x)
    return int(x if x > 1e11 else x * 1000)


# ---------------------------------------------------------------
# Lighter
# ---------------------------------------------------------------
class Lighter:
    name = "Lighter"

    def __init__(self, say=print):
        self.say = say
        self.funding_unit = None          # decided once per run from all coins (see funding_scale)

    def markets(self):
        """{symbol: market_id} for active perpetual markets."""
        try:
            data = _get(LIGHTER_URL + "/api/v1/orderBooks", {"filter": "perp"})
        except requests.HTTPError:
            data = _get(LIGHTER_URL + "/api/v1/orderBooks")
        books = data.get("order_books") or data.get("orderBooks") or []
        out = {}
        for b in books:
            status = str(b.get("status", "active")).lower()
            if status not in ("active", ""):
                continue
            out[str(b["symbol"]).upper()] = b["market_id"]
        if not out:
            raise RuntimeError(f"Lighter market list empty (keys: {list(data)[:5]})")
        return out

    def _candle_page(self, market_id, start_ms, end_ms):
        """One page of daily candles, newest first or last. Tries both endpoint spellings."""
        params = {"market_id": market_id, "resolution": "1d", "start_timestamp": start_ms,
                  "end_timestamp": end_ms, "count_back": 500}
        errors = []
        for path, key in (("/api/v1/candles", "c"), ("/api/v1/candlesticks", "candlesticks")):
            try:
                data = _get(LIGHTER_URL + path, params)
            except requests.HTTPError as e:
                errors.append(f"{path}: {e}")
                continue
            rows = data.get(key)
            if rows is None:
                errors.append(f"{path}: no '{key}' in reply (keys {list(data)[:6]})")
                continue
            out = []
            for c in rows:
                t = c.get("t", c.get("timestamp"))
                out.append({"t": _ms(t),
                            "open": float(c.get("o", c.get("open"))),
                            "high": float(c.get("h", c.get("high"))),
                            "low": float(c.get("l", c.get("low"))),
                            "close": float(c.get("c", c.get("close"))),
                            "volume": float(c.get("v", c.get("volume1", c.get("volume0", c.get("volume", 0)))) or 0)})
            return out
        raise RuntimeError("Lighter candles failed: " + " | ".join(errors))

    def candles(self, coin, market_id, start_ms, end_ms):
        rows, end = [], end_ms
        while end - start_ms >= DAY_MS:
            batch = self._candle_page(market_id, start_ms, end)
            if not batch:
                break
            rows.extend(batch)
            oldest = min(b["t"] for b in batch)
            if len(batch) < 500 or oldest >= end:
                break
            end = oldest - 1
            time.sleep(0.2)
        return rows

    def fundings(self, market_id, start_ms, end_ms):
        """Hourly funding rows as (time ms, raw rate with sign: + = longs pay)."""
        rows, end = [], end_ms
        while end - start_ms >= HOUR_MS:
            data = _get(LIGHTER_URL + "/api/v1/fundings",
                        {"market_id": market_id, "resolution": "1h", "start_timestamp": start_ms,
                         "end_timestamp": end, "count_back": 500})
            batch = data.get("fundings", [])
            if not batch:
                break
            for f in batch:
                rate = float(f.get("rate", f.get("value", 0)) or 0)
                if str(f.get("direction", "long")).lower() == "short":
                    rate = -rate
                rows.append((_ms(f["timestamp"]), rate))
            oldest = min(_ms(f["timestamp"]) for f in batch)
            if len(batch) < 500 or oldest >= end:
                break
            end = oldest - 1
            time.sleep(0.2)
        return rows


# ---------------------------------------------------------------
# Hyperliquid (backup)
# ---------------------------------------------------------------
class Hyperliquid:
    name = "Hyperliquid"

    def __init__(self, say=print):
        self.say = say
        self.funding_unit = "fraction"     # Hyperliquid's fundingRate is a fraction per hour

    def markets(self):
        meta = _post({"type": "meta"})
        out = {}
        for a in meta.get("universe", []):
            if not a.get("isDelisted"):
                out[str(a["name"]).upper()] = a["name"]
        if not out:
            raise RuntimeError("Hyperliquid market list empty")
        return out

    def candles(self, coin, market_id, start_ms, end_ms):
        rows = _post({"type": "candleSnapshot",
                      "req": {"coin": market_id, "interval": "1d", "startTime": start_ms, "endTime": end_ms}})
        return [{"t": int(c["t"]), "open": float(c["o"]), "high": float(c["h"]), "low": float(c["l"]),
                 "close": float(c["c"]), "volume": float(c.get("v", 0) or 0)} for c in rows]

    def fundings(self, market_id, start_ms, end_ms):
        rows, start = [], start_ms
        while start < end_ms:
            batch = _post({"type": "fundingHistory", "coin": market_id, "startTime": start, "endTime": end_ms})
            if not batch:
                break
            rows.extend((int(f["time"]), float(f["fundingRate"])) for f in batch)
            newest = max(int(f["time"]) for f in batch)
            if len(batch) < 500 or newest <= start:
                break
            start = newest + 1
            time.sleep(0.2)
        return rows


SOURCES = [Lighter, Hyperliquid]


# ---------------------------------------------------------------
# Cache + update
# ---------------------------------------------------------------
def cache_path(folder, coin):
    return os.path.join(folder, f"{coin}.csv")


def load_cache(folder, coin):
    p = cache_path(folder, coin)
    if not os.path.exists(p):
        return pd.DataFrame(columns=COLS)
    df = pd.read_csv(p, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index, utc=True)
    return df


def save_cache(folder, coin, df):
    os.makedirs(folder, exist_ok=True)
    out = df.copy()
    out.index = out.index.strftime("%Y-%m-%d")
    out.index.name = "date"
    out.to_csv(cache_path(folder, coin), float_format="%.10g")


def _to_daily(candles, fundings, today):
    """Whole UTC days only (the day still running is dropped)."""
    if not candles:
        return pd.DataFrame(columns=COLS[:-1])
    c = pd.DataFrame(candles).drop_duplicates("t")
    c["date"] = pd.to_datetime(c["t"], unit="ms", utc=True).dt.floor("1D")
    c = c.sort_values("t").groupby("date").last()[["open", "high", "low", "close", "volume"]]
    if fundings:
        f = pd.DataFrame(fundings, columns=["t", "rate"]).drop_duplicates("t")
        f["date"] = pd.to_datetime(f["t"], unit="ms", utc=True).dt.floor("1D")
        c["funding"] = f.groupby("date")["rate"].sum().reindex(c.index)
    else:
        c["funding"] = float("nan")
    return c.loc[c.index < today]


def funding_scale(median_abs_hourly):
    """Lighter's API docs don't say whether 'rate' is a fraction or a percent. The normal
    hourly rate is about 0.00125 % (0.01 % per 8 hours), i.e. 1.25e-5 as a fraction. If the
    typical number is above 2e-4 (over 175 % a year as a fraction), it must be percent.
    Returns (multiplier, unit name)."""
    if median_abs_hourly is not None and median_abs_hourly > 2e-4:
        return 0.01, "percent"
    return 1.0, "fraction"


def update(coins, folder, today=None, say=print, only=None, known_units=None):
    """Bring every coin's cache up to the last whole day. Tries Lighter, then Hyperliquid.
    Returns a report dict: source used, coins listed, per-source errors, funding unit."""
    today = (today or pd.Timestamp.now(tz="UTC")).floor("1D")
    end_ms = int(today.timestamp() * 1000) - 1
    report = {"tried": {}, "source": None, "coins": [], "missing": [], "funding_unit": None}
    for cls in SOURCES:
        if only and cls.name != only:
            continue
        src = cls(say)
        if known_units and known_units.get(cls.name):
            src.funding_unit = known_units[cls.name]       # decided on the first run, kept since
        try:
            t0 = time.time()
            markets = src.markets()
            listed = [c for c in coins if c in markets]
            if not listed:
                raise RuntimeError("none of our coins are listed")
            fresh, raw_rates = {}, []
            for coin in listed:
                cache = load_cache(folder, coin)
                if len(cache):
                    start = max(cache.index[-1] - pd.Timedelta(days=REFRESH_DAYS),
                                today - pd.Timedelta(days=HISTORY_DAYS))
                else:
                    start = today - pd.Timedelta(days=HISTORY_DAYS)
                start_ms = int(start.timestamp() * 1000)
                cand = src.candles(coin, markets[coin], start_ms, end_ms)
                fund = src.fundings(markets[coin], start_ms, end_ms)
                raw_rates += [abs(r) for _, r in fund]
                fresh[coin] = (cache, _to_daily(cand, fund, today))
                time.sleep(0.1)
            if not any(len(d) for _, d in fresh.values()):
                raise RuntimeError("no candles came back")
            if src.funding_unit is None:
                med = float(pd.Series(raw_rates).median()) if raw_rates else None
                mult, unit = funding_scale(med)
                src.funding_unit = unit
                report["funding_median_raw"] = med
            else:
                mult = 0.01 if src.funding_unit == "percent" else 1.0
                report["funding_median_raw"] = float(pd.Series(raw_rates).median()) if raw_rates else None
            report["funding_unit"] = src.funding_unit
            for coin, (cache, new) in fresh.items():
                if len(new):
                    new = new.copy()
                    new["funding"] = new["funding"] * mult
                    new["source"] = src.name
                    merged = pd.concat([cache.loc[~cache.index.isin(new.index)], new]).sort_index()
                else:
                    merged = cache
                merged = merged.loc[merged.index >= today - pd.Timedelta(days=HISTORY_DAYS + 30)]
                save_cache(folder, coin, merged[COLS])
            report["source"] = src.name
            report["coins"] = listed
            report["missing"] = [c for c in coins if c not in markets]
            report["tried"][src.name] = f"ok ({len(listed)} coins, {time.time() - t0:.0f} s)"
            say(f"prices: {src.name} answered for {len(listed)} coins; funding unit {report['funding_unit']}")
            return report
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"[:300]
            report["tried"][src.name] = "failed: " + msg
            say(f"prices: {src.name} failed: {msg}")
    return report


def panel(coins, folder):
    """Daily panel for the engine: close, ret, funding, high_move, low_move (like panel.to_daily)."""
    frames = {c: load_cache(folder, c) for c in coins}
    frames = {c: f for c, f in frames.items() if len(f)}
    if not frames:
        raise RuntimeError("no cached prices")
    idx = sorted(set().union(*[f.index for f in frames.values()]))
    idx = pd.DatetimeIndex(idx)
    full = pd.date_range(idx[0], idx[-1], freq="1D", tz="UTC")

    def col(name):
        return pd.DataFrame({c: f[name].astype(float) for c, f in frames.items()}).reindex(full)

    close = col("close")
    close = close.ffill(limit=3).where(close.bfill().notna())       # bridge holes up to 3 days
    prev = close.shift(1).fillna(col("open"))
    ret = close / close.shift(1) - 1
    listed = close.notna() & close.shift(1).notna()
    return {"close": close, "ret": ret.where(listed),
            "funding": col("funding").fillna(0.0),
            "high_move": col("high") / prev - 1, "low_move": col("low") / prev - 1,
            "volume": col("volume"),
            "source": pd.DataFrame({c: f["source"] for c, f in frames.items()}).reindex(full)}
