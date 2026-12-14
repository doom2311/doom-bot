"""
orderbook.py  -  Doom Bot 1.9: record the order book from today, so we have our own history.

Why: free order-book HISTORY does not exist, so an order-book idea cannot be
backtested. The only honest way is to start recording now and judge it on
paper later (weeks to months).

Where from: Crypto.com Exchange's free public market data (no key, no account).
This is Crypto.com's order book, NOT Lighter's, where the bot would trade.
The two usually lean the same way, because the same big traders arbitrage
between exchanges, but that is an assumption to check, not a fact.

What is saved, about once a minute, for BTC, ETH and SOL perpetuals
(results/orderbook/<COIN>_<YYYY-MM>.csv, one line per minute):
    mid        middle of best bid and best ask
    spread_bps best ask minus best bid, in basis points (0.01 %)
    lean       (bids - asks) / (bids + asks), in dollars, within 0.5 % of mid
               (or within the 50 levels Crypto.com sends, if those end sooner).
               +1 = only buyers waiting, -1 = only sellers waiting, 0 = even.
    lean5      the same on the top 5 price levels only
    bid_usd, ask_usd   the dollars on each side within 0.5 % of mid
    flow       (bought - sold) / (bought + sold) over the last 5 minutes of trades
    buy_usd, sell_usd  the dollars behind that

    python orderbook.py            record every minute until you press Ctrl+C
    python orderbook.py --once     take one snapshot and print it
    (app.py also records while it runs; the page need not be open)

Nothing here sends an order or uses a key. Reading a public order book is all it does.
"""
import csv
import os
import sys
import threading
import time
from datetime import datetime, timezone

import requests

import config

BASE = "https://api.crypto.com/exchange/v1/public/"
COINS = {"BTC": "BTCUSD-PERP", "ETH": "ETHUSD-PERP", "SOL": "SOLUSD-PERP"}
FOLDER = os.path.join(config.RESULTS_DIR, "orderbook")
EVERY = 60            # seconds between snapshots
BAND = 0.005          # depth counted within 0.5 % of the mid price
FLOW_SECONDS = 300    # trade flow over the last 5 minutes
FIELDS = ["time", "coin", "mid", "spread_bps", "lean", "lean5", "bid_usd", "ask_usd", "flow", "buy_usd", "sell_usd"]

status = {"running": False, "last": None, "ok": 0, "failed": 0, "note": ""}
latest = {}           # coin -> last snapshot (for the dashboard)
_thread = None


# ---------------------------------------------------------------
# Reading Crypto.com's answers (kept separate so the tests can check them without internet)
# ---------------------------------------------------------------
def _levels(rows):
    """[[price, qty, ...], ...] or [{"price":..,"qty":..}, ...] -> [(price, qty), ...]"""
    out = []
    for r in rows or []:
        if isinstance(r, dict):
            p, q = r.get("price", r.get("p")), r.get("qty", r.get("q", r.get("quantity")))
        else:
            p, q = r[0], r[1]
        try:
            out.append((float(p), float(q)))
        except (TypeError, ValueError):
            continue
    return out


def parse_book(answer):
    """Crypto.com get-book answer -> (bids, asks), each [(price, qty)], best first."""
    data = (answer.get("result") or {}).get("data") or []
    if isinstance(data, dict):
        data = [data]
    if not data:
        return [], []
    bids = sorted(_levels(data[0].get("bids")), key=lambda x: -x[0])
    asks = sorted(_levels(data[0].get("asks")), key=lambda x: x[0])
    return bids, asks


def parse_trades(answer):
    """Crypto.com get-trades answer -> [(time in ms, price, qty, side 'BUY'/'SELL')]"""
    out = []
    for t in (answer.get("result") or {}).get("data") or []:
        try:
            side = str(t.get("s", t.get("side", ""))).upper()
            out.append((int(t.get("t", t.get("trade_timestamp"))), float(t.get("p", t.get("price"))),
                        float(t.get("q", t.get("quantity"))), side))
        except (TypeError, ValueError):
            continue
    return out


