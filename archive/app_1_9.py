"""
app.py  -  Doom Bot's live dashboard.

    python app.py

Opens http://127.0.0.1:8050 in your browser. From there you can:
  - watch the live BTC price and candle chart (Lighter, with Binance as backup)
  - start / stop PAPER trading (fake money, live prices, no API key, no orders)
  - run the full test, run today's learning step, change position sizing
  - see positions, PnL, equity curve, trades, strategy, market regime,
    what the bot learned each day, and a live log

Only your own computer can open it (it listens on 127.0.0.1).
On a cloud server (Doom Bot 1.5) run python service.py instead: it listens on
the address in DOOM_HOST / PORT and asks for the password in
DOOM_DASHBOARD_PASSWORD before showing anything. See DEPLOY.md.
Close it with Ctrl+C in this window.
"""
import base64
import collections
import hmac
import csv
import json
import re
import os
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
import requests

import config
import data

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
OUT = config.RESULTS_DIR
BINANCE_FAPI = "https://fapi.binance.com"
HOST = os.environ.get("DOOM_HOST", "127.0.0.1")              # 0.0.0.0 on a cloud server
PASSWORD = os.environ.get("DOOM_DASHBOARD_PASSWORD", "")     # required when not 127.0.0.1


# ---------------------------------------------------------------
# Live log: everything printed also goes to a list the page shows
# ---------------------------------------------------------------
LOG = collections.deque(maxlen=300)


class Tee:
    def __init__(self, stream):
        self.stream = stream
        self.line = ""

    def write(self, text):
        try:
            self.stream.write(text)
        except Exception:
            pass
        self.line += text
        while "\n" in self.line:
            one, self.line = self.line.split("\n", 1)
            if one.strip():
                LOG.append(f"{time.strftime('%H:%M:%S')}  {one}")

    def flush(self):
        try:
            self.stream.flush()
        except Exception:
            pass


# ---------------------------------------------------------------
# Small time-limited cache, so many browser polls = few API calls
# ---------------------------------------------------------------
_cache = {}
_cache_lock = threading.Lock()


_refreshing = set()


def cached(key, seconds, make):
    """
    1.8: "answer now, refresh behind". Once a value exists, a request never
    waits for the internet again: an old value is returned at once and a
    background thread fetches the new one. Only the very first request waits.
    """
    with _cache_lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < seconds:
            return hit[1]
        if hit and key not in _refreshing:
            _refreshing.add(key)

            def refresh():
                try:
                    v = make()
                    with _cache_lock:
                        _cache[key] = (time.time(), v)
                except Exception as e:
                    print(f"refresh of {key} failed, showing the last value: {e}")
                finally:
                    with _cache_lock:
                        _refreshing.discard(key)
            threading.Thread(target=refresh, daemon=True).start()
        if hit:
            return hit[1]
    value = make()
    with _cache_lock:
        _cache[key] = (time.time(), value)
    return value


# How fast the dashboard answers (shown at the bottom of the page)
SPEED = collections.defaultdict(lambda: collections.deque(maxlen=200))


