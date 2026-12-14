"""
td_heatmap.py  -  live liquidation heatmap from tradingdigits.io (Doom Bot 1.7)

What it does
  Once an hour it asks tradingdigits.io where large liquidations sit for
  BTC, ETH and SOL (24h, 7d and 30d views) and appends the answer to
  results/td_heatmap_live.csv. It never trades. The file is there so a
  later version can test whether these levels help, on data we saved
  ourselves (their history only goes back 30 days).

Your key
  Put TRADINGDIGITS_API_KEY=... in the .env file. The key is sent in the
  X-API-Key header only, never in a URL, and never printed or logged.
  No key: this file does nothing and says so once.

Note: their heatmap is a model estimate, not real orders.

Run once by hand:   python td_heatmap.py
"""

import csv
import os
import time
from datetime import datetime, timezone

import requests

import config

URL = "https://www.tradingdigits.io/api/v1/liquidation-heatmap/levels"
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
PERIODS = ["24h", "7d", "30d"]
EVERY_SECONDS = 3600
FILE = os.path.join(config.RESULTS_DIR, "td_heatmap_live.csv")
STATE = os.path.join(config.RESULTS_DIR, "td_heatmap_state.json")
COLUMNS = ["fetched", "coin", "period", "price_low", "price_high", "side", "value_usd"]
TOP_N = 25          # keep the 25 biggest levels per coin and view


def has_key():
    return config.has_key("TRADINGDIGITS_API_KEY")


def fetch(coin, period, tries=3):
    """One request. Returns the list of levels, or raises with a plain message."""
    headers = {"X-API-Key": config.env("TRADINGDIGITS_API_KEY")}
    for attempt in range(tries):
        r = requests.get(URL, params={"symbol": coin, "period": period},
                         headers=headers, timeout=20)
        if r.status_code == 429:                       # too many requests: wait as told
            wait = float(r.headers.get("Retry-After", "30") or 30)
            time.sleep(min(wait, 120))
            continue
        if r.status_code in (401, 403):
            raise RuntimeError("tradingdigits refused the key (check TRADINGDIGITS_API_KEY in .env)")
        if r.status_code != 200:
            raise RuntimeError("tradingdigits answered HTTP %d" % r.status_code)
        body = r.json()
        return body.get("data") or []
    raise RuntimeError("tradingdigits kept saying 'too many requests'")


def _state():
    import json
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _save_state(s):
    import json
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(s, f, indent=1)


def run(say=print, force=False):
    """Fetch every coin and view if an hour has passed. Safe to call often."""
    s = _state()
    if not has_key():
        s.update(status="no key", note="Add TRADINGDIGITS_API_KEY to .env to turn this on.")
        _save_state(s)
        return s
    last = s.get("last_ok_ts", 0)
    if not force and time.time() - last < EVERY_SECONDS:
        return s
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    rows, errors = [], []
    for coin in COINS:
        for period in PERIODS:
            try:
                levels = fetch(coin, period)
            except Exception as e:                      # message never contains the key
                errors.append("%s %s: %s" % (coin, period, e))
                continue
            levels = sorted(levels, key=lambda x: -float(x.get("value_usd") or 0))[:TOP_N]
            for lv in levels:
                rows.append([now, coin, period, lv.get("price_low"), lv.get("price_high"),
                             lv.get("side"), lv.get("value_usd")])
    if rows:
        new = not os.path.exists(FILE)
        os.makedirs(config.RESULTS_DIR, exist_ok=True)
        with open(FILE, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(COLUMNS)
            w.writerows(rows)
    s.update(status="ok" if not errors else ("partly failed" if rows else "failed"),
             last_try=now, errors=errors[:5], rows_last=len(rows))
    if rows:
        s["last_ok_ts"] = time.time()
        s["last_ok"] = now
    _save_state(s)
    say("tradingdigits heatmap: %d levels saved%s" % (len(rows), ", %d errors" % len(errors) if errors else ""))
    return s


def latest(coin, period="24h", price=None, n=3):
    """The biggest saved levels from the last fetch, nearest to price first."""
    if not os.path.exists(FILE):
        return []
    try:
        import pandas as pd
        df = pd.read_csv(FILE)
    except Exception:
        return []
    df = df[(df.coin == coin) & (df.period == period)]
    if df.empty:
        return []
    df = df[df.fetched == df.fetched.max()].copy()
    df["mid"] = (df.price_low + df.price_high) / 2
    if price:
        df["dist"] = (df.mid - price).abs()
        df = df.sort_values("dist")
    else:
        df = df.sort_values("value_usd", ascending=False)
    return df.head(n)[["side", "price_low", "price_high", "value_usd"]].to_dict("records")


if __name__ == "__main__":
    st = run(force=True)
    print("status:", st.get("status"), "-", st.get("note", ""))
    for e in st.get("errors", []):
        print("  ", e)
