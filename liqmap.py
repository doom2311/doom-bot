"""
liqmap.py  -  Doom Bot 1.6: your liquidation heatmap idea, as exact rules.

YOUR IDEA (in short)
  Look at the liquidation heatmap on 1D, 4H, 1H and 15m. On each one, find
  where the big liquidation clusters sit above and below price. The side
  with more liquidity for less distance wins (10 million 500 points up beats
  2 million 600 points down, so price is expected to go up). If most
  timeframes point the same way, that is the bias; then find the entry on
  the chart in that direction.

IMPORTANT: THIS IS AN ESTIMATE
  Nobody publishes real liquidation levels. Heatmaps like CoinGlass are
  themselves models built from open interest and guessed leverage, and their
  history costs money (no free source found on Dec 13 2026). So we build our
  own estimate the same way, from Binance's free open-interest history:

  1. Each hour, if open interest (in coins) went up, that many new positions
     were opened at this hour's price, half longs and half shorts.
  2. Each new position is split over common leverages:
        10x 30 %, 25x 30 %, 50x 25 %, 100x 15 %
     A long at 100 opened with 10x is liquidated near 90.5, a short near 109.5
     (0.5 % maintenance margin).
  3. A level disappears once price trades through it (those positions were
     liquidated). If open interest falls, every level shrinks by the same share.
  4. Our candles are 1 hour, so "timeframes" become how far back the map
     looks:  15m -> last 1 day,  1H -> 3 days,  4H -> 2 weeks,  1D -> 3 months.
  5. On each map: group the levels into 0.5 % price steps (up to 15 % away),
     take the biggest step above and below, score = size / distance.
     A side wins if its score is at least `edge` times the other side's.
  6. Bias = the direction at least `need` of the 4 maps agree on.

Before Binance's open-interest files start (found automatically, around late
2021) there is no map and the idea stays flat.

Live: forward_test.py --catch-up (and the cloud service) also writes the
live map for BTC, ETH and SOL to results/liq_heatmap_live.csv every hour,
from Binance's free open-interest feed, so the idea can be judged forward.
"""
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

TIERS = [(10, 0.30), (25, 0.30), (50, 0.25), (100, 0.15)]     # (leverage, share of new positions)
MAINT = 0.005                                                # maintenance margin
WINDOWS = {"15m": 24, "1H": 72, "4H": 336, "1D": 2160}       # hours each map looks back
STEP = 0.005                                                 # 0.5 % price steps
MAX_DIST = 0.15                                              # ignore levels more than 15 % away
NBINS = int(round(MAX_DIST / STEP))

_cache = {}


def _levels(close, oi_coins):
    """Liquidation price and size (USD) of the positions opened each hour.
    Returns prices and sizes of shape (n, 8): 4 long levels then 4 short levels."""
    n = len(close)
    d = np.diff(oi_coins, prepend=np.nan)
    new_usd = np.where(np.isfinite(d) & (d > 0), d, 0.0) * close
    price = np.zeros((n, 8))
    size = np.zeros((n, 8))
    for t, (lev, share) in enumerate(TIERS):
        price[:, t] = close * (1 - 1 / lev + MAINT)              # long liquidation
        price[:, 4 + t] = close * (1 + 1 / lev - MAINT)          # short liquidation
        size[:, t] = size[:, 4 + t] = new_usd * 0.5 * share
    # Shrink factor when open interest falls: all open positions shrink by the same share.
    # 1.7 fix: a zero or missing open interest used to give a ratio of 0 (or a divide
    # by zero), and the running product then stayed 0 for ever, so every level after
    # it had size 0 and the strategy almost never traded. Now a bad value is skipped,
    # and the factor is kept as a sum of logs (a product of thousands of numbers
    # below 1 also runs down to 0 by itself).
    prev = np.concatenate([[np.nan], oi_coins[:-1]])
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = oi_coins / prev
    ratio = np.where(np.isfinite(ratio) & (ratio > 0), np.minimum(ratio, 1.0), 1.0)
    log_shrink = np.cumsum(np.log(ratio))
    return price, size, log_shrink