def speed_view():
    out = {}
    for path, xs in list(SPEED.items()):
        v = sorted(xs)
        if v:
            out[path] = {"median_ms": round(v[len(v) // 2], 1), "worst_ms": round(v[-1], 1), "n": len(v)}
    return out


def market_id():
    """Lighter's number for BTC. None if Lighter can't be reached right now."""
    def make():
        try:
            return data.lighter_market_id(config.SYMBOL)
        except Exception as e:
            print("Lighter not reachable for market list:", e)
            return None
    mid = cached("market_id", 3600, make)
    if mid is None:
        with _cache_lock:
            _cache.pop("market_id", None)        # try again next time
    return mid


# ---------------------------------------------------------------
# Market data for the page (Lighter first, Binance as backup)
# ---------------------------------------------------------------
RES_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def candles(res="1m", count=300):
    """Recent candles as a list of dicts the chart understands (time in seconds)."""
    if res not in RES_SECONDS:
        raise ValueError("unknown resolution")
    count = max(20, min(int(count), 1000))

    def make():
        end = int(time.time() * 1000)
        start = end - count * RES_SECONDS[res] * 1000
        mid = market_id()
        if mid is not None:
            try:
                df = data.lighter_candles(mid, res, start, end)
                if len(df):
                    return "Lighter", df
            except Exception as e:
                print("Lighter candles failed, chart uses Binance for now:", e)
        r = requests.get(BINANCE_FAPI + "/fapi/v1/klines",
                         params={"symbol": config.BINANCE_SYMBOL, "interval": res,
                                 "limit": min(count, 1500)}, timeout=10)
        r.raise_for_status()
        rows = r.json()
        df = pd.DataFrame({"time": pd.to_datetime([k[0] for k in rows], unit="ms", utc=True),
                           "open": [float(k[1]) for k in rows], "high": [float(k[2]) for k in rows],
                           "low": [float(k[3]) for k in rows], "close": [float(k[4]) for k in rows],
                           "volume": [float(k[5]) for k in rows]})
        return "Binance", df

    source, df = cached(("candles", res, count), 15 if res == "1m" else 60, make)
    bars = [{"time": int(t.timestamp()), "open": float(o), "high": float(h),
             "low": float(l), "close": float(c)}
            for t, o, h, l, c in zip(df["time"], df["open"], df["high"], df["low"], df["close"])]
    return {"source": source, "res": res, "candles": bars}


def price():
    """Latest price for when the browser's live stream is blocked."""
    def make():
        mid = market_id()
        if mid is not None:
            try:
                b = data.lighter_get("/api/v1/orderBookOrders", market_id=mid, limit=1)
                bid, ask = float(b["bids"][0]["price"]), float(b["asks"][0]["price"])
                return {"price": (bid + ask) / 2, "source": "Lighter"}
            except Exception:
                pass
        r = requests.get(BINANCE_FAPI + "/fapi/v1/ticker/price",
                         params={"symbol": config.BINANCE_SYMBOL}, timeout=10)
        r.raise_for_status()
        return {"price": float(r.json()["price"]), "source": "Binance"}
    p = dict(cached("price", 2, make))
    p["time"] = int(time.time())
    return p


def regime():
    """
    Market regime in plain words, from 1h closes:
      trend      = price above / below its 200-day average
      momentum   = last 30 days up or down
      volatility = last 30 days vs the past year (calm / normal / wild)
    """
    def make():
        try:
            df = data.load(data.binance_path())[["time", "close"]]
        except Exception:
            return {"text": "unknown: run python run_all.py once to download history"}
        try:
            recent = candles("1h", 1000)["candles"]
            live = pd.DataFrame({"time": pd.to_datetime([c["time"] for c in recent], unit="s", utc=True),
                                 "close": [c["close"] for c in recent]})
            df = pd.concat([df, live]).drop_duplicates("time", keep="last").sort_values("time")
        except Exception:
            pass
        close = df["close"].reset_index(drop=True)
        if len(close) < 24 * 400:
            return {"text": "unknown: not enough history"}
        sma200 = close.tail(24 * 200).mean()
        mom = close.iloc[-1] / close.iloc[-24 * 30] - 1
        rets = np.log(close).diff()
        vol_now = rets.tail(720).std() * np.sqrt(24 * 365)
        vol_year = rets.rolling(720).std().tail(24 * 365).median() * np.sqrt(24 * 365)
        trend = "uptrend" if close.iloc[-1] > sma200 else "downtrend"
        ratio = vol_now / vol_year if vol_year else 1
        volword = "calm" if ratio < 0.8 else "wild" if ratio > 1.25 else "normal"
        return {"trend": trend, "momentum_30d_pct": round(mom * 100, 1),
                "volatility_pct": round(vol_now * 100), "volatility": volword,
                "sma200": round(float(sma200), 1),
                "data_until": str(df["time"].iloc[-1])[:16],
                "text": f"{trend}, {volword} volatility, 30-day move {mom * 100:+.1f}%"}
    return cached("regime", 600, make)


# ---------------------------------------------------------------
# The bot: paper trader thread + background jobs
# ---------------------------------------------------------------
class Bot:
    def __init__(self):
        self.lock = threading.Lock()
        self.trader = None
        self.thread = None
        self.stop_event = None
        self.forced = False
        self.mode = None            # "btc", "btc_unproven" or "forward"
        self.job = {"name": None, "running": False, "started": None, "finished": None,
                    "ok": None, "message": ""}

    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self, mode=None, force=False):
        """mode: "forward" (3-coin forward test), "btc_unproven" or "btc"."""
        mode = mode or ("btc_unproven" if force else "btc")
        if mode not in ("btc", "btc_unproven", "forward"):
            return False, "Unknown mode."
        with self.lock:
            if self.running():
                return False, "Paper trading is already running."
            if self.job["running"]:
                return False, f"Wait for '{self.job['name']}' to finish first."
            if mode == "forward":
                import forward_test
                trader = forward_test.ForwardTests(say=print)     # every track side by side
                started = "3-coin forward tests started: 1.2, 1.5 and the 1.7 funding/trendline tests at 1/2/3% (fake money, frozen rules)."
            else:
                import paper_trader
                trader = paper_trader.PaperTrader(force=(mode == "btc_unproven"))
                if trader.name is None:
                    return False, (trader.s.get("halted") or "No strategy passed the checks.") + \
                        " Pick an UNPROVEN mode to paper trade anyway, with fake money only."
                started = f"BTC paper trading started with {trader.name}."
            self.trader, self.mode = trader, mode
            self.forced = mode != "btc"
            self.stop_event = threading.Event()
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()
            return True, started

    def _run(self):
        try:
            self.trader.run(self.stop_event)
        except Exception:
            print("paper trader crashed:\n" + traceback.format_exc())

    def stop(self):
        with self.lock:
            if not self.running():
                return False, "Paper trading is not running."
            self.stop_event.set()
        self.thread.join(timeout=20)
        return True, "Paper trading stopped. Its state is saved; Start carries on from here."

    def run_job(self, name, func):
        with self.lock:
            if self.job["running"]:
                return False, f"'{self.job['name']}' is still running."
            if name == "Full test" and self.running():
                return False, "Stop paper trading first, then run the full test."
            self.job = {"name": name, "running": True, "started": time.strftime("%H:%M:%S"),
                        "finished": None, "ok": None, "message": "running..."}

        def work():
            try:
                msg = func()
                self.job.update(ok=True, message=msg or "done")
            except Exception as e:
                print(f"{name} failed:\n" + traceback.format_exc())
                self.job.update(ok=False, message=f"failed: {e}")
            self.job.update(running=False, finished=time.strftime("%H:%M:%S"))
            with _cache_lock:
                _cache.pop("regime", None)
        threading.Thread(target=work, daemon=True).start()
        return True, f"{name} started. Watch the log at the bottom."


BOT = Bot()


def job_full_test():
    import run_all
    s = run_all.pipeline(skip_tests=True)
    import research
    df = data.load(data.binance_path())
    result = research.run(df)
    research.apply_to_summary(result, df)
    import learner
    learner.after_monthly_retest()
    return result["message"] if result["best"] else s["candidate"]["message"]


def job_learn():
    import learner
    hist = data.full_history(market_id())
    state = learner.learn_daily(hist)
    if BOT.running() and BOT.mode != "forward":   # the forward test stays frozen
        BOT.trader.apply_plan()
    return state["log"][-1]["decision"]


# ---------------------------------------------------------------
# What the page shows (one call every few seconds)
# ---------------------------------------------------------------
def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def read_csv(path, last=None):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return rows[-last:] if last else rows


def thin(rows, keep=400):
    if len(rows) <= keep:
        return rows
    step = len(rows) / keep
    return [rows[int(i * step)] for i in range(keep)] + [rows[-1]]


def tested_at_size(summary, name, sizing):
    """The backtest row for this strategy at this exact position size, if run_all.py tested it."""
    lev = (summary or {}).get("leverage_table") or {}
    if lev.get("strategy") != name or sizing.get("sizing") != "risk":
        return None
    for r in lev.get("rows", []):
        m = re.match(r"risk ([\d.]+)% per trade, cap ([\d.]+)x", r.get("sizing", ""))
        if m and float(m.group(1)) == float(sizing["risk_pct"]) and \
                float(m.group(2)) == float(sizing["max_leverage"]):
            return {k: r.get(k) for k in ("net_return_pct", "max_drawdown_pct", "sharpe", "liquidations")}
    return None


def scalp_block():
    """Doom Bot 1.3 research results (scalp_research.py), if it has been run."""
    r = read_json(os.path.join(OUT, "scalp_research.json"))
    if not r:
        return None
    rows = [{"rule": rule, "coin": sym, "verdict": x["verdict"], "sharpe": x["stats"]["sharpe"],
             "return_pct": x["stats"]["net_return_pct"], "max_dd_pct": x["stats"]["max_drawdown_pct"],
             "double_cost_return_pct": x["double_cost_return_pct"], "windows_profitable": x["windows_profitable"],
             "trades_per_day": x["trades_per_day"], "avg_trade_bps": x["avg_trade_bps"]}
            for rule, by in r.get("results", {}).items() for sym, x in by.items()]
    return {"tested_at": r.get("tested_at"), "message": r.get("message"), "rows": rows,
            "monthly": [x["monthly"] for by in r.get("results", {}).values() for x in by.values() if x.get("monthly")]}


# ---------------------------------------------------------------
# Doom Bot 1.7: zones on the chart, agents, all paper tests
# ---------------------------------------------------------------
ZONE_COINS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT"}
ZONE_TF = {"4H": 240, "15m": 15}


def zone_frames(coin):
    """(1h candles for 40 days, 15m candles for 6 days), cached a minute."""
    def make():
        import agents
        hourly = agents.candles(coin, ZONE_COINS[coin], days=40)
        fine = None
        try:
            mid = data.lighter_market_id(coin)
            end = int(time.time() * 1000)
            fine = data.lighter_candles(mid, "15m", end - 6 * 86_400_000, end)
            fine = fine[fine["time"] + pd.Timedelta(minutes=15) <= pd.Timestamp.now(tz="UTC")].reset_index(drop=True)
        except Exception as e:
            print(f"zones: no 15m candles for {coin} ({type(e).__name__})")
        return hourly, fine
    return cached(("zone_frames", coin), 60, make)


def zones_view(coin="BTC", tf="4H"):
    """What the chart's zone layer shows for one coin and timeframe."""
    import zone_store
    if coin not in ZONE_COINS or tf not in ZONE_TF:
        raise ValueError("unknown coin or timeframe")
    minutes = ZONE_TF[tf]
    hourly, fine = zone_frames(coin)
    store = zone_store.load()
    if minutes < 60 and (fine is None or len(fine) < 100):
        zl, bars_df, note = [], hourly, "No 15-minute candles from Lighter right now, so no 15m zones."
    else:
        zl = zone_store.for_chart(coin, hourly, minutes, fine)
        note = ""
        bars_df = fine if minutes < 60 else hourly.set_index("time").resample("4h").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
    bars = [{"time": int(t.timestamp()), "open": float(o), "high": float(h), "low": float(l), "close": float(c)}
            for t, o, h, l, c in zip(bars_df["time"], bars_df["open"], bars_df["high"], bars_df["low"], bars_df["close"])]
    log = [a for a in store["log"] if a.get("coin") in (coin, "*")][-15:][::-1]
    return {"coin": coin, "tf": tf, "zones_on": store["zones_on"], "zones": zl, "candles": bars[-400:],
            "note": note, "log": log}


def zones_action(body):
    """Your edits from the chart: add / edit / delete / on / off. Returns (ok, message)."""
    import zone_store
    act = body.get("action")
    coin = body.get("coin", "BTC")
    minutes = ZONE_TF.get(body.get("tf", "4H"), 240)
    if act in ("on", "off"):
        zone_store.set_on(act == "on")
        return True, f"Zones switched {act}. " + ("The bot uses zones again from now." if act == "on"
                                                   else "No new zone trades in the 'yours' tests until you switch it on.")
    if coin not in ZONE_COINS:
        return False, "unknown coin"
    if act == "add":
        ok, msg, _ = zone_store.add(coin, int(body.get("side", 1)), body["bottom"], body["top"], minutes)
        return ok, msg
    if act == "edit":
        return zone_store.edit(coin, str(body["id"]), body["bottom"], body["top"], body.get("side"), minutes)
    if act == "delete":
        return zone_store.delete(coin, str(body["id"]))
    return False, "unknown action"


def research_1_8_view():
    """1.8: the research table, the Monte Carlo and the 1.8 paper test, from saved files."""
    import forward_1_8
    rows = []
    prog = read_json(os.path.join(OUT, "research_1_8_progress.json"), {}) or {}
    for r in prog.values():
        if r and not r.get("skipped"):
            rows.append({"name": r["name"], "pass": r["pass"], "sharpe": r["oos"]["sharpe"],
                         "sharpe_2x": r["oos_2x"]["sharpe"], "windows": f"{r['windows_up']}/{r['windows']}",
                         "max_dd": r["oos"]["max_dd"], "per_month": r["oos"]["per_month"], "pm_40": r["pm_40"],
                         "lev": r["oos"].get("avg_gross"), "hold_sharpe": r["holdout"]["sharpe"],
                         "hold_pct": r["holdout"]["total"]})
    rows.sort(key=lambda r: (r["pass"], r["sharpe"]), reverse=True)
    return {"research": rows, "montecarlo": read_json(os.path.join(OUT, "montecarlo_1_8.json"), {}) or {},
            "paper": forward_1_8.summary()}


def _orderbook_view():
    try:
        import orderbook
        return orderbook.view()
    except Exception as e:
        return {"status": {"note": f"{type(e).__name__}: {e}"}, "latest": {}}


def _feeds_view():
    """One line per outside data feed, so a dead feed is easy to see."""
    rows = []
    try:
        import orderbook
        st = orderbook.status
        ok = st.get("ok", 0) > 0 and not st.get("note")
        rows.append({"feed": "Crypto.com order book (every minute)", "ok": ok if st.get("last") else None,
                     "last": st.get("last"), "note": st.get("note") or f"{st.get('ok', 0)} snapshots this session"})
    except Exception as e:
        rows.append({"feed": "Crypto.com order book", "ok": False, "note": str(e)[:150]})
    try:
        import coin_rank
        import panel
        v = coin_rank.view([c.replace("USDT", "") for c in panel.COINS])
        out = v.get("outside_top") or []
        ok, note = v["status"].get("ok"), v["status"].get("note")
        if ok is None and v.get("day"):        # not read in this session yet, but a saved reading exists
            age = (datetime.now(timezone.utc).date() - datetime.strptime(v["day"], "%Y-%m-%d").date()).days
            ok, note = age <= 2, ("" if age <= 2 else f"last saved reading is {age} days old")
        rows.append({"feed": "CoinGecko coin ranks (daily)", "ok": ok, "last": v.get("day"),
                     "note": note or (f"outside the top {v['top']}: {', '.join(out)}" if out
                                      else f"all our coins are in the top {v['top']}")})
    except Exception as e:
        rows.append({"feed": "CoinGecko coin ranks", "ok": False, "note": str(e)[:150]})
    rows.append({"feed": "CoinMarketCap token unlocks", "ok": None, "last": None,
                 "note": "not built in 1.9: I could not confirm the free API has unlock dates"})
    return rows


def research_1_9_view():
    """1.9: the pre-registered tests, the overfitting checks, Monte Carlo and the 1.9 paper test."""
    import forward_1_9
    rows = []
    prog = read_json(os.path.join(OUT, "research_1_9_progress.json"), {}) or {}
    for r in prog.values():
        if r and not r.get("skipped"):
            rows.append({"name": r["name"], "pass": r["pass"], "sharpe": r["oos"]["sharpe"],
                         "sharpe_2x": r["oos_2x"]["sharpe"], "windows": f"{r['windows_up']}/{r['windows']}",
                         "max_dd": r["oos"]["max_dd"], "vol": r.get("real_vol"), "pm_20": r.get("pm_20"),
                         "hold_sharpe": r["holdout"]["sharpe"], "hold_pct": r["holdout"]["total"]})
    rows.sort(key=lambda r: (r["pass"], r["sharpe"]), reverse=True)
    # final answer per test under the 4b rules (luck bar, DSR, PBO and the optional checks)
    try:
        import verdict_1_9
        final = verdict_1_9.compute() or {}
    except Exception as e:
        print(f"verdict_1_9 failed: {e}")
        final = {}
    for r in rows:
        v = final.get(r["name"]) or {}
        r["final"] = v.get("status")
        r["why"] = "; ".join(v.get("reasons") or [])
        if v.get("not_checked") and r["pass"]:
            r["why"] = (r["why"] + "; " if r["why"] else "") + "not checked yet: " + ", ".join(v["not_checked"])
    picks = read_json(os.path.join(OUT, "picks_1_9.json"), {}) or {}
    # 1.7 test of mix_funding at 2 % risk, shown next to the 1.9 test (it is not run twice)
    mf = None
    try:
        import forward_test
        if "1.7 funding 2%" in forward_test.TRACKS:
            s = forward_test.summary("1.7 funding 2%")
            if s:
                mf = {k: s.get(k) for k in ("label", "started", "days", "portfolio_pct", "trades", "max_dd_pct")}
    except Exception:
        pass
    return {"research": rows, "pbo": picks.get("pbo"), "luck_bar": picks.get("luck_bar"),
            "montecarlo": read_json(os.path.join(OUT, "montecarlo_1_9.json"), {}) or {},
            "ladder": read_json(os.path.join(OUT, "ladder_1_9.json"), {}) or {},
            "orderbook": _orderbook_view(),
            "feeds": _feeds_view(),
            "paper": forward_1_9.summary(), "mix_funding_2pct": mf}


def tests_view():
    """Every paper test in one list (polled once a minute): forward tracks and the zone test."""
    import forward_test
    import zone_forward
    out = {"forward": [], "zones": zone_forward.summary(), "zone_trades": zone_forward.recent_trades(20)}
    try:
        out["v18"] = research_1_8_view()
    except Exception as e:
        out["v18"] = {"error": str(e)}
    try:
        out["v19"] = research_1_9_view()
    except Exception as e:
        out["v19"] = {"error": str(e)}
    for track in forward_test.TRACKS:
        s = forward_test.summary(track)
        if s:
            out["forward"].append({k: s.get(k) for k in ("test", "label", "started", "days", "portfolio_pct",
                                                         "basket_pct", "trades", "win_pct", "sharpe", "max_dd_pct",
                                                         "sizing")})
        else:
            out["forward"].append({"test": track, "label": forward_test.TRACKS[track]["label"], "started": None})
    return out


def status():
    import paper_trader
    import learner
    summary = read_json(os.path.join(OUT, "summary.json"), {}) or {}
    import forward_test
    paper = read_json(paper_trader.STATE_FILE)
    running_forward = BOT.running() and BOT.mode == "forward"
    trader = BOT.trader if BOT.running() and not running_forward else None
    if trader:
        paper = dict(trader.s)
    plan = None
    if trader:
        plan = {"strategy": trader.name, "settings": trader.settings, "forced": BOT.forced,
                "sizing": trader.sizing, "tested": tested_at_size(summary, trader.name, trader.sizing)}

    pos = None
    if paper:
        eq = [r for r in read_csv(paper_trader.EQUITY_FILE, 1)]
        last_px = float(eq[-1]["price"]) if eq else None
        pos = {k: paper.get(k) for k in ("cash", "side", "units", "leverage", "entry_price",
                                         "entry_time", "stop", "tp", "trades", "wins",
                                         "funding", "strategy", "halted", "last_retune",
                                         "paused_until_day")}
        pos["last_price"] = last_px
        pos["start_equity"] = config.START_EQUITY

    equity = [{"time": int(pd.Timestamp(r["time"]).timestamp()), "value": float(r["equity"])}
              for r in thin(read_csv(paper_trader.EQUITY_FILE))]
    trades = read_csv(paper_trader.TRADES_FILE, 50)[::-1]

    table = []
    for name, r in (summary.get("strategies") or {}).items():
        s = r["out_of_sample"]
        table.append({"strategy": name, "verdict": r["verdict"], "sharpe": s["sharpe"],
                      "return_pct": s["net_return_pct"], "max_dd_pct": s["max_drawdown_pct"],
                      "trades": s["trades"], "win_pct": s["win_rate_pct"],
                      "failed": [k for k, ok in r.get("checks", {}).items() if not ok]})
    table.sort(key=lambda r: -r["sharpe"])
    learning = learner.load_state()

    return {
        "bot": f"{config.BOT_NAME} {config.VERSION}", "symbol": config.SYMBOL,
        "binance_symbol": config.BINANCE_SYMBOL, "market_id": market_id(),
        "running": BOT.running(), "mode": BOT.mode if BOT.running() else None,
        "plan": plan, "job": BOT.job,
        "forward": forward_test.dashboard_block(BOT.trader if running_forward else None),
        "forward15": forward_test.dashboard_block(BOT.trader if running_forward else None, track="1.5"),
        "sizing": paper_trader.user_sizing(), "limits": paper_trader.SETTING_LIMITS,
        "position": pos, "equity": equity, "trades": trades,
        "test": {"message": (summary.get("candidate") or {}).get("message"),
                 "tested_at": (summary.get("candidate") or {}).get("tested_at"),
                 "data": f"{summary.get('source', '')} {summary.get('from', '')} to {summary.get('to', '')}",
                 "spot_sharpe": (summary.get("buy_and_hold") or {}).get("sharpe"),
                 "eth": (summary.get("eth_check") or {}).get("verdict"),
                 "table": table,
                 "mix": summary.get("doom_mix_parts"),
                 "research": summary.get("research"),
                 "scalp": scalp_block()},
        "learning": {"champion": learning.get("champion"), "challenger": learning.get("challenger"),
                     "last_run": learning.get("last_run"),
                     "log": learning.get("log", [])[-20:][::-1]},
        "log": list(LOG)[-80:],
    }


# ---------------------------------------------------------------
# Web server
# ---------------------------------------------------------------
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/app.css": ("app.css", "text/css; charset=utf-8"),
          # TradingView Lightweight Charts 4.1.3 (Apache 2.0), bundled so the
          # chart works even when a CDN is blocked
          "/lightweight-charts.js": ("lightweight-charts.js", "text/javascript; charset=utf-8"),
          "/v17.js": ("v17.js", "text/javascript; charset=utf-8")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):          # keep the console quiet
        pass

    def send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):   # the browser left before the answer
            pass

    def allowed(self):
        """
        On your laptop (no password set) everything is allowed.
        On a server, the browser asks for the password once (any user name).
        """
        if not PASSWORD:
            return True
        head = self.headers.get("Authorization") or ""
        if head.startswith("Basic "):
            try:
                given = base64.b64decode(head[6:]).decode("utf-8", "replace").split(":", 1)[-1]
            except Exception:
                given = ""
            if hmac.compare_digest(given.encode(), PASSWORD.encode()):
                return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Doom Bot", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def stream(self):
        """
        1.8: one open connection that pushes the bot's state the moment it changes
        (Server-Sent Events). The page no longer asks every few seconds.
        """
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        last = {}
        beat = 0
        try:
            while True:
                t0 = time.perf_counter()
                parts = {"status": lambda: cached("status", 1, status),
                         "tests": lambda: cached("tests_view", 30, tests_view),
                         "speed": speed_view}
                for name, make in parts.items():
                    if name == "tests" and beat % 10:
                        continue                       # tests change slowly: look every 10 s
                    raw = json.dumps(make(), default=str)
                    if last.get(name) != raw:
                        last[name] = raw
                        self.wfile.write(f"event: {name}\ndata: {raw}\n\n".encode())
                if beat % 15 == 0:
                    self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
                SPEED["stream tick"].append((time.perf_counter() - t0) * 1000)
                beat += 1
                time.sleep(1)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return                                     # the page was closed

    def do_GET(self):
        t0 = time.perf_counter()
        try:
            return self._get()
        finally:
            path = urlparse(self.path).path
            if path.startswith("/api/") and path != "/api/stream":
                SPEED[path].append((time.perf_counter() - t0) * 1000)

    def _get(self):
        url = urlparse(self.path)
        if url.path == "/healthz":                 # for the host's "is it alive?" check; shows nothing
            return self.send(200, {"ok": True})
        if not self.allowed():
            return
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if url.path in STATIC:
                name, ctype = STATIC[url.path]
                with open(os.path.join(WEB, name), "rb") as f:
                    return self.send(200, f.read(), ctype)
            if url.path == "/api/stream":
                return self.stream()
            if url.path == "/api/status":
                return self.send(200, cached("status", 1, status))
            if url.path == "/api/speed":
                return self.send(200, speed_view())
            if url.path == "/api/candles":
                return self.send(200, candles(q.get("res", "1m"), q.get("count", 300)))
            if url.path == "/api/price":
                return self.send(200, price())
            if url.path == "/api/regime":
                return self.send(200, regime())
            if url.path == "/api/zones":
                return self.send(200, zones_view(q.get("coin", "BTC"), q.get("tf", "4H")))
            if url.path == "/api/agents":
                import agents
                return self.send(200, agents.dashboard_block())
            if url.path == "/api/tests":
                return self.send(200, cached("tests_view", 30, tests_view))
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(502, {"error": str(e)})

    def do_POST(self):
        # Only our own page sends this header; other websites can't, so they
        # can't press our buttons from your browser.
        if not self.allowed():
            return
        if self.headers.get("X-Doom-Bot") != "1":
            return self.send(403, {"ok": False, "message": "forbidden"})
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return self.send(400, {"ok": False, "message": "bad request"})
        path = urlparse(self.path).path
        try:
            if path == "/api/start":
                ok, msg = BOT.start(mode=body.get("mode"), force=bool(body.get("force")))
            elif path == "/api/stop":
                ok, msg = BOT.stop()
            elif path == "/api/run_tests":
                ok, msg = BOT.run_job("Full test", job_full_test)
            elif path == "/api/learn":
                ok, msg = BOT.run_job("Daily learning", job_learn)
            elif path == "/api/zones":
                ok, msg = zones_action(body)
                with _cache_lock:
                    _cache.pop("tests_view", None)
            elif path == "/api/settings":
                import paper_trader
                ok, msg = paper_trader.save_user_sizing(body)
                if ok and BOT.running() and BOT.mode == "forward":
                    msg = "Saved for the BTC modes. The forward test keeps its frozen 1% risk and 5x cap."
                elif ok and BOT.running():
                    BOT.trader.sizing = paper_trader.user_sizing()
                    msg = "Saved. Used from the next trade on."
                elif ok:
                    msg = "Saved."
            else:
                return self.send(404, {"ok": False, "message": "not found"})
        except Exception as e:
            print("button failed:\n" + traceback.format_exc())
            ok, msg = False, f"error: {e}"
        print(f"[button] {path}: {msg}")
        return self.send(200, {"ok": ok, "message": msg})


