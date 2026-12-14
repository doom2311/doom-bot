"""
event_rule.py  -  the big-news rule (Doom Bot 1.7).

Your idea, as agreed: on CPI, FOMC, US jobs (NFP) and PCE times,
  1. stay flat while the first sharp move happens,
  2. wait for the first 1-hour candle after the release to close,
  3. trade in the direction that hour closed (up = long, down = short),
  4. stop-loss at the other end of that first hour, exit after a fixed time.

Leverage follows your rule: risk-based, skip if it would need less than 5x,
never above 30x (tested with and without the 5x minimum).

Needs 1-minute candles (from Jan 2023), because US data comes out at
8:30 New York time, which is not the start of an hour.

Event times we know for sure:
  - FOMC: from the Fed's calendar (events.py)
  - Jobs report: first Friday of the month (events.py; a few months differ)
  - CPI: 2026 and 2027 dates from the BLS schedule (below)
  - Anything you add to data/events.csv (CPI or PCE dates of older years,
    for example): columns time (UTC) and kind
Older CPI and PCE dates are NOT built in, so the backtest uses FOMC, jobs
reports and the 2026 CPI dates only. It says so in its report.
"""
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

import config
import events
import zones

# CPI release days (8:30 New York time), from the BLS schedule read on 13 Dec 2026
CPI_DAYS = """
2025-12-18
2026-01-13 2026-02-13 2026-03-11 2026-04-10 2026-05-12 2026-06-10
2026-07-14 2026-08-12 2026-09-11 2026-10-14 2026-11-10 2026-12-10
2027-01-13 2027-02-11 2027-03-10 2027-04-13 2027-05-12 2027-06-10
2027-07-14 2027-08-11 2027-09-14 2027-10-14 2027-11-10 2027-12-10
""".split()

WAIT_MINUTES = 60          # first 1-hour candle after the release must close
HOLDS = [4, 24]            # hours to stay in the trade (tested)


def event_table():
    """Every known event: time (UTC) and kind (FOMC, JOBS, CPI, or from events.csv)."""
    rows = []
    for s in events.FOMC_DAYS:
        rows.append((events._new_york_to_utc(date.fromisoformat(s), 14, 0), "FOMC"))
    for year in range(2019, 2031):
        for month in range(1, 13):
            first = date(year, month, 1)
            friday = first + timedelta(days=(4 - first.weekday()) % 7)
            if friday.month == 1 and friday.day == 1:      # New Year's Day: released a week later
                friday += timedelta(days=7)
            rows.append((events._new_york_to_utc(friday, 8, 30), "JOBS"))
    for s in CPI_DAYS:
        rows.append((events._new_york_to_utc(date.fromisoformat(s), 8, 30), "CPI"))
    extra = os.path.join(config.DATA_DIR, "events.csv")
    if os.path.exists(extra):
        e = pd.read_csv(extra)
        kinds = e["kind"] if "kind" in e else ["YOURS"] * len(e)
        for t, k in zip(pd.to_datetime(e["time"]), kinds):
            rows.append((pd.Timestamp(t).tz_localize(None) if pd.Timestamp(t).tzinfo else pd.Timestamp(t), str(k)))
    df = pd.DataFrame(rows, columns=["time", "kind"])
    df["time"] = pd.to_datetime(df["time"]).dt.tz_localize("UTC")
    return df.drop_duplicates("time").sort_values("time").reset_index(drop=True)


def next_events(now=None, n=5):
    """The next few events after `now` (for the News agent and the Decider)."""
    now = pd.Timestamp(now or pd.Timestamp.now(tz="UTC"))
    t = event_table()
    return t[t["time"] >= now - pd.Timedelta(hours=2)].head(n)