def heatmap_scores(df):
    """
    For every hour i (using only candles and open interest up to and including i):
    per map, the biggest cluster above and below price (USD) and its distance (%).
    Returns a dict of arrays keyed "<map>_up", "<map>_up_dist", "<map>_down", "<map>_down_dist".
    """
    key = (id(df), len(df), "liq_scores")
    if key in _cache:
        return _cache[key]
    close = df["close"].values.astype(float)
    high, low = df["high"].values.astype(float), df["low"].values.astype(float)
    n = len(df)
    oi_usd = df["oi"].values.astype(float) if "oi" in df else np.full(n, np.nan)
    oi_usd = np.where(oi_usd > 0, oi_usd, np.nan)   # 0 means "no data", not "nobody holds a position"
    oi_coins = oi_usd / close                     # open interest in coins (approximately)
    price, size, log_shrink = _levels(close, oi_coins)
    alive = size > 0
    longest = max(WINDOWS.values())
    out = {}
    for w in WINDOWS:
        for part in ("up", "up_dist", "down", "down_dist"):
            out[f"{w}_{part}"] = np.full(n, np.nan)
    have = np.isfinite(oi_coins)
    for i in range(1, n):
        j0 = max(0, i - longest)
        # wipe levels that this candle traded through (positions opened before this candle)
        blk = alive[j0:i]
        blk[:, :4] &= low[i] > price[j0:i, :4]
        blk[:, 4:] &= high[i] < price[j0:i, 4:]
        if not have[i]:
            continue
        dist = price[j0:i] / close[i] - 1
        amt = size[j0:i] * np.exp(log_shrink[i] - log_shrink[j0:i])[:, None]
        rows = np.arange(j0, i)
        for w, hours in WINDOWS.items():
            sel = rows >= i - hours
            a, dd, ok = amt[sel], dist[sel], blk[sel]
            for side, cols, sgn in (("up", slice(4, 8), 1), ("down", slice(0, 4), -1)):
                m = ok[:, cols] & (np.abs(dd[:, cols]) < MAX_DIST)
                if not m.any():
                    out[f"{w}_{side}"][i] = 0.0
                    continue
                bins = (np.abs(dd[:, cols][m]) / STEP).astype(int)
                hist = np.bincount(bins, weights=a[:, cols][m], minlength=NBINS)
                b = int(hist.argmax())
                out[f"{w}_{side}"][i] = hist[b]
                out[f"{w}_{side}_dist"][i] = (b + 0.5) * STEP * 100
    if len(_cache) > 50:
        _cache.clear()
    _cache[key] = out
    return out


def votes(df, edge):
    """Per map: +1 (up side wins), -1 (down side wins), 0 (no clear winner or no data)."""
    s = heatmap_scores(df)
    out = {}
    for w in WINDOWS:
        up = s[f"{w}_up"] / np.maximum(np.nan_to_num(s[f"{w}_up_dist"], nan=100.0), STEP * 100)
        dn = s[f"{w}_down"] / np.maximum(np.nan_to_num(s[f"{w}_down_dist"], nan=100.0), STEP * 100)
        up, dn = np.nan_to_num(up), np.nan_to_num(dn)
        out[w] = np.where((up > 0) & (up >= edge * dn), 1, np.where((dn > 0) & (dn >= edge * up), -1, 0))
    return out


def bias(df, need, edge):
    """+1 / -1 when at least `need` of the 4 maps agree, else 0."""
    key = (id(df), len(df), "liq_bias", need, edge)
    if key not in _cache:
        v = votes(df, edge)
        total_up = sum((x == 1).astype(int) for x in v.values())
        total_dn = sum((x == -1).astype(int) for x in v.values())
        _cache[key] = np.where(total_up >= need, 1, np.where(total_dn >= need, -1, 0))
    return _cache[key]


# ---------------------------------------------------------------
# Live map for the forward test (free Binance feed, no key)
# ---------------------------------------------------------------
LIVE_FILE = "liq_heatmap_live.csv"
FAPI = "https://fapi.binance.com"


