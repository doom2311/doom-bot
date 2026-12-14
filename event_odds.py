"""
event_odds.py  -  Doom Bot 2.0: "what usually happens to BTC after big US news".

This is your "1000 possibilities" idea for a news day, made honest:

  1. Take every past event of the same kind (CPI, Fed rate decision, US jobs report).
  2. For each one, measure BTC's move in the 4 and 24 hours after it. Divide the move
     by how jumpy BTC was in the week before (so a calm 2023 and a wild 2022 can be
     compared fairly).
  3. Draw 2000 possible outcomes from those past reactions and multiply them by how
     jumpy BTC is THIS week.
  4. Report: the share of outcomes that end up (P(up)), the middle move, the range
     that holds 80 % of them, and the chance of a move bigger than 3 %.

Honest limits (shown on the dashboard too):
  - There are only about 50 to 90 past events of each kind. So P(up) has a wide
    margin of error (95 %). When that margin includes 50 %, the dashboard says "coin flip".
  - Drawing 2000 outcomes does NOT add information: it only replays the past events.
    The SIZE of the move is the useful part (for stops and position size).
  - It also compares event days with normal days at the same hour, so you can see
    how much bigger the moves usually are.

Event dates:
  - CPI and jobs report: the official release dates from the US Bureau of Labor
    Statistics (bls.gov), read on 13 Dec 2026. Future jobs-report dates after the
    list are estimated (first Friday) and marked "estimated".
  - Fed decisions: events.FOMC_DAYS plus the Fed's 2027 schedule (2:00 pm New York time).
  - Your own: data/events.csv with columns time (UTC) and kind.

Not a trade signal and not in the luck count: no rule is chosen from it.
Nothing here trades. Run by nightly.py once a day; also:  python event_odds.py
"""
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

import config
import events

HORIZONS = [4, 24]          # hours after the event
DRAWS = 2000                # possible outcomes drawn from past reactions
BIG_MOVE = 3.0              # % move counted as "big"
WEEK = 168                  # hours used to measure how jumpy BTC is
OUT = os.path.join(config.RESULTS_DIR, "event_odds.json")

# Official BLS release dates (bls.gov/bls/news-release/cpi.htm and empsit.htm, read 13 Dec 2026).
# Release time is 8:30 am New York time. Late 2025 dates moved because of the US government shutdown.
CPI_DAYS = """
2019-02-13 2019-03-12 2019-04-10 2019-05-10 2019-06-12 2019-07-11 2019-08-13 2019-09-12
2019-10-10 2019-11-13 2019-12-11
2020-01-14 2020-02-13 2020-03-11 2020-04-10 2020-05-12 2020-06-10 2020-07-14 2020-08-12
2020-09-11 2020-10-13 2020-11-12 2020-12-10
2021-01-13 2021-02-10 2021-03-10 2021-04-13 2021-05-12 2021-06-10 2021-07-13 2021-08-11
2021-09-14 2021-10-13 2021-11-10 2021-12-10
2022-01-12 2022-02-10 2022-03-10 2022-04-12 2022-05-11 2022-06-10 2022-07-13 2022-08-10
2022-09-13 2022-10-13 2022-11-10 2022-12-13
2023-01-12 2023-02-14 2023-03-14 2023-04-12 2023-05-10 2023-06-13 2023-07-12 2023-08-10
2023-09-13 2023-10-12 2023-11-14 2023-12-12
2024-01-11 2024-02-13 2024-03-12 2024-04-10 2024-05-15 2024-06-12 2024-07-11 2024-08-14
2024-09-11 2024-10-10 2024-11-13 2024-12-11
2025-01-15 2025-02-12 2025-03-12 2025-04-10 2025-05-13 2025-06-11 2025-07-15 2025-08-12
2025-09-11 2025-10-24 2025-12-18
2026-01-13 2026-02-13 2026-03-11 2026-04-10 2026-05-12 2026-06-10 2026-07-14 2026-08-12
2026-09-11 2026-10-14 2026-11-10 2026-12-10
2027-01-13 2027-02-11 2027-03-10 2027-04-13 2027-05-12 2027-06-10 2027-07-14 2027-08-11
2027-09-14 2027-10-14 2027-11-10 2027-12-10
""".split()