def features(bids, asks, trades, now_ms):
    """One snapshot's numbers (see the top of this file). None if the book is empty."""
    if not bids or not asks:
        return None
    best_bid, best_ask = bids[0][0], asks[0][0]
    mid = (best_bid + best_ask) / 2
    bid_usd = sum(p * q for p, q in bids if p >= mid * (1 - BAND))
    ask_usd = sum(p * q for p, q in asks if p <= mid * (1 + BAND))
    b5 = sum(p * q for p, q in bids[:5])
    a5 = sum(p * q for p, q in asks[:5])
    recent = [(p * q, s) for t, p, q, s in trades if now_ms - t <= FLOW_SECONDS * 1000]
    buy = sum(v for v, s in recent if s == "BUY")
    sell = sum(v for v, s in recent if s == "SELL")

    def ratio(a, b):
        return round((a - b) / (a + b), 4) if a + b > 0 else 0.0

    return {"mid": round(mid, 6), "spread_bps": round((best_ask - best_bid) / mid * 1e4, 3),
            "lean": ratio(bid_usd, ask_usd), "lean5": ratio(b5, a5),
            "bid_usd": round(bid_usd), "ask_usd": round(ask_usd),
            "flow": ratio(buy, sell), "buy_usd": round(buy), "sell_usd": round(sell)}


# ---------------------------------------------------------------
# Taking and saving snapshots
# ---------------------------------------------------------------
def _get(method, params):
    r = requests.get(BASE + method, params=params, timeout=10)
    r.raise_for_status()
    ans = r.json()
    if ans.get("code") not in (0, None):
        raise RuntimeError(f"Crypto.com answered code {ans.get('code')}")
    return ans


def snapshot(coin):
    inst = COINS[coin]
    bids, asks = parse_book(_get("get-book", {"instrument_name": inst, "depth": 50}))
    trades = parse_trades(_get("get-trades", {"instrument_name": inst, "count": 150}))
    now = datetime.now(timezone.utc)
    f = features(bids, asks, trades, int(now.timestamp() * 1000))
    if f is None:
        raise RuntimeError("empty order book")
    f["time"] = now.strftime("%Y-%m-%d %H:%M:%S")
    f["coin"] = coin
    return f


def save(row):
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, f"{row['coin']}_{row['time'][:7]}.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k) for k in FIELDS})


def record_once(say=print):
    for coin in COINS:
        try:
            row = snapshot(coin)
            save(row)
            latest[coin] = row
            status["ok"] += 1
            status["note"] = ""
        except Exception as e:
            status["failed"] += 1
            status["note"] = f"{coin}: {type(e).__name__}: {e}"[:200]
            if status["failed"] in (1, 10, 100) or status["failed"] % 1000 == 0:
                say(f"order book: {status['note']} (failed {status['failed']} times so far)")
    status["last"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def load(coin):
    """Every saved snapshot of one coin as a DataFrame indexed by UTC time (empty if none)."""
    import glob
    import pandas as pd
    files = sorted(glob.glob(os.path.join(FOLDER, f"{coin}_*.csv")))
    if not files:
        return pd.DataFrame(columns=FIELDS[2:])
    df = pd.concat([pd.read_csv(f, on_bad_lines="skip") for f in files], ignore_index=True)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.drop_duplicates("time").set_index("time").sort_index()


def view():
    """What the dashboard shows: the last snapshot per coin and whether recording works."""
    return {"status": dict(status), "latest": latest,
            "source": "Crypto.com perpetuals (not Lighter)"}


def start_background(say=print):
    """Record every minute in a thread of its own (the dashboard calls this)."""
    global _thread
    if _thread and _thread.is_alive():
        return _thread

    def loop():
        status["running"] = True
        while True:
            t0 = time.time()
            record_once(say)
            time.sleep(max(5, EVERY - (time.time() - t0)))

    _thread = threading.Thread(target=loop, name="doom-orderbook", daemon=True)
    _thread.start()
    return _thread


if __name__ == "__main__":
    if "--once" in sys.argv:
        record_once()
        for c, row in latest.items():
            print(c, row)
        if status["note"]:
            print("Problem:", status["note"])
    else:
        print("Recording Crypto.com order books every minute into results/orderbook (Ctrl+C to stop).")
        try:
            while True:
                t0 = time.time()
                record_once()
                print(status["last"], {c: (r["lean"], r["flow"]) for c, r in latest.items()})
                time.sleep(max(5, EVERY - (time.time() - t0)))
        except KeyboardInterrupt:
            pass