def _live_frame(symbol, store_dir):
    """Hourly candles and open interest for the last ~3 months: what Binance's free feed
    gives (about 20 days of open interest) merged with what earlier runs saved."""
    import requests
    oi_path = os.path.join(store_dir, f"liq_oi_{symbol}.csv")
    r = requests.get(FAPI + "/futures/data/openInterestHist", timeout=15,
                     params={"symbol": symbol, "period": "1h", "limit": 500})
    r.raise_for_status()
    fresh = pd.DataFrame({"time": pd.to_datetime([x["timestamp"] for x in r.json()], unit="ms", utc=True),
                          "oi": [float(x["sumOpenInterestValue"]) for x in r.json()]})
    if os.path.exists(oi_path):
        old = pd.read_csv(oi_path)
        old["time"] = pd.to_datetime(old["time"], utc=True)
        fresh = pd.concat([old, fresh]).drop_duplicates("time", keep="last")
    fresh = fresh.sort_values("time")
    fresh = fresh[fresh["time"] >= fresh["time"].max() - pd.Timedelta(hours=max(WINDOWS.values()) + 48)]
    fresh.to_csv(oi_path, index=False)
    import data
    end = int(datetime.now(timezone.utc).timestamp() * 1000)
    start = int(fresh["time"].min().timestamp() * 1000)
    candles, _ = data.binance_recent(start, end, symbol=symbol)
    candles = candles.iloc[:-1]                                   # drop the candle still forming
    # Binance stamps open interest at the end of the hour; the candle that opened an hour earlier owns it
    fresh["time"] = fresh["time"] - pd.Timedelta(hours=1)
    candles["time"] = candles["time"].astype("datetime64[ns, UTC]")       # same time format on both sides
    fresh["time"] = fresh["time"].astype("datetime64[ns, UTC]")
    df = candles.merge(fresh, on="time", how="left").reset_index(drop=True)
    return df


def log_live(results_dir, coins, say=print):
    """Add every new closed hour of the live map to results/liq_heatmap_live.csv."""
    path = os.path.join(results_dir, LIVE_FILE)
    os.makedirs(results_dir, exist_ok=True)
    done = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    added = 0
    for coin, symbol in coins:
        try:
            df = _live_frame(symbol, results_dir)
        except Exception as e:                    # no internet: try again next time
            say(f"liquidation map {coin}: could not fetch ({e})")
            continue
        s = heatmap_scores(df)
        v = votes(df, 1.0)
        b3, b4 = bias(df, 3, 1.0), bias(df, 4, 1.0)
        last = None
        if len(done) and "coin" in done:
            mine = done[done["coin"] == coin]
            last = pd.to_datetime(mine["time"], utc=True).max() if len(mine) else None
        rows = []
        for i in range(len(df)):
            t = df["time"].iloc[i]
            if (last is not None and t <= last) or not np.isfinite(df["oi"].iloc[i]):
                continue
            if t < df["time"].iloc[-1] - pd.Timedelta(days=3) and last is None:
                continue                          # first run: log only the last 3 days
            row = {"time": t.isoformat(), "coin": coin, "close": df["close"].iloc[i]}
            for w in WINDOWS:
                row[f"{w}_up_musd"] = round(float(np.nan_to_num(s[f"{w}_up"][i])) / 1e6, 2)
                row[f"{w}_up_pct"] = s[f"{w}_up_dist"][i]
                row[f"{w}_down_musd"] = round(float(np.nan_to_num(s[f"{w}_down"][i])) / 1e6, 2)
                row[f"{w}_down_pct"] = s[f"{w}_down_dist"][i]
                row[f"{w}_vote"] = int(v[w][i])
            row["bias_3of4"], row["bias_4of4"] = int(b3[i]), int(b4[i])
            rows.append(row)
        if rows:
            done = pd.concat([done, pd.DataFrame(rows)], ignore_index=True)
            added += len(rows)
    if added:
        done.to_csv(path, index=False)
    return added


def live_summary(results_dir):
    """One line: how often the live 3-of-4 bias was right 24 hours later."""
    path = os.path.join(results_dir, LIVE_FILE)
    if not os.path.exists(path):
        return "Liquidation map (live, estimated): nothing logged yet."
    d = pd.read_csv(path)
    d["time"] = pd.to_datetime(d["time"], utc=True)
    right = total = 0
    for coin, g in d.groupby("coin"):
        g = g.sort_values("time").set_index("time")
        later = g["close"].reindex(g.index + pd.Timedelta(hours=24)).values
        move = np.sign(later - g["close"].values)
        has = np.isfinite(later) & (g["bias_3of4"].values != 0)
        total += int(has.sum())
        right += int((move[has] == g["bias_3of4"].values[has]).sum())
    days = (d["time"].max() - d["time"].min()).days if len(d) else 0
    if not total:
        return f"Liquidation map (live, estimated): {len(d)} hours logged over {days} days, no bias to judge yet."
    return (f"Liquidation map (live, estimated): {len(d)} hours logged over {days} days; the 3-of-4 bias "
            f"pointed the right way 24 h later {right} of {total} times ({right / total * 100:.0f} %, 50 % = coin flip).")