JOBS_DAYS = """
2019-02-01 2019-03-08 2019-04-05 2019-05-03 2019-06-07 2019-07-05 2019-08-02 2019-09-06
2019-10-04 2019-11-01 2019-12-06
2020-01-10 2020-02-07 2020-03-06 2020-04-03 2020-05-08 2020-06-05 2020-07-02 2020-08-07
2020-09-04 2020-10-02 2020-11-06 2020-12-04
2021-01-08 2021-02-05 2021-03-05 2021-04-02 2021-05-07 2021-06-04 2021-07-02 2021-08-06
2021-09-03 2021-10-08 2021-11-05 2021-12-03
2022-01-07 2022-02-04 2022-03-04 2022-04-01 2022-05-06 2022-06-03 2022-07-08 2022-08-05
2022-09-02 2022-10-07 2022-11-04 2022-12-02
2023-01-06 2023-02-03 2023-03-10 2023-04-07 2023-05-05 2023-06-02 2023-07-07 2023-08-04
2023-09-01 2023-10-06 2023-11-03 2023-12-08
2024-01-05 2024-02-02 2024-03-08 2024-04-05 2024-05-03 2024-06-07 2024-07-05 2024-08-02
2024-09-06 2024-10-04 2024-11-01 2024-12-06
2025-01-10 2025-02-07 2025-03-07 2025-04-04 2025-05-02 2025-06-06 2025-07-03 2025-08-01
2025-09-05 2025-11-20 2025-12-16
2026-01-09 2026-02-11 2026-03-06 2026-04-03 2026-05-08 2026-06-05 2026-07-02 2026-08-07
2026-09-04 2026-10-02 2026-11-06 2026-12-04
""".split()

# Fed decision days after events.FOMC_DAYS, from the Fed's revised 2027 schedule (press release of
# 12 Nov 2026, read 13 Dec 2026). The 26-27 Oct 2027 meeting is strategy-only (no decision), so it is left out.
FOMC_LATER = "2027-01-27 2027-03-17 2027-04-28 2027-06-09 2027-07-28 2027-09-15 2027-11-17 2028-01-26".split()

NAMES = {"CPI": "US inflation (CPI)", "FOMC": "Fed rate decision", "JOBS": "US jobs report"}


def event_table(until_year=2030):
    """Every known event: time (UTC), kind, and whether the date is estimated."""
    rows = []
    for s in CPI_DAYS:
        rows.append((events._new_york_to_utc(date.fromisoformat(s), 8, 30), "CPI", False))
    for s in JOBS_DAYS:
        rows.append((events._new_york_to_utc(date.fromisoformat(s), 8, 30), "JOBS", False))
    last_jobs = date.fromisoformat(JOBS_DAYS[-1])
    for year in range(last_jobs.year, until_year + 1):          # after the official list: first Friday (estimate)
        for month in range(1, 13):
            first = date(year, month, 1)
            friday = first + timedelta(days=(4 - first.weekday()) % 7)
            if friday.month == 1 and friday.day <= 2:              # New Year: BLS moves it a week later
                friday += timedelta(days=7)
            if friday > last_jobs + timedelta(days=20):
                rows.append((events._new_york_to_utc(friday, 8, 30), "JOBS", True))
    for s in events.FOMC_DAYS + FOMC_LATER:
        rows.append((events._new_york_to_utc(date.fromisoformat(s), 14, 0), "FOMC", False))
    extra = os.path.join(config.DATA_DIR, "events.csv")
    if os.path.exists(extra):
        try:
            e = pd.read_csv(extra)
            kinds = e["kind"] if "kind" in e else ["YOURS"] * len(e)
            for t, k in zip(pd.to_datetime(e["time"], utc=True), kinds):
                rows.append((t.tz_localize(None), str(k).upper(), False))
        except Exception as ex:
            print(f"could not read data/events.csv ({ex}); skipping it")
    df = pd.DataFrame(rows, columns=["time", "kind", "estimated"])
    df["time"] = pd.to_datetime(df["time"]).dt.tz_localize("UTC")
    return df.drop_duplicates(["time", "kind"]).sort_values("time").reset_index(drop=True)


