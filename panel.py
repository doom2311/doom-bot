"""
panel.py  -  Doom Bot 1.8: many coins side by side, one row per day (or hour).

Every 1.0 to 1.7 idea traded one coin at a time. The research that holds up
best in crypto (see RESEARCH_1_8.md) compares coins with each other: which
ones rose most, which ones pay the most funding. That needs a "panel": a
table with one column per coin.

    load_daily(coins)  -> dict of tables (rows = days, columns = coins):
        close, ret (daily return), funding (funding a LONG paid that day),
        high_move / low_move (biggest move up / down inside the day),
        dollar_volume, oi_change (open interest change, if downloaded)
    load_hourly(coins) -> the same, one row per hour (for the hourly ideas)
    synthetic_daily(...) -> fake panels for checking the tester itself

Costs per side (Lighter has 0 fees; this is spread + slippage, in %):
    majors 0.015 %, mid coins 0.04 %, small coins 0.08 %.
"""
import os

import numpy as np
import pandas as pd

import config
import data

# Binance USDT perpetuals that existed by 2021, so each has 4+ years of history.
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT",
         "AVAXUSDT", "LINKUSDT", "DOTUSDT", "LTCUSDT", "TRXUSDT", "BCHUSDT", "ATOMUSDT",
         "NEARUSDT", "UNIUSDT", "ETCUSDT", "FILUSDT", "AAVEUSDT", "XLMUSDT"]
MAJORS = {"BTCUSDT", "ETHUSDT"}
MIDS = {"SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT", "ADAUSDT"}


def cost_per_side(coin):
    """Spread + slippage for one trade of this coin, as a fraction (0.00015 = 0.015 %)."""
    if coin in MAJORS:
        return 0.00015
    if coin in MIDS:
        return 0.0004
    return 0.0008


def lighter_coins(say=print):
    """Coins that Lighter lists (so a result can actually be traded there), or None if offline."""
    try:
        # lighter_markets() gives (symbol, market_id, status) tuples, not dictionaries
        # (1.8 treated them as dictionaries, which caused the AttributeError).
        markets = data.lighter_markets()
        every = {str(m[0]).upper() for m in markets}
        active = {str(m[0]).upper() for m in markets if len(m) < 3 or str(m[2]).lower() == "active"}
        names = active or every                         # if Lighter words "status" differently, keep all
        coins = [c for c in COINS if c.replace("USDT", "") in names]
        if not coins:                                   # list read but nothing matched: don't trade nothing
            say("  (Lighter's market list had none of our coins; using all coins)")
            return None
        return coins
    except Exception as e:                              # offline or API changed: say so, keep going
        say(f"  (could not read Lighter's market list: {type(e).__name__}; using all coins)")
        return None


def download_all(coins=None, say=print):
    """Download or update every coin's hourly history (resumes: only new months)."""
    done = []
    for c in coins or COINS:
        try:
            data.download_binance(c)
            done.append(c)
        except Exception as e:
            say(f"  skipped {c}: {e}")
    return done


def recent_path(coin):
    return os.path.join(config.DATA_DIR, f"recent_{coin}_1h.csv")


def top_up(coins=None, say=print):
    """The monthly archive stops at the end of last month. Fetch the hours since then
    (Binance futures, no key) into data/recent_<coin>_1h.csv. Used by the 1.8 paper test."""
    import time
    got = []
    for c in coins or COINS:
        path = data.binance_path(c)
        if not os.path.exists(path):
            continue
        last = data.load(path)["time"].iloc[-1]
        if os.path.exists(recent_path(c)):
            old = data.load(recent_path(c))
            old = old[old["time"] > last]
            if len(old):
                last = max(last, old["time"].iloc[-1] - pd.Timedelta(hours=8))   # re-fetch the newest hours
        else:
            old = None
        try:
            cand, fund = data.binance_recent(int(last.timestamp() * 1000) + 1, int(time.time() * 1000), c)
        except Exception as e:
            say(f"  {c}: recent hours not available ({type(e).__name__})")
            continue
        if cand.empty:
            continue
        df = data.merge_funding(cand, fund)
        if old is not None and len(old):
            df = pd.concat([old[old["time"] < df["time"].iloc[0]], df])
        df = df.drop_duplicates("time").sort_values("time")
        df.to_csv(recent_path(c), index=False)
        got.append(c)
    return got


def _hourly_table(coin, recent=False):
    path = data.binance_path(coin)
    if not os.path.exists(path):
        return None
    df = data.load(path)
    if recent and os.path.exists(recent_path(coin)):
        new = data.load(recent_path(coin))
        df = pd.concat([df, new[new["time"] > df["time"].iloc[-1]]])
    return df.set_index("time")


def _oi_hourly(coin):
    oi = data.load_oi(coin)
    if oi is None or oi.empty:
        return None
    return oi.set_index("time")["oi_usd"]


def load_hourly(coins=None, with_oi=False, recent=False):
    """One row per hour, one column per coin (missing before a coin was listed).
    recent=True adds the hours fetched by top_up() (this month so far)."""
    tabs = {}
    for c in coins or COINS:
        t = _hourly_table(c, recent)
        if t is not None:
            tabs[c] = t
    if not tabs:
        raise RuntimeError("no coin history found; run the download first")
    idx = sorted(set().union(*[t.index for t in tabs.values()]))
    idx = pd.DatetimeIndex(idx)
    out = {}
    for col in ("open", "high", "low", "close", "volume", "funding_rate"):
        out[col] = pd.DataFrame({c: t[col].reindex(idx) for c, t in tabs.items()})
    out["ret"] = out["close"].pct_change(fill_method=None)
    out["funding"] = out["funding_rate"].fillna(0.0)
    if with_oi:
        ois = {c: (_oi_hourly(c) if os.path.exists(data.metrics_path(c)) else None) for c in tabs}
        out["oi"] = pd.DataFrame({c: (s.reindex(idx) if s is not None else np.nan) for c, s in ois.items()})
    return out