def state_now(now=None):
    """
    What the rule says right now:
      ('quiet', None)                 no event close by
      ('wait', event)                 an event is within 2 hours before, or its first hour is still running
      ('follow', event)               the first hour has closed in the last few hours: its direction can be traded
    """
    now = pd.Timestamp(now or pd.Timestamp.now(tz="UTC"))
    t = event_table()
    near = t[(t["time"] > now - pd.Timedelta(hours=6)) & (t["time"] < now + pd.Timedelta(hours=2))]
    if near.empty:
        return "quiet", None
    ev = near.iloc[0]
    if now < ev["time"] + pd.Timedelta(minutes=WAIT_MINUTES):
        return "wait", ev
    return "follow", ev


def simulate(m1, hourly, table, hold_hours=4, risk_pct=2.0, min_lev=5.0, max_lev=30.0,
             cost=None, cost_multiplier=1.0):
    """Backtest the rule on 1-minute candles. Returns (equity Series, trades DataFrame, info)."""
    if cost is None:
        from backtester import cost_per_side
        cost = cost_per_side(hourly, "1h")
    cost *= cost_multiplier
    t = m1["time"].values.astype("datetime64[ns]")
    o, h, lo, c = (m1[x].values.astype(float) for x in ("open", "high", "low", "close"))
    n = len(t)
    equity, trades = 1.0, []
    info = {"events": 0, "no_data": 0, "flat_hour": 0, "leverage_under_min": 0}
    busy = np.datetime64("1970-01-01")
    curve = np.ones(n)
    last = 0
    for ev_time, kind in zip(table["time"], table["kind"]):
        e64 = zones._np(ev_time)
        if e64 < t[0] or e64 > t[-1]:
            continue
        info["events"] += 1
        a = int(np.searchsorted(t, e64))
        b = int(np.searchsorted(t, e64 + np.timedelta64(WAIT_MINUTES, "m")))
        if b >= n - 1 or b - a < WAIT_MINUTES * 0.8 or e64 < busy:
            info["no_data"] += 1
            continue
        first_open, first_close = o[a], c[b - 1]
        if first_close == first_open:
            info["flat_hour"] += 1
            continue
        side = 1 if first_close > first_open else -1
        entry = o[b]
        stop = lo[a:b].min() if side == 1 else h[a:b].max()
        stop_frac = abs(entry - stop) / entry
        if (entry - stop) * side <= 0:
            info["flat_hour"] += 1
            continue
        lev = zones.leverage_for(stop_frac + 2 * cost, risk_pct, min_lev, max_lev)
        if lev <= 0:
            info["leverage_under_min"] += 1
            continue
        end = int(np.searchsorted(t, t[b] + np.timedelta64(hold_hours, "h")))
        end = min(end, n - 1)
        hit = (lo[b:end] <= stop) if side == 1 else (h[b:end] >= stop)
        if hit.any():
            j = b + int(np.argmax(hit))
            px = (min(stop, o[j]) if side == 1 else max(stop, o[j]))
            reason = "stop"
        else:
            j, px, reason = end, c[end], "time"
        ret = max(lev * ((px - entry) / entry * side - 2 * cost), -1.0)
        curve[last:b] = equity
        curve[b:j] = equity * (1 + np.maximum(lev * ((c[b:j] - entry) / entry * side), -1.0))
        equity *= 1 + ret
        last = j
        busy = t[j]
        trades.append({"event": kind, "event_time": pd.Timestamp(ev_time), "side": side,
                       "entry_time": pd.Timestamp(t[b]).tz_localize("UTC"), "entry": entry,
                       "stop": float(stop), "exit_time": pd.Timestamp(t[j]).tz_localize("UTC"),
                       "exit": float(px), "reason": reason, "leverage": round(lev, 2),
                       "stop_pct": round(stop_frac * 100, 3), "pnl": ret,
                       "r": ret / (risk_pct / 100)})
    curve[last:] = equity
    eq = pd.Series(curve, index=pd.to_datetime(t).tz_localize("UTC"))
    return eq, pd.DataFrame(trades), info
