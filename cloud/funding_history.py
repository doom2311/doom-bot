"""
funding_history.py  -  real perpetual funding history for the research prices (fake money only).

The research prices are Hyperliquid daily candles. Their funding column is empty, so the
history tests charge a cautious guess instead (longs pay 10 % a year). This script reads
Hyperliquid's public funding history (no keys, no account) into data/research_funding,
one file per coin: date, funding (the day's total as a fraction, + means longs pay) and
hours (how many hourly rates the day had; 24 is a full day).

It is a side store: the pass/fail numbers in research.py still use the cautious guess.
Funding-based ideas read the real history from here, and results/research/funding_check.md
shows how far the guess is from the real funding.

Hyperliquid allows about 1,200 request weight a minute and a funding page costs 20, so this
asks at most about once a second and stops after BUDGET_S seconds. Each run carries on
where the last one stopped, so the first full download spreads over a few runs.
"""
import os
import sys
import time

import numpy as np
import pandas as pd

from doom import engine, prices

ROOT = os.path.dirname(os.path.abspath(__file__))
FDATA = os.path.join(ROOT, "data", "research_funding")
DDATA = os.path.join(ROOT, "data", "daily")
REPORT = os.path.join(ROOT, "results", "research", "funding_check.md")
HISTORY_START = "2023-01-01"
ASSUMED_YEAR = 0.10                 # the guess research.py charges (longs pay 10 % a year)
BUDGET_S = float(os.environ.get("FUNDING_BUDGET_S", 480))
PAUSE_S = 1.1


def path(coin):
    return os.path.join(FDATA, f"{coin}.csv")


def load(coin):
    p = path(coin)
    if not os.path.exists(p):
        return pd.DataFrame(columns=["funding", "hours"])
    df = pd.read_csv(p, index_col=0, parse_dates=True)
    df.index = pd.to_datetime(df.index, utc=True)
    return df


def save(coin, df):
    os.makedirs(FDATA, exist_ok=True)
    out = df.sort_index().copy()
    out.index = out.index.strftime("%Y-%m-%d")
    out.index.name = "date"
    out.to_csv(path(coin), float_format="%.10g")


def to_daily(rows, today):
    """Hourly (time ms, rate) rows -> whole UTC days: summed rate and count of hours."""
    if not rows:
        return pd.DataFrame(columns=["funding", "hours"])
    f = pd.DataFrame(rows, columns=["t", "rate"]).drop_duplicates("t")
    f["date"] = pd.to_datetime(f["t"], unit="ms", utc=True).dt.floor("1D")
    d = f.groupby("date").agg(funding=("rate", "sum"), hours=("rate", "size"))
    return d.loc[d.index < today]


def fetch(coin, market, start_ms, end_ms, deadline, post=None):
    """Pages of Hyperliquid funding from start_ms, stopping at the deadline. Returns rows and
    whether the coin is fully up to date."""
    post = post or prices._post
    rows, start = [], start_ms
    while start < end_ms:
        if time.time() > deadline:
            return rows, False
        batch = post({"type": "fundingHistory", "coin": market, "startTime": start, "endTime": end_ms})
        time.sleep(PAUSE_S)
        if not batch:
            break
        rows.extend((int(f["time"]), float(f["fundingRate"])) for f in batch)
        newest = max(int(f["time"]) for f in batch)
        if len(batch) < 500 or newest <= start:
            break
        start = newest + 1
    return rows, True