GAP_FILL_DAYS = 3


def to_daily(h):
    """Turn an hourly panel into a daily one (days run 00:00 to 24:00 UTC)."""
    close = h["close"].resample("1D").last()
    # A day or two with no candles (an archive hole) would otherwise blank every
    # long average for months (a 360-day high needs 360 days without a hole) and
    # drop the price move across the hole. Carry the last price over gaps of up
    # to 3 days: the move then lands on the day trading resumes. Longer gaps stay
    # empty and gap_report() warns about them.
    close = close.ffill(limit=GAP_FILL_DAYS).where(close.bfill().notna())   # never past the last day
    first_open = h["open"].resample("1D").first()
    prev = close.shift(1).fillna(first_open)
    out = {
        "close": close,
        "ret": close / close.shift(1) - 1,
        "funding": h["funding"].resample("1D").sum(min_count=1).fillna(0.0),
        "high_move": h["high"].resample("1D").max() / prev - 1,
        "low_move": h["low"].resample("1D").min() / prev - 1,
        "dollar_volume": (h["close"] * h["volume"]).resample("1D").sum(min_count=1),
    }
    if "oi" in h:
        oi = h["oi"].resample("1D").last()
        out["oi_change"] = oi / oi.shift(1) - 1
    # a coin only counts from its first full day of trading
    listed = close.notna() & close.shift(1).notna()
    out["ret"] = out["ret"].where(listed)
    return out


def gap_report(D, min_days=1):
    """Holes still left in each coin's daily closes after to_daily() filled the
    short ones (so every hole here was longer than GAP_FILL_DAYS). Only counts days
    after a coin's first day and before its last.
    Returns [(coin, first day still empty, days still empty)]."""
    out = []
    close = D["close"]
    for c in close.columns:
        s = close[c]
        if s.notna().sum() == 0:
            continue
        s = s.loc[s.first_valid_index():s.last_valid_index()]
        miss = s.isna()
        run_id = (miss != miss.shift()).cumsum()
        for _, grp in s[miss].groupby(run_id[miss]):
            if len(grp) >= min_days:
                out.append((c, str(grp.index[0].date()), len(grp)))
    return out


def load_daily(coins=None, with_oi=False, recent=False):
    return to_daily(load_hourly(coins, with_oi, recent))


# ---------------------------------------------------------------
# Fake panels, for checking the tester
# ---------------------------------------------------------------
def synthetic_hourly(n_coins=12, years=4, seed=0, momentum=0.0, carry=0.0, start="2020-01-01"):
    """
    Fake coins that share a common market move.
      momentum > 0 : each coin has a slowly changing hidden drift, so coins that
                     rose recently keep rising (cross-sectional momentum works).
      carry > 0    : coins with high funding fall afterwards (funding carry works).
      both 0       : nothing works (any profit would be a bug or luck).
    """
    rng = np.random.default_rng(seed)
    n = int(years * 365 * 24)
    hv = 0.7 / np.sqrt(365 * 24)
    market = rng.normal(0, hv * 0.7, n)
    drift = np.zeros((n, n_coins))
    if momentum:
        d = np.zeros(n_coins)
        for t in range(n):                               # random walk in each coin's drift
            if t % 24 == 0:
                d = 0.99 * d + rng.normal(0, momentum * hv * 0.01, n_coins)
            drift[t] = d
    fund = np.zeros((n, n_coins))
    hidden = rng.normal(0, 1, n_coins)
    for t in range(0, n, 8):                              # funding every 8 hours
        hidden = 0.98 * hidden + rng.normal(0, 0.2, n_coins)
        fund[t] = 0.0001 + 0.0002 * hidden
    steps = market[:, None] + rng.normal(0, hv * 0.7, (n, n_coins)) + drift
    if carry:
        f8 = pd.DataFrame(fund).replace(0, np.nan).ffill().fillna(0).values
        steps -= carry * f8 / 8                          # high funding -> price drifts down
    close = 100 * np.exp(np.cumsum(steps, axis=0))
    idx = pd.date_range(start, periods=n, freq="1h", tz="UTC")
    names = (COINS + [f"C{i:02d}USDT" for i in range(n_coins)])[:n_coins]   # real names so pairs run
    c = pd.DataFrame(close, index=idx, columns=names)
    o = c.shift(1).fillna(c.iloc[0])
    wig = np.abs(rng.normal(0, 0.002, (n, n_coins)))
    h = {"close": c, "open": o,
         "high": np.maximum(o, c) * (1 + wig), "low": np.minimum(o, c) * (1 - wig),
         "volume": pd.DataFrame(1000.0, index=idx, columns=names),
         "funding_rate": pd.DataFrame(fund, index=idx, columns=names)}
    h["high"] = pd.DataFrame(h["high"], index=idx, columns=names)
    h["low"] = pd.DataFrame(h["low"], index=idx, columns=names)
    h["ret"] = c.pct_change(fill_method=None)
    h["funding"] = h["funding_rate"]
    # make the later coins "listed" later, like real alts
    for i, name in enumerate(names[n_coins // 2:]):
        cut = idx[min(n - 1, (i + 1) * 24 * 60)]
        for k in ("close", "open", "high", "low", "ret", "volume"):
            h[k].loc[:cut, name] = np.nan
    return h


def synthetic_daily(**kw):
    return to_daily(synthetic_hourly(**kw))