def wilson(k, n, z=1.96):
    """95 % margin of error for a share k/n (Wilson interval). Returns (low, high) in %.
    95 % (not 80 %) because the dashboard looks at 3 kinds x 2 time spans: with a looser
    margin one of them would show a "lean" by pure chance quite often."""
    if n == 0:
        return None, None
    p = k / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round((mid - half) * 100, 1), round((mid + half) * 100, 1)


def reactions(close, times, h):
    """For each event time: BTC's move over h hours, divided by last week's jumpiness.
    close: hourly closes indexed by candle OPEN time (Binance style), so the close of the
    candle that opened at t-1h is the price at time t."""
    logp = np.log(close)
    r1 = logp.diff()
    out = []
    for t in times:
        start = t.floor("h")                       # the hour the news lands in
        i0 = start - pd.Timedelta(hours=1)         # candle that closes just before it
        i1 = start + pd.Timedelta(hours=h - 1)     # candle that closes h hours later
        if i0 not in logp.index or i1 not in logp.index:
            continue
        week = r1.loc[i0 - pd.Timedelta(hours=WEEK - 1): i0]
        if week.count() < WEEK * 0.8:
            continue
        vol = float(week.std()) * math.sqrt(h)
        move = float(logp.loc[i1] - logp.loc[i0])
        if not (vol > 0 and np.isfinite(move)):
            continue
        out.append({"time": t, "move": move, "z": move / vol})
    return pd.DataFrame(out)


def normal_days(close, hour, h, event_times, every=2):
    """Same measure on ordinary days at the same UTC hour, at least a day away from any event."""
    idx = close.index
    cands = idx[(idx.hour == hour)][::every] + pd.Timedelta(hours=1)    # "news" lands at the next full hour
    ev = pd.DatetimeIndex(event_times)
    keep = []
    for t in cands:
        k = ev.searchsorted(t)
        near = (k < len(ev) and abs(ev[k] - t) < pd.Timedelta(hours=24)) or \
               (k > 0 and abs(t - ev[k - 1]) < pd.Timedelta(hours=24))
        if not near:
            keep.append(t)
    return reactions(close, keep, h)


def summarize(z, vol_now_h, rng, holdout_start, times):
    """Turn past reactions into the dashboard numbers."""
    n = len(z)
    draws = rng.choice(z, size=DRAWS, replace=True) * vol_now_h
    pct = (np.exp(draws) - 1) * 100
    ups = int((z > 0).sum())
    lo, hi = wilson(ups, n)
    before = z[times < holdout_start]
    recent = z[times >= holdout_start]
    return {"past_events": n,
            "p_up": round(float((pct > 0).mean()) * 100, 1),
            "p_up_margin": [lo, hi],
            "coin_flip": lo is None or lo <= 50 <= hi,
            "median_pct": round(float(np.median(pct)), 2),
            "low_pct": round(float(np.percentile(pct, 10)), 2),
            "high_pct": round(float(np.percentile(pct, 90)), 2),
            "p_big_move": round(float((np.abs(pct) > BIG_MOVE).mean()) * 100, 1),
            "up_share_before": round(float((before > 0).mean()) * 100, 1) if len(before) else None,
            "up_share_last_12_months": round(float((recent > 0).mean()) * 100, 1) if len(recent) else None,
            "events_last_12_months": int(len(recent))}


