"""
data.py  -  downloads price history and funding rates, and loads them.

Two sources:
  1. Lighter's public API  (the exchange we will trade on; history is short)
  2. Binance's public data archive (years of BTC perpetual history, used
     only to have enough data to test on; Lighter's price follows the
     same BTC price closely)

Run it from a terminal:
    python data.py binance          # several years of 1h candles + funding
    python data.py binance ETHUSDT  # same for another coin
    python data.py lighter          # whatever Lighter has (newer)
Files are saved in the data/ folder as CSV.

None of this needs an API key.
"""
import io
import os
import sys
import time
import zipfile
from datetime import datetime, timezone

import pandas as pd
import requests

import config

DATA_DIR = config.DATA_DIR
COLUMNS = ["time", "open", "high", "low", "close", "volume", "funding_rate"]


# ---------------------------------------------------------------
# Lighter
# ---------------------------------------------------------------
def lighter_get(path, **params):
    """GET a Lighter public endpoint and return the JSON."""
    r = requests.get(config.LIGHTER_URL + path, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def lighter_market_id(symbol=config.SYMBOL):
    """Find the market number Lighter uses for a symbol like 'BTC'."""
    books = lighter_get("/api/v1/orderBooks", filter="perp")["order_books"]
    for book in books:
        if book["symbol"].upper() == symbol.upper():
            return book["market_id"]
    raise ValueError(f"{symbol} not found. Lighter lists: {[b['symbol'] for b in books]}")


def lighter_markets():
    """All perpetual markets Lighter lists, with symbol and market id."""
    books = lighter_get("/api/v1/orderBooks", filter="perp")["order_books"]
    return [(b["symbol"], b["market_id"], b["status"]) for b in books]


def lighter_min_order_usd():
    """Smallest order Lighter accepts per coin, in dollars ({"BTC": 10.0, ...}).
    Read from the same public market list (field min_quote_amount). Coins that
    don't report it are left out."""
    books = lighter_get("/api/v1/orderBooks", filter="perp")["order_books"]
    out = {}
    for b in books:
        try:
            v = float(b.get("min_quote_amount") or 0)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out[str(b["symbol"]).upper()] = v
    return out


RES_MS = {"1m": 60_000, "5m": 300_000, "15m": 900_000, "30m": 1_800_000,
          "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}


def lighter_candles(market_id, resolution, start_ms, end_ms):
    """Download candles between two times (milliseconds), 500 at a time."""
    rows = []
    end = end_ms
    step = RES_MS.get(resolution, 3_600_000)
    while end - start_ms >= step:          # Lighter refuses a window shorter than one candle
        try:
            data = lighter_get("/api/v1/candles", market_id=market_id,
                               resolution=resolution, start_timestamp=start_ms,
                               end_timestamp=end, count_back=500)
        except requests.HTTPError:
            if rows:                       # keep the pages we already have
                break
            raise
        batch = data.get("c", [])
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < 500:               # fewer than a full page: nothing older left
            break
        oldest = min(c["t"] for c in batch)
        if oldest >= end:
            break
        end = oldest - 1
        time.sleep(0.2)                    # be polite to the API
    if not rows:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume"])
    df = pd.DataFrame(rows).drop_duplicates("t").sort_values("t")
    df = df.rename(columns={"t": "time", "o": "open", "h": "high",
                            "l": "low", "c": "close", "v": "volume"})
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    return df[["time", "open", "high", "low", "close", "volume"]]


def lighter_fundings(market_id, start_ms, end_ms, quiet=False):
    """
    Hourly funding rates.
    ASSUMPTION to check on the first real download: 'rate' is a fraction
    per hour and 'direction' says which side pays. We print a sanity
    check so you can see if the numbers look sensible.
    """
    rows = []
    end = end_ms
    while end - start_ms >= 3_600_000:     # funding is hourly; smaller windows are refused
        try:
            data = lighter_get("/api/v1/fundings", market_id=market_id,
                               resolution="1h", start_timestamp=start_ms,
                               end_timestamp=end, count_back=500)
        except requests.HTTPError:
            if rows:
                break
            raise
        batch = data.get("fundings", [])
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < 500:
            break
        oldest = min(f["timestamp"] for f in batch)
        if oldest >= end:
            break
        end = oldest - 1
        time.sleep(0.2)
    if not rows:
        return pd.DataFrame(columns=["time", "funding_rate"])
    f = pd.DataFrame(rows).drop_duplicates("timestamp")
    rate = f["rate"].astype(float)
    # if direction says shorts pay, flip the sign so + always means "longs pay"
    if "direction" in f:
        rate = rate.where(f["direction"].str.lower() != "short", -rate)
    unit = "ms" if f["timestamp"].max() > 1e11 else "s"
    out = pd.DataFrame({"time": pd.to_datetime(f["timestamp"], unit=unit, utc=True),
                        "funding_rate": rate})
    yearly = out["funding_rate"].mean() * 24 * 365 * 100
    if not quiet:
        print(f"Sanity check: average funding = {yearly:.1f} % a year "
          "(BTC is usually between -20 % and +30 %; if you see thousands, "
              "the rate is in percent: divide by 100 in lighter_fundings)")
    return out.sort_values("time")


def to_ms(times):
    """Times -> milliseconds since 1970 (works whatever unit pandas stores them in)."""
    return (times - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)


def full_history(market_id=None, days=600, symbol=None):
    """
    Long history for live use: the downloaded Binance file (up to last month)
    plus Lighter's own 1h candles and funding since then (up to the last closed candle).
    """
    bar_ms = 3600 * 1000
    hist = load(binance_path(symbol)).tail(24 * days).reset_index(drop=True)
    market_id = market_id if market_id is not None else lighter_market_id()
    end = int(time.time() * 1000)
    start = max(end - 45 * 86400 * 1000, int(hist["time"].iloc[-1].timestamp() * 1000) + bar_ms)
    hist.attrs["recent_from_ms"], hist.attrs["recent_source"] = start, "Binance"
    if start >= end - bar_ms:
        return hist
    source = "Lighter"
    try:
        live = lighter_candles(market_id, config.TIMEFRAME, start, end)
        funding = lighter_fundings(market_id, start, end, quiet=True) if len(live) else None
    except Exception as e:                                   # Lighter down or changed: use Binance
        print("Lighter history failed, using Binance:", e)
        live, funding = binance_recent(start, end, symbol)
        source = "Binance"
    if len(live):
        live = live[live["time"] >= pd.Timestamp(start, unit="ms", tz="UTC")]
        open_ms = to_ms(live["time"])
        live = live[open_ms + bar_ms <= end]                 # drop the candle still running
        live = merge_funding(live, funding)
        hist = pd.concat([hist, live]).drop_duplicates("time", keep="last")
    out = hist.sort_values("time").reset_index(drop=True)
    # candles from recent_from_ms on came from recent_source (the forward test's catch-up labels them)
    out.attrs["recent_from_ms"], out.attrs["recent_source"] = start, source if len(live) else "Binance"
    return out


BINANCE_FAPI = "https://fapi.binance.com"


def binance_recent(start_ms, end_ms, symbol=None):
    """Backup source: recent 1h candles and funding from Binance futures (no key needed)."""
    rows, t = [], start_ms
    while t < end_ms:
        r = requests.get(BINANCE_FAPI + "/fapi/v1/klines", timeout=15,
                         params={"symbol": symbol or config.BINANCE_SYMBOL, "interval": config.TIMEFRAME,
                                 "startTime": t, "endTime": end_ms, "limit": 1500})
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        rows.extend(batch)
        t = batch[-1][0] + 1
        if len(batch) < 1500:
            break
    candles = pd.DataFrame({"time": pd.to_datetime([k[0] for k in rows], unit="ms", utc=True),
                            "open": [float(k[1]) for k in rows], "high": [float(k[2]) for k in rows],
                            "low": [float(k[3]) for k in rows], "close": [float(k[4]) for k in rows],
                            "volume": [float(k[5]) for k in rows]})
    try:
        r = requests.get(BINANCE_FAPI + "/fapi/v1/fundingRate", timeout=15,
                         params={"symbol": symbol or config.BINANCE_SYMBOL, "startTime": start_ms,
                                 "endTime": end_ms, "limit": 1000})
        r.raise_for_status()
        f = r.json()
        funding = pd.DataFrame({"time": pd.to_datetime([x["fundingTime"] for x in f], unit="ms", utc=True),
                                "funding_rate": [float(x["fundingRate"]) for x in f]})
    except Exception:
        funding = pd.DataFrame(columns=["time", "funding_rate"])
    return candles, funding


def download_lighter(days=365):
    market_id = lighter_market_id()
    end_ms = int(time.time() * 1000)
    start_ms = end_ms - days * 86400 * 1000
    candles = lighter_candles(market_id, config.TIMEFRAME, start_ms, end_ms)
    funding = lighter_fundings(market_id, start_ms, end_ms)
    df = merge_funding(candles, funding)
    return save(df, f"lighter_{config.SYMBOL}_{config.TIMEFRAME}.csv")


# ---------------------------------------------------------------
# Binance public archive (data.binance.vision), monthly zip files
# ---------------------------------------------------------------
ARCHIVE = "https://data.binance.vision/data/futures/um/monthly"


def _read_zip_csv(url):
    r = requests.get(url, timeout=60)
    if r.status_code == 404:
        return None                         # month not published yet
    r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        raw = z.read(z.namelist()[0]).decode()
    first = raw.split("\n", 1)[0]
    has_header = not first[:1].isdigit()     # newer files start with a header line
    return pd.read_csv(io.StringIO(raw), header=0 if has_header else None)


def _to_time(column):
    """Binance times are in milliseconds, but some newer files use microseconds."""
    t = column.astype("int64")
    t = t.where(t < 10**14, t // 1000)        # microseconds -> milliseconds
    return pd.to_datetime(t, unit="ms", utc=True)


def binance_path(symbol=None):
    symbol = symbol or config.BINANCE_SYMBOL
    return os.path.join(DATA_DIR, f"binance_{symbol}_{config.TIMEFRAME}.csv")


def download_binance(symbol=None, start="2020-01", end=None):
    """
    Download monthly files from Binance's public archive.
    If the CSV already exists, only the newest months are downloaded again,
    so running this every month takes seconds instead of minutes.
    """
    symbol = symbol or config.BINANCE_SYMBOL
    end = end or datetime.now(timezone.utc).strftime("%Y-%m")
    old = None
    if os.path.exists(binance_path(symbol)):
        old = load(binance_path(symbol))
        last = old["time"].iloc[-1]
        start = f"{last.year}-{last.month:02d}"           # redo the last month we have
        old = old[old["time"] < pd.Timestamp(start + "-01", tz="UTC")]
    months = pd.period_range(start, end, freq="M")
    candles, funding = [], []
    for m in months:
        tag = f"{m.year}-{m.month:02d}"
        print(f"downloading {symbol} {tag}")
        k = _read_zip_csv(f"{ARCHIVE}/klines/{symbol}/{config.TIMEFRAME}/"
                          f"{symbol}-{config.TIMEFRAME}-{tag}.zip")
        if k is not None:
            k = k.iloc[:, :6]
            k.columns = ["time", "open", "high", "low", "close", "volume"]
            candles.append(k)
        f = _read_zip_csv(f"{ARCHIVE}/fundingRate/{symbol}/{symbol}-fundingRate-{tag}.zip")
        if f is not None:
            f = f.iloc[:, [0, -1]]          # calc_time, last_funding_rate
            f.columns = ["time", "funding_rate"]
            funding.append(f)
    if not candles:
        if old is None:
            raise RuntimeError(f"No data found for {symbol} on Binance's archive")
        print("no new months yet")
        return binance_path(symbol)
    c = pd.concat(candles)
    c["time"] = _to_time(c["time"])
    fr = pd.concat(funding) if funding else pd.DataFrame(columns=["time", "funding_rate"])
    fr["time"] = _to_time(fr["time"])
    df = merge_funding(c, fr)
    if old is not None and len(old):
        df = pd.concat([old, df]).drop_duplicates("time").sort_values("time")
    return save(df, os.path.basename(binance_path(symbol)))


# ---------------------------------------------------------------
# Open interest (Doom Bot 1.6): Binance's daily "metrics" files
#   One small zip per day per coin, 5-minute rows: open interest in coins and
#   in USD, plus long/short ratios. Binance only publishes these from some
#   date on (found automatically, not 2020), so open-interest rules simply
#   stay out before that date. Saved as one hourly file per coin; a second
#   run only fetches the new days.
# ---------------------------------------------------------------
DAILY = "https://data.binance.vision/data/futures/um/daily"


def metrics_path(symbol):
    return os.path.join(DATA_DIR, f"binance_{symbol}_oi_1h.csv")


def _metrics_url(symbol, day):
    return f"{DAILY}/metrics/{symbol}/{symbol}-metrics-{day:%Y-%m-%d}.zip"


def _metrics_exists(symbol, day):
    try:
        return requests.head(_metrics_url(symbol, day), timeout=30).status_code == 200
    except requests.RequestException:
        return False


def _first_metrics_day(symbol, lo, hi):
    """Binance publishes every day from its first file on, so a binary search finds the start."""
    if not _metrics_exists(symbol, hi):
        return None
    while (hi - lo).days > 1:
        mid = (lo + (hi - lo) // 2).normalize()       # whole days only
        if _metrics_exists(symbol, mid):
            hi = mid
        else:
            lo = mid
    return hi if not _metrics_exists(symbol, lo) else lo


def _one_metrics_day(symbol, day):
    for attempt in range(3):
        try:
            d = _read_zip_csv(_metrics_url(symbol, day))
            if d is None:
                return None
            d = d.rename(columns=str.strip)
            d = d[["create_time", "sum_open_interest", "sum_open_interest_value"]]
            d.columns = ["time", "oi", "oi_usd"]
            d["time"] = pd.to_datetime(d["time"], utc=True)
            return d
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def download_metrics(symbol, start="2020-01-01", say=print, workers=8):
    """Hourly open interest for one coin (last value of each hour). Returns the file path."""
    from concurrent.futures import ThreadPoolExecutor
    path = metrics_path(symbol)
    today = pd.Timestamp.now(tz="UTC").normalize()
    yesterday = today - pd.Timedelta(days=1)
    old = None
    if os.path.exists(path):
        old = pd.read_csv(path)
        old["time"] = pd.to_datetime(old["time"], utc=True)
        first = old["time"].iloc[-1].normalize()           # redo the last day (it may be partial)
    else:
        first = _first_metrics_day(symbol, pd.Timestamp(start, tz="UTC"), yesterday - pd.Timedelta(days=1))
        if first is None:
            raise RuntimeError(f"no open-interest files found for {symbol}")
        say(f"  {symbol}: open-interest history starts {first.date()}")
    days = list(pd.date_range(first.normalize(), yesterday, freq="D"))
    if not days:
        return path
    say(f"  {symbol}: downloading {len(days)} days of open interest (one small file per day)...")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        parts = [d for d in pool.map(lambda d: _one_metrics_day(symbol, d), days) if d is not None]
    if not parts and old is None:
        raise RuntimeError(f"could not download open interest for {symbol}")
    if parts:
        new = pd.concat(parts).sort_values("time")
        new["time"] = new["time"].dt.floor("h")
        new = new.groupby("time").last().reset_index()
        df = new if old is None else pd.concat([old[old["time"] < new["time"].iloc[0]], new])
        df = df.drop_duplicates("time").sort_values("time")
        os.makedirs(DATA_DIR, exist_ok=True)
        df.to_csv(path, index=False)
        missing = len(days) - len(parts)
        say(f"  {symbol}: saved {len(df)} hours of open interest" + (f" ({missing} days missing)" if missing else ""))
    return path


def load_oi(symbol):
    """Hourly open interest (USD) for a coin, or None if it was never downloaded."""
    path = metrics_path(symbol)
    if not os.path.exists(path):
        return None
    d = pd.read_csv(path)
    d["time"] = pd.to_datetime(d["time"], utc=True)
    return d[["time", "oi_usd"]]


# ---------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------
def merge_funding(candles, funding):
    """Put each funding payment on the candle during which it was paid."""
    candles = candles.sort_values("time").reset_index(drop=True)
    candles["funding_rate"] = 0.0
    if len(funding):
        f = funding.copy()
        f["time"] = f["time"].dt.floor(config.TIMEFRAME.replace("m", "min"))
        f = f.groupby("time")["funding_rate"].sum()
        candles["funding_rate"] = candles["time"].map(f).fillna(0.0)
    for col in ["open", "high", "low", "close", "volume", "funding_rate"]:
        candles[col] = candles[col].astype(float)
    return candles[COLUMNS]


def download_binance_1m(symbol=None, start="2023-01", end=None, say=print):
    """
    1-minute candles from Binance's public archive (Doom Bot 1.3 research).
    One small file per month in data/1m/, so a second run only fetches the
    newest month. About 2 to 3 MB per month per coin.
    """
    import numpy as np
    symbol = symbol or config.BINANCE_SYMBOL
    folder = os.path.join(DATA_DIR, "1m")
    os.makedirs(folder, exist_ok=True)
    end = end or datetime.now(timezone.utc).strftime("%Y-%m")
    this_month = datetime.now(timezone.utc).strftime("%Y-%m")
    for m in pd.period_range(start, end, freq="M"):
        tag = f"{m.year}-{m.month:02d}"
        path = os.path.join(folder, f"{symbol}-1m-{tag}.npz")
        if os.path.exists(path) and tag != this_month:
            continue
        k = _read_zip_csv(f"{ARCHIVE}/klines/{symbol}/1m/{symbol}-1m-{tag}.zip")
        if k is None:
            continue
        say(f"downloaded {symbol} 1m {tag}")
        k = k.iloc[:, :5]
        k.columns = ["time", "open", "high", "low", "close"]
        t = k["time"].astype("int64")
        t = t.where(t < 10**14, t // 1000).to_numpy()            # milliseconds
        np.savez_compressed(path, t=t, ohlc=k[["open", "high", "low", "close"]].to_numpy(float))
    return folder


def load_1m(symbol=None, start="2023-01"):
    """All downloaded 1-minute candles for a symbol, oldest first."""
    import glob
    import numpy as np
    symbol = symbol or config.BINANCE_SYMBOL
    files = sorted(glob.glob(os.path.join(DATA_DIR, "1m", f"{symbol}-1m-*.npz")))
    files = [f for f in files if f[-11:-4] >= start]
    if not files:
        raise RuntimeError(f"No 1-minute data for {symbol}. It downloads on the first run.")
    parts = []
    for f in files:
        z = np.load(f)
        d = pd.DataFrame(z["ohlc"], columns=["open", "high", "low", "close"])
        d["time"] = pd.to_datetime(z["t"], unit="ms", utc=True)
        parts.append(d)
    df = pd.concat(parts).drop_duplicates("time").sort_values("time").reset_index(drop=True)
    bad = (df[["open", "high", "low", "close"]] <= 0).any(axis=1)
    return df[~bad].reset_index(drop=True)


def save(df, name):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, name)
    df.to_csv(path, index=False)
    print(f"saved {len(df)} candles to {path}")
    return path


def load(path):
    df = pd.read_csv(path)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    if "funding_rate" not in df:
        df["funding_rate"] = 0.0
    prices = df[["open", "high", "low", "close"]]
    bad = (prices <= 0).any(axis=1) | prices.isna().any(axis=1)
    if bad.any():
        print(f"WARNING: dropped {int(bad.sum())} rows with zero or missing prices")
        df = df[~bad]
    df = df.drop_duplicates("time")
    return df.sort_values("time").reset_index(drop=True)


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "binance"
    if source == "lighter":
        print("Lighter perp markets:", lighter_markets())
        download_lighter()
    else:
        download_binance(sys.argv[2] if len(sys.argv) > 2 else None)
