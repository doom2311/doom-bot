"""
intraday.py  -  Doom Bot 1.4: trades that last from minutes up to ONE DAY.

RETIRED in 1.5: none of these passed, and the 24 h close removed the trend
mix's edge (see CHANGELOG.md). Kept as the record of what was tested; the
1.5 forward test borrows only variant_grid() for its settings.

Every rule here is flat again within 24 hours, so the bot never holds for
days or years. Each idea comes from published intraday research and has at
most 5 settings, all fixed BEFORE any result was seen:

  (a) intraday_momentum : the return since 00:00 UTC, measured after H hours,
                          predicts the rest of the day. Hold until 00:00 UTC.
                          (Gao, Han, Li & Zhou 2018 for stocks; Wen et al. 2022
                          for Bitcoin.)
  (b) opening_range     : breakout of the first 30 or 60 minutes of the Asia
                          (Tokyo 09:00), London (08:00) or New York (09:30)
                          session, ATR stop, closed by the end of the session.
                          (15-minute candles.)
  (c) time_of_day       : some hours of the day / days of the week drift up or
                          down (Baur, Cahill, Godfrey & Liu 2019; Aharon & Qadan
                          2019). Each hour's average is learned only from the
                          PAST, and traded only if it is clearly not zero.
  (d) funding_drift     : around Binance's 8-hour funding times (00, 08, 16 UTC)
                          crowded longs/shorts close before paying, then come
                          back. Trade the hours before or after a settlement.
  (e) doom_mix          : the existing doom_mix signal (news filter on), with
                          three one-day limits: no cap, 24h close, 24h review (see HOLD).

All signals are +1 long, -1 short, 0 flat, one value per candle, computed from
past candles only. The backtester acts on the NEXT candle's open.

Nothing here places orders or needs an API key.
"""
from datetime import time as dtime

import numpy as np
import pandas as pd

from backtester import BAR_SECONDS
from strategies import STRATEGIES

MAX_HOLD_HOURS = 24


def bars_per_hour(df):
    sec = (df["time"].iloc[1] - df["time"].iloc[0]).total_seconds()
    return max(1, int(round(3600 / sec)))


def cap_hold(sig, max_bars):
    """
    Force any position flat after max_bars candles. The backtester holds candle
    i+1 on the signal of candle i, so max_bars signal values = max_bars candles held.
    After the cap it stays flat until the signal changes.
    """
    v = np.asarray(sig, dtype=int)
    out = np.zeros_like(v)
    run, prev = 0, 0
    for i, x in enumerate(v):
        if x == 0:
            run = 0
        elif x == prev:
            run += 1
        else:
            run = 0
        out[i] = x if (x != 0 and run < max_bars) else 0
        prev = x
    return pd.Series(out, index=getattr(sig, "index", None))


def _capped(sig, df):
    return cap_hold(sig, MAX_HOLD_HOURS * bars_per_hour(df))


# ---------------------------------------------------------------
# (a) intraday time-series momentum (1h candles)
# ---------------------------------------------------------------
def intraday_momentum(df, hours=12, **_):
    """After `hours` hours of the UTC day, go with the day's return so far; flat at 00:00 UTC."""
    t = df["time"]
    day = t.dt.floor("D")
    hour = t.dt.hour                          # candle open hour; it closes at hour+1
    open_of_day = df.groupby(day)["open"].transform("first")
    so_far = df["close"] / open_of_day - 1
    sign = np.sign(so_far).where(hour == hours - 1)      # decided at the close of hour `hours`
    held = sign.groupby(day).ffill().fillna(0)
    held[hour == 23] = 0                      # the 23:00 candle's signal closes us at 00:00
    if hours >= 24:
        held[:] = 0
    return _capped(held.astype(int), df)


# ---------------------------------------------------------------
# (b) session opening-range breakout (15-minute candles)
# ---------------------------------------------------------------
SESSIONS = {  # local opening time, local closing time, time zone
    "asia": (dtime(9, 0), dtime(15, 0), "Asia/Tokyo"),
    "london": (dtime(8, 0), dtime(16, 30), "Europe/London"),
    "newyork": (dtime(9, 30), dtime(16, 0), "America/New_York"),
}