def update(coins, today=None, say=print, post=None, markets=None):
    """Bring each coin's funding file up to yesterday, within the time budget."""
    today = (today or pd.Timestamp.now(tz="UTC")).floor("1D")
    end_ms = int(today.timestamp() * 1000) - 1
    deadline = time.time() + BUDGET_S
    if markets is None:
        markets = prices.Hyperliquid(say).markets()
    done, partial = [], []
    for coin in coins:
        if coin not in markets:
            continue
        have = load(coin)
        full = have.loc[have["hours"] >= 24] if len(have) else have
        if len(full) and full.index[-1] >= today - pd.Timedelta(days=1):
            done.append(coin)
            continue
        # restart from the last full day kept (a part day is fetched again)
        start = (full.index[-1] + pd.Timedelta(days=1)) if len(full) else pd.Timestamp(HISTORY_START, tz="UTC")
        try:
            rows, finished = fetch(coin, markets[coin], int(start.timestamp() * 1000), end_ms, deadline, post)
        except Exception as e:                              # one coin failing is not fatal
            say(f"funding history: {coin} failed: {e}")
            continue
        new = to_daily(rows, today)
        if not finished and len(new):
            new = new.iloc[:-1]                             # the last day may be cut short
        if len(new):
            merged = pd.concat([have.loc[~have.index.isin(new.index)], new])
            save(coin, merged)
        (done if finished else partial).append(coin)
        if not finished:
            break
    say(f"funding history: up to date {len(done)}, part done {len(partial)}, budget {BUDGET_S:.0f} s")
    return {"done": done, "partial": partial}


def report(coins, say=print):
    """Real funding vs the 10 %-a-year guess, coin by coin, written to funding_check.md."""
    lines = ["# Real funding vs the research guess", "",
             f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. Source: Hyperliquid funding history "
             "(public, no keys). The history tests charge longs 10 % a year where real funding is "
             "unknown; this page checks that guess. + means longs pay.", "",
             "| Coin | Days | From | Avg a year | Last 365 days | Days longs paid more than the guess | Lighter vs Hyperliquid (days, corr) |",
             "|---|---|---|---|---|---|---|"]
    allf = []
    for coin in coins:
        f = load(coin)
        if not len(f):
            continue
        f = f.loc[f["hours"] >= 20]
        if not len(f):
            continue
        last = f.loc[f.index > f.index[-1] - pd.Timedelta(days=365)]
        over = float((f["funding"] > ASSUMED_YEAR / 365).mean() * 100)
        cmp = "n/a"
        d = prices.load_cache(DDATA, coin)
        if len(d) and "funding" in d:
            both = pd.concat([f["funding"], d["funding"].astype(float)], axis=1, join="inner").dropna()
            if len(both) >= 5:
                cmp = f"{len(both)}, {both.corr().iloc[0, 1]:.2f}"
        lines.append(f"| {coin} | {len(f)} | {f.index[0]:%Y-%m-%d} | {f['funding'].mean() * 365 * 100:+.1f} % "
                     f"| {last['funding'].mean() * 365 * 100:+.1f} % | {over:.0f} % | {cmp} |")
        allf.append(f["funding"].rename(coin))
    if allf:
        a = pd.concat(allf, axis=1)
        lines += ["", f"All coins together: longs paid {a.stack().mean() * 365 * 100:+.1f} % a year on average "
                  f"(the guess is +{ASSUMED_YEAR * 100:.0f} %)."]
    else:
        lines += ["", "No funding history stored yet."]
    lines += ["", "Pass/fail in research.py still uses the cautious guess. Fake money only."]
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    open(REPORT, "w").write("\n".join(lines) + "\n")
    say(f"funding history: wrote {os.path.relpath(REPORT, ROOT)}")


def real_funding(coins, index):
    """Real daily funding as a coins x days table (NaN where unknown), for funding ideas."""
    cols = {}
    for c in coins:
        f = load(c)
        if len(f):
            f = f.loc[f["hours"] >= 20, "funding"].astype(float)
            cols[c] = f
    return pd.DataFrame(cols).reindex(index=index, columns=list(coins))


if __name__ == "__main__":
    coins = engine.COINS
    try:
        update(coins)
    except Exception as e:                                  # never break the research run
        print(f"funding history: update failed: {e}")
    report(coins)
    sys.exit(0)
