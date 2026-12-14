"""
coin_rank.py  -  Doom Bot 1.9: keep the paper tests to coins that are still big today.

Why: the backtest uses 20 coins that are big NOW, which flatters it (coins that
faded away are missing). Going forward we can do better: once a day, read each
coin's market-cap rank from CoinGecko's free public data, and if one of our
coins falls out of the top 100, the paper tests stop holding it from that day.

    python coin_rank.py      read today's ranks and print ours

Saved to results/coin_rank/rank_<YYYY-MM-DD>.json (one small file a day).
app.py reads them once a day while it runs.

Optional: CoinGecko works without a key. If it ever starts refusing, a free
"demo" key from coingecko.com goes in .env as COINGECKO_API_KEY=... (it is
sent only to CoinGecko, never logged).

Only affects the paper tests, from the first day a rank was saved. It never
changes a backtest, a pass or the luck count. Nothing here sends an order.
"""
import glob
import json
import os
from datetime import datetime, timezone

import requests

import config

URL = "https://api.coingecko.com/api/v3/coins/markets"
FOLDER = os.path.join(config.RESULTS_DIR, "coin_rank")
TOP = 100            # a coin ranked worse than this is not held (fixed before any data)

status = {"last": None, "ok": None, "note": "not read yet"}


def parse(answer):
    """CoinGecko /coins/markets list -> {"BTC": 1, ...}. Many tokens share a symbol;
    the best-ranked one keeps it (the real BTC, not a copy-cat)."""
    out = {}
    for c in answer or []:
        try:
            sym, rank = str(c["symbol"]).upper(), int(c["market_cap_rank"])
        except (KeyError, TypeError, ValueError):
            continue
        if sym not in out or rank < out[sym]:
            out[sym] = rank
    return out


def fetch(pages=2):
    """The top 500 coins by market cap (2 pages of 250), as {symbol: rank}."""
    headers = {}
    key = config.env("COINGECKO_API_KEY") if hasattr(config, "env") else None
    if key:
        headers["x-cg-demo-api-key"] = key
    ranks = {}
    for page in range(1, pages + 1):
        r = requests.get(URL, timeout=20, headers=headers,
                         params={"vs_currency": "usd", "order": "market_cap_desc", "per_page": 250, "page": page})
        r.raise_for_status()
        for s, k in parse(r.json()).items():
            ranks[s] = min(k, ranks.get(s, k))
    return ranks


def run(say=print):
    """Read and save today's ranks (once a day is enough)."""
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    path = os.path.join(FOLDER, f"rank_{day}.json")
    if os.path.exists(path):
        status.update(last=day, ok=True, note="")
        return load_day(path)
    try:
        ranks = fetch()
    except Exception as e:
        status.update(last=day, ok=False, note=f"{type(e).__name__}: {e}"[:200])
        say(f"coin ranks: could not read CoinGecko ({type(e).__name__})")
        return None
    os.makedirs(FOLDER, exist_ok=True)
    with open(path, "w") as f:
        json.dump(ranks, f)
    status.update(last=day, ok=True, note="")
    return ranks


def load_day(path):
    with open(path) as f:
        return json.load(f)


def history():
    """{date (UTC midnight Timestamp): {symbol: rank}} for every saved day."""
    import pandas as pd
    out = {}
    for p in sorted(glob.glob(os.path.join(FOLDER, "rank_*.json"))):
        try:
            out[pd.Timestamp(os.path.basename(p)[5:15], tz="UTC")] = load_day(p)
        except Exception:
            continue
    return out


def rank_filter(w, hist, top=TOP):
    """w: daily positions (columns like 'BTCUSDT'). On each day that has saved ranks,
    a coin ranked worse than `top` (or missing from the top 500) is not held.
    A day with no reading uses the last reading before it (a laptop that was off).
    Days before the first reading are left as they are. Returns (positions, coins dropped)."""
    if not hist:
        return w, []
    out = w.copy()
    dropped = set()
    days = sorted(hist)
    for day in out.index:
        before = [d for d in days if d <= day]
        if not before:
            continue                               # before the first reading: unchanged
        ranks = hist[before[-1]]
        for col in out.columns:
            sym = col.replace("USDT", "")
            if ranks.get(sym, 10**6) > top and out.at[day, col] != 0:
                out.at[day, col] = 0.0
                dropped.add(sym)
    return out, sorted(dropped)


def view(coins=None):
    """For the dashboard: status, and our coins with their latest rank."""
    files = sorted(glob.glob(os.path.join(FOLDER, "rank_*.json")))   # only the newest file is read (fast)
    latest, day = {}, None
    if files:
        try:
            latest, day = load_day(files[-1]), os.path.basename(files[-1])[5:15]
        except Exception:
            pass
    mine = {c: latest.get(c) for c in (coins or [])}
    return {"status": dict(status), "day": day,
            "ranks": mine, "outside_top": [c for c, r in mine.items() if r is None or r > TOP], "top": TOP}


if __name__ == "__main__":
    r = run()
    if r:
        import panel
        for c in panel.COINS:
            s = c.replace("USDT", "")
            print(f"{s:6s} rank {r.get(s, 'not in top 500')}")
    else:
        print("Could not read CoinGecko:", status["note"])