def serve(port=None, open_browser=True, host=None):
    port = int(port or os.environ.get("PORT") or config.APP_PORT)
    host = host or HOST
    if host not in ("127.0.0.1", "localhost") and not PASSWORD:
        raise SystemExit("Refusing to open the dashboard to the internet without a password. "
                         "Set DOOM_DASHBOARD_PASSWORD first (see DEPLOY.md).")
    if not isinstance(sys.stdout, Tee):       # copy everything printed to the page's log
        sys.stdout, sys.stderr = Tee(sys.stdout), Tee(sys.stderr)
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    import side_jobs                          # 1.7: agents every 15 min, zone test + heatmap hourly
    side_jobs.start_background(say=print)
    import orderbook                          # 1.9: Crypto.com order book every minute (public data, no key)
    orderbook.start_background(say=print)

    def warm():                               # 1.8: fill the cache before the first page load
        for key, secs, make in (("status", 1, status), ("tests_view", 30, tests_view)):
            try:
                cached(key, secs, make)
            except Exception as e:
                print(f"warm-up of {key} failed: {e}")
        for res in ("1m", "1h"):
            try:
                candles(res, 400)
            except Exception:
                pass
    threading.Thread(target=warm, daemon=True).start()
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
    print(f"{config.BOT_NAME} {config.VERSION} dashboard: {url}  (Ctrl+C to quit)")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    return server


if __name__ == "__main__":
    srv = serve(open_browser="--no-browser" not in sys.argv)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Dashboard stopped (you pressed Ctrl+C or closed the window). Run python app.py to start it again.")
        if BOT.running():
            BOT.stop()
        srv.server_close()