def opening_range(df, session="london", range_minutes=30, **_):
    """
    The first `range_minutes` of the session set a high and a low. The first
    close above the high -> long, below the low -> short, until the session
    ends (one trade per session). The stop (stop_atr) is handled by the backtester.
    """
    open_t, close_t, tz = SESSIONS[session]
    local = df["time"].dt.tz_convert(tz)
    mins = local.dt.hour * 60 + local.dt.minute
    o_min = open_t.hour * 60 + open_t.minute
    c_min = close_t.hour * 60 + close_t.minute
    weekday = local.dt.weekday < 5
    bar = int((df["time"].iloc[1] - df["time"].iloc[0]).total_seconds() // 60)
    in_range = weekday & (mins >= o_min) & (mins < o_min + range_minutes)
    after = weekday & (mins >= o_min + range_minutes) & (mins + bar <= c_min)
    day = local.dt.date
    hi = df["high"].where(in_range).groupby(day).transform("max")
    lo = df["low"].where(in_range).groupby(day).transform("min")
    up = (df["close"] > hi) & after
    dn = (df["close"] < lo) & after
    first = pd.Series(np.where(up, 1, np.where(dn, -1, 0)), index=df.index)
    # keep only the first breakout of each session, then hold it to the end
    first_nz = first.where(first != 0)
    started = first_nz.groupby(day).transform("first")          # direction of the first break
    began = first_nz.notna().groupby(day).cumsum() > 0           # from the first break on
    held = started.where(began & after, 0).fillna(0)
    # the last candle of the session must already say 0, so we are out by the close
    last = after & ~(after.shift(-1, fill_value=False) & (day.shift(-1) == day))
    held[last] = 0
    return _capped(held.astype(int), df)


# ---------------------------------------------------------------
# (c) time-of-day / day-of-week effects, learned only from the past
# ---------------------------------------------------------------
def time_of_day(df, bucket="hour", lookback_days=365, t_stat=2.0, **_):
    """
    For every hour, look up the average return of the same hour of the day (or
    the same hour of the week, or the same weekday) over the PAST lookback_days,
    and its t-statistic. Hold that hour only if |t| > t_stat, in the sign of
    the average. Uses 1-hour candles.
    """
    t = df["time"]
    r = df["close"].pct_change().fillna(0)      # return of each candle
    if bucket == "hour":
        key, per_day = t.dt.hour, 1.0             # one value of each bucket per day
    elif bucket == "hour_of_week":
        key, per_day = t.dt.weekday * 24 + t.dt.hour, 1 / 7
    else:                                        # "weekday": its 24 hourly returns
        key, per_day = t.dt.weekday, 24 / 7
    window = max(10, int(lookback_days * per_day))
    need = max(10, window // 3)
    want = pd.Series(0, index=df.index)
    for _, idx in r.groupby(key).groups.items():
        past = r.loc[idx].shift(1)               # only earlier candles of the same bucket
        m = past.rolling(window, min_periods=need).mean()
        sd = past.rolling(window, min_periods=need).std()
        cnt = past.rolling(window, min_periods=need).count()
        tt = m / (sd / np.sqrt(cnt))
        want.loc[idx] = np.where(tt > t_stat, 1, np.where(tt < -t_stat, -1, 0))
    # signal[i] decides candle i+1, so shift the wish for each candle back by one
    held = want.shift(-1).fillna(0)
    return _capped(held.astype(int), df)


# ---------------------------------------------------------------
# (d) price drift around the 8-hour funding settlements
# ---------------------------------------------------------------
FUNDING_HOURS = (0, 8, 16)
BASE_RATE = 0.0001            # Binance's normal 0.01 % per 8 hours


def funding_drift(df, when="before", hours=1, **_):
    """
    Use the LAST settled funding rate (known) as the sign of the crowd.
    before: in the `hours` hours before the next settlement, trade AGAINST the
            crowd (crowded longs sell to avoid paying).
    after : in the `hours` hours after a settlement, trade WITH the crowd
            (they come back).
    A rate within 0.002 % of the normal 0.01 % counts as no crowd.
    """
    t = df["time"]
    fr = df["funding_rate"].where(df["funding_rate"] != 0)
    last = fr.ffill().fillna(BASE_RATE)
    dev = last - BASE_RATE
    crowd = np.where(dev > 0.00002, 1, np.where(dev < -0.00002, -1, 0))
    hour = t.dt.hour
    # hours since the last settlement (0..7) for the candle we will HOLD (next candle)
    h_next = (hour + 1) % 24
    since = h_next % 8
    if when == "before":
        active = since >= 8 - hours
        sig = np.where(active, -crowd, 0)
    else:
        active = since < hours
        sig = np.where(active, crowd, 0)
    return _capped(pd.Series(sig, index=df.index).astype(int), df)


# ---------------------------------------------------------------
# (e) doom_mix (news filter on). The one-day limit is NOT in its signal: the
#     backtester applies it, in three ways (see HOLD below).
# ---------------------------------------------------------------
_mix, MIX_NEWS_GRID = STRATEGIES["doom_mix_news"]


# ---------------------------------------------------------------
# The fixed settings (at most 5 per idea). Chosen before any result.
# ---------------------------------------------------------------
GRIDS = {
    "intraday_momentum": [dict(hours=h) for h in (4, 8, 12, 16, 23)],
    "opening_range": [dict(session="asia", range_minutes=60, stop_atr=1.5),
                      dict(session="london", range_minutes=30, stop_atr=1.5),
                      dict(session="london", range_minutes=60, stop_atr=1.5),
                      dict(session="newyork", range_minutes=30, stop_atr=1.5),
                      dict(session="newyork", range_minutes=60, stop_atr=1.5)],
    "time_of_day": [dict(bucket="hour", lookback_days=90, t_stat=2.0),
                    dict(bucket="hour", lookback_days=365, t_stat=2.0),
                    dict(bucket="hour", lookback_days=365, t_stat=3.0),
                    dict(bucket="hour_of_week", lookback_days=365, t_stat=2.0),
                    dict(bucket="weekday", lookback_days=365, t_stat=2.0)],
    "funding_drift": [dict(when="before", hours=1), dict(when="before", hours=2),
                      dict(when="before", hours=4), dict(when="after", hours=1),
                      dict(when="after", hours=2)],
    "doom_mix": MIX_NEWS_GRID,
}
FUNCS = {"intraday_momentum": intraday_momentum, "opening_range": opening_range,
         "time_of_day": time_of_day, "funding_drift": funding_drift, "doom_mix": _mix}
TIMEFRAMES = {"intraday_momentum": "1h", "opening_range": "15m", "time_of_day": "1h",
              "funding_drift": "1h", "doom_mix": "1h"}

# Protecting the account comes first: every 1.4 trade has a stop from the start
# (its own, or 3 ATR), and each idea is tested with three ways of booking profit.
# The stop is never moved (no trailing stops either); see backtester.py (book_at_r).
PROTECT_STOP_ATR = 3.0
BOOKING = {"no booking": 0, "book at 1R": 1, "book at 2R": 2}


GUARD = {"guard off": False, "guard on": True}   # the fund guard: see backtester.py

# How long a doom_mix trade may stay open (the other four ideas always close
# within the day by their own rules, plus a hard 24 h close as a safety net):
#   no cap     : exit only by the strategy's own rules (as in 1.1)
#   24h close  : closed after 24 hours, always
#   24h review : after 24 hours, closed unless it reached its booking point
#                (1R without booking); if it did, it stays open at most 3x
#                leverage, stop unchanged, until its normal exit
HOLD = {"no cap": {}, "24h close": {"max_hold_hours": 24},
        "24h review": {"max_hold_hours": 24, "review": True}}
SAFETY_HOLD = {"max_hold_hours": 24}


def holds(idea):
    return list(HOLD) if idea == "doom_mix" else [None]


def variant(idea, booking, guard="guard off", hold=None):
    parts = [idea] + ([hold] if hold else []) + [booking, guard]
    return " | ".join(parts)


def variant_grid(idea, booking, guard="guard off", hold=None):
    extra = HOLD[hold] if hold else SAFETY_HOLD
    return [{**p, "stop_atr": p.get("stop_atr") or PROTECT_STOP_ATR, "trail": False,
             "book_at_r": BOOKING[booking], "guard": GUARD[guard], **extra} for p in GRIDS[idea]]


def all_variants():
    """(idea, booking, guard, hold) for every variant tested."""
    return [(idea, b, g, h) for idea in FUNCS for h in holds(idea) for b in BOOKING for g in GUARD]


# every setting tried counts
SETTINGS_COUNT = sum(len(GRIDS[i]) for i, *_ in all_variants())


def register():
    """Add every variant to the strategy list the walk-forward uses."""
    for idea, b, g, h in all_variants():
        STRATEGIES[variant(idea, b, g, h)] = (FUNCS[idea], variant_grid(idea, b, g, h))