def compute(close, now=None, seed=7):
    """close: BTC hourly closes (index = candle open time, UTC). Returns the report dict."""
    close = close.dropna()
    now = now or close.index[-1] + pd.Timedelta(hours=1)
    table = event_table()
    holdout_start = now - pd.Timedelta(days=365)
    r1 = np.log(close).diff().iloc[-WEEK:]
    vol_week = float(r1.std())
    rng = np.random.default_rng(seed)
    kinds = {}
    for kind in sorted(table["kind"].unique()):
        past = table[(table["kind"] == kind) & (table["time"] < now - pd.Timedelta(hours=max(HORIZONS)))]
        k = {"name": NAMES.get(kind, kind)}
        for h in HORIZONS:
            r = reactions(close, past["time"], h)
            if len(r) < 12:
                k[f"h{h}"] = None
                continue
            s = summarize(r["z"].values, vol_week * math.sqrt(h), rng, holdout_start,
                          pd.DatetimeIndex(r["time"]))
            hour = int(pd.Series([t.floor("h").hour for t in r["time"]]).mode()[0])
            base = normal_days(close, (hour - 1) % 24, h, table["time"])
            if len(base) >= 50:
                s["bigger_than_normal"] = round(float(r["z"].abs().median() / base["z"].abs().median()), 2)
                s["normal_p_up"] = round(float((base["z"] > 0).mean()) * 100, 1)
            k[f"h{h}"] = s
        if any(k.get(f"h{h}") for h in HORIZONS):
            kinds[kind] = k
    # the next event of each kind (and one that happened in the last 24 hours), soonest first
    later = table[table["time"] > now - pd.Timedelta(hours=24)]
    upcoming = later.groupby("kind", sort=False).head(1).sort_values("time")
    nxt = [{"kind": r.kind, "name": NAMES.get(r.kind, r.kind),
            "time": r.time.isoformat(), "estimated": bool(r.estimated),
            "hours_away": round((r.time - now).total_seconds() / 3600, 1),
            "has_history": r.kind in kinds}
           for r in upcoming.itertuples()]
    return {"made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "data_to": f"{close.index[-1]:%Y-%m-%d %H:%M} UTC",
            "btc_week_jumpiness_pct_per_hour": round(vol_week * 100, 3),
            "draws": DRAWS, "big_move_pct": BIG_MOVE,
            "kinds": kinds, "next": nxt,
            "plain": plain(kinds, nxt)}


def plain(kinds, nxt):
    """One or two sentences for the dashboard."""
    if not nxt:
        return "No CPI, Fed or jobs-report date known yet. Add dates to data/events.csv."
    e = next((x for x in nxt if x["hours_away"] > -24), nxt[0])
    k = kinds.get(e["kind"], {})
    s = k.get("h24") or k.get("h4")
    h = e["hours_away"]
    when = ("now" if -1 < h < 1 else f"{-h:.0f} h ago" if h < 0 else
            f"in {h:.0f} h" if h < 48 else f"in {h / 24:.0f} days")
    if not s:
        return f"Next: {e['name']} {when}. Not enough BTC history yet to measure its usual move."
    size = (f"after past {e['name']}s, 80 % of 24-hour moves fell between {s['low_pct']:+.1f} % and "
            f"{s['high_pct']:+.1f} % at this week's jumpiness")
    bigger = f", about {s['bigger_than_normal']:.1f}x a normal day" if s.get("bigger_than_normal") else ""
    if s["coin_flip"]:
        side = " Direction: coin flip (no reliable lean)."
    else:
        side = (f" Up {s['p_up']:.0f} % of the time (margin {s['p_up_margin'][0]:.0f}-{s['p_up_margin'][1]:.0f} %),"
                f" from only {s['past_events']} events, so a lean, not a promise.")
    return f"Next: {e['name']} {when}. {size[0].upper() + size[1:]}{bigger}.{side}"


def btc_hourly(synthetic=False):
    if synthetic:
        import panel
        h = panel.synthetic_hourly(n_coins=2, years=6, seed=5, start="2019-01-01")
        return h["close"].iloc[:, 0]
    import panel
    h = panel.load_hourly([config.BINANCE_SYMBOL], recent=True)
    return h["close"][config.BINANCE_SYMBOL]


def main():
    synthetic = "--synthetic" in sys.argv
    close = btc_hourly(synthetic)
    rep = compute(close)
    rep["synthetic"] = synthetic
    path = OUT.replace(".json", "_synthetic.json") if synthetic else OUT
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1, default=str)
    print(rep["plain"])
    for kind, k in rep["kinds"].items():
        for h in HORIZONS:
            s = k.get(f"h{h}")
            if s:
                print(f"  {k['name']:<22} {h:>2} h: {s['past_events']} events, up {s['p_up']:.0f} % "
                      f"(margin {s['p_up_margin'][0]}-{s['p_up_margin'][1]}), 80 % range "
                      f"{s['low_pct']:+.2f} to {s['high_pct']:+.2f} %, big move {s['p_big_move']:.0f} %, "
                      f"x{s.get('bigger_than_normal', '?')} vs normal")
    print(f"saved {path}")


if __name__ == "__main__":
    main()
