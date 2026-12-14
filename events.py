"""
events.py  -  times of big US news that often moves BTC hard.

Used by the news filter: Doom Bot can stay flat for a few hours around them.
  - FOMC rate decisions: 2:00 pm New York time on the days below
    (scheduled meetings from the Federal Reserve's published calendar;
    emergency meetings are left out because nobody knew them in advance).
  - US jobs report (NFP): 8:30 am New York time, first Friday of the month.
    This is a simple rule; a few months the release moves to another Friday.
  - Anything in data/events.csv (one UTC time per line, column "time"),
    so you can add CPI dates or other events yourself.
"""
import os

import config
from datetime import date, datetime, timedelta

import pandas as pd

FOMC_DAYS = """
2020-01-29 2020-04-29 2020-06-10 2020-07-29 2020-09-16 2020-11-05 2020-12-16
2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09
""".split()


def _us_summer_time(d):
    """True if New York is on daylight saving time that day (2nd Sunday Mar - 1st Sunday Nov)."""
    def nth_sunday(year, month, n):
        first = date(year, month, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    return nth_sunday(d.year, 3, 2) <= d < nth_sunday(d.year, 11, 1)


def _new_york_to_utc(d, hour, minute):
    offset = 4 if _us_summer_time(d) else 5
    return pd.Timestamp(datetime(d.year, d.month, d.day, hour, minute)) + pd.Timedelta(hours=offset)


def event_times(start_year=2019, end_year=2030):
    """All event times in UTC."""
    times = []
    for s in FOMC_DAYS:
        d = date.fromisoformat(s)
        times.append(_new_york_to_utc(d, 14, 0))
    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            first = date(year, month, 1)
            friday = first + timedelta(days=(4 - first.weekday()) % 7)
            times.append(_new_york_to_utc(friday, 8, 30))
    extra = os.path.join(config.DATA_DIR, "events.csv")
    if os.path.exists(extra):
        times += list(pd.to_datetime(pd.read_csv(extra)["time"]).dt.tz_localize(None))
    return pd.DatetimeIndex(sorted(times)).tz_localize("UTC")


def blackout_mask(df, hours_before=2, hours_after=2):
    """
    True for candles whose decision would put us in the market during a news window.
    The decision after candle i closes is acted on at candle i+1, so we look at
    when candle i+1 starts.
    """
    next_start = df["time"] + (df["time"].diff().median() if len(df) > 1 else pd.Timedelta(hours=1))
    ev = event_times()
    idx = ev.searchsorted(next_start - pd.Timedelta(hours=hours_after))
    mask = []
    for t, k in zip(next_start, idx):
        mask.append(k < len(ev) and ev[k] - pd.Timedelta(hours=hours_before) <= t)
    return pd.Series(mask, index=df.index)
