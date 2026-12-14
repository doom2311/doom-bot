"""
orderbook_check.py  -  Doom Bot 1.9: after a few weeks of recording, does the order book tell us anything?

Run it once results/orderbook has at least 2 weeks of snapshots:

    python orderbook_check.py

For each coin it asks one question, written down before any data existed:
does the book's lean (buyers vs sellers waiting near the price) point the
right way for the next hour, and for the next day?

How: the recorder saves the mid price every minute, so the future move is
known from our own files. Only non-overlapping samples are used (one per hour
for the 1-hour test, one per day for the 1-day test), so one long move is not
counted many times.

Pass rule (fixed now): correlation above 0.05 AND a t-value above 2
(about a 1 in 40 chance of luck), on at least 300 hourly or 60 daily samples.
Fewer samples = "not enough data yet", whatever the numbers say.
A pass here is a reason to keep the paper filter running, not a reason to trade.
"""
import math

import pandas as pd

import orderbook as OB

MIN_SAMPLES = {"1 hour": 300, "1 day": 60}
STEP = {"1 hour": "1h", "1 day": "1D"}


def check(snaps, horizon):
    """snaps: one coin's snapshots (index = UTC time, columns lean and mid).
    Returns {"n", "corr", "t", "hit", "verdict"} for one horizon."""
    if snaps is None or len(snaps) < 10:
        return {"n": 0, "verdict": "not enough data yet"}
    step = pd.Timedelta(STEP[horizon])
    s = snaps[["lean", "mid"]].dropna().sort_index()
    s = s[~s.index.duplicated()]
    # one sample per hour (or day): the first snapshot in each period
    picks = s.groupby(s.index.floor(STEP[horizon])).head(1)
    # the mid price one period later (the nearest snapshot within 5 minutes)
    later = s["mid"].reindex(picks.index + step, method="nearest", tolerance=pd.Timedelta(minutes=5))
    move = pd.Series(later.values, index=picks.index) / picks["mid"] - 1
    df = pd.DataFrame({"lean": picks["lean"], "move": move}).dropna()
    n = len(df)
    if n < 10 or df["lean"].std() == 0:
        return {"n": n, "verdict": "not enough data yet"}
    corr = float(df["lean"].corr(df["move"]))
    t = corr * math.sqrt(max(n - 2, 1) / max(1 - corr * corr, 1e-9))
    hit = float(((df["lean"] > 0) == (df["move"] > 0))[df["lean"] != 0].mean() * 100)
    if n < MIN_SAMPLES[horizon]:
        verdict = "not enough data yet"
    elif corr > 0.05 and t > 2:
        verdict = "points the right way (keep the paper filter running)"
    else:
        verdict = "no useful signal"
    return {"n": n, "corr": round(corr, 3), "t": round(t, 2), "hit": round(hit, 1), "verdict": verdict}


def main():
    print("Order book check (Crypto.com's book, not Lighter's)\n")
    for coin in OB.COINS:
        snaps = OB.load(coin)
        span = f"{snaps.index[0]:%Y-%m-%d} to {snaps.index[-1]:%Y-%m-%d}" if len(snaps) else "no data"
        print(f"{coin}: {len(snaps)} snapshots, {span}")
        for h in ("1 hour", "1 day"):
            r = check(snaps, h)
            nums = (f"corr {r['corr']}, t {r['t']}, lean right {r['hit']} % of the time"
                    if "corr" in r else "")
            print(f"  next {h:6s}: {r['n']} samples  {nums}  ->  {r['verdict']}")
    print("\nPass rule (fixed before any data): corr > 0.05 and t > 2, with at least "
          "300 hourly or 60 daily samples.")


if __name__ == "__main__":
    main()
