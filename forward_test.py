"""
forward_test.py  -  the FORWARD TESTS (Doom Bot 1.2, 1.5 and 1.7), side by side.

Eight tests run together, each with its own fake money and its own folder:
  1.2  results/forward/      doom_mix_news, exit by its own rules (frozen 12 Dec 2026)
  1.5  results/forward_1_5/  the only setting that passed in 1.4: the same mix,
                             no time cap, fund guard off, and profit booked at 2R
                             (close about a third when the price is 2x the stop
                             distance in our favour; the stop never moves)
  1.7  results/forward_1_7_*/  the two 1.6 passes, mix_funding and smc_trendline,
                             each at 1 %, 2 % and 3 % risk (5x cap, as tested in 1.6)
1.2 and 1.5 use 1 % risk per trade and a 5x cap on each coin. 1.2 is not changed in
any way, so its record stays comparable. The text below describes 1.2; 1.5 is
the same machine with the booking rule added.

The 1.1 research found a 3-coin portfolio (BTC, ETH, SOL) that came close
to passing on history (Sharpe 0.72, needs 0.8). History can fool us, so
instead of tuning it again we now run it, FROZEN, on live Lighter prices
with FAKE money and see what it does on days nobody has seen yet.

    python forward_test.py             # both tests live (or "3-coin forward test" in the dashboard)
    python forward_test.py --catch-up  # only replay the hours both tests missed while the
                                       # laptop was off, then stop (run it once a day).
                                       # A test that has never run starts now.

CATCH-UP (1.4): the rules only act on CLOSED 1-hour candles, so a test that was
switched off can be replayed later exactly as it would have run. On every start
it fetches the candles it missed, replays them hour by hour with the frozen
rules, then carries on live. Stops, targets and liquidation inside each hour
are checked on Lighter's 1-minute candles where Lighter has them; otherwise on
the 1-hour candle with the WORST order (the losing extreme first). Fills use
the candle price plus the normal spread and slippage, since the old order book
is gone. Replayed trades are marked "caught up" in the log and on the dashboard.
It is still a fair forward test: the rules were frozen before these hours happened.

What is frozen (the exact rules the 1.1 research tested, nothing tuned):
  - strategy     : doom_mix_news
  - each coin    : one third of the money, risks 1 % per trade, leverage cap 5x
  - settings     : picked once from the last year of history, the same way each
                   backtest window picked them, then kept for 90 days. After 90
                   days it re-picks and splits the money equally again, exactly
                   like the backtest's 90-day windows. No daily learning, no
                   monthly re-tune, no changes from the dashboard.

What it saves in results/forward/:
  trades.csv           every closed trade, with the coin
  portfolio.csv        every minute: each coin's equity, the total, and what
                       the same money would be worth if you had simply bought
                       the 3 coins at the start and held them
  BTC_state.json etc.  each coin's open position (so Start carries on)
  meta.json            start time and starting prices

It NEVER sends an order and needs NO API key.
"""
import json
import os
import sys
import threading
import time
from datetime import datetime, timezone

import numpy as np
import pandas as pd

import config
import data
import paper_trader
from paper_trader import PaperTrader, append_csv, today
from strategies import STRATEGIES
from walkforward import latest_pick

STRATEGY = "doom_mix_news"            # the 1.2 test (kept for older code that reads it)

# Doom Bot 1.5: the setting that passed in 1.4 (3-coin doom_mix, no cap, book at 2R,
# guard off). Same signal and settings list as doom_mix_news, every trade with a
# 3 ATR stop, no trailing stop, and profit booked at 2R.
# It is NOT added to the main strategy list, so the monthly re-test and run_all.py
# don't start testing it (and the count of settings tried stays honest).
BOOK2R = "doom_mix_book2r"


def _book2r():
    import intraday
    return (STRATEGIES["doom_mix_news"][0],
            intraday.variant_grid("doom_mix", "book at 2R", "guard off", "no cap"))


def _smc(kind, name):
    import smc
    return lambda: getattr(smc, kind)[name]


# 1.7: the two 1.6 setups that passed (not in the main list, same reason as above)
FORWARD_ONLY = {BOOK2R: _book2r,
                "mix_funding": _smc("CONFLUENCE", "mix_funding"),
                "smc_trendline": _smc("IDEAS", "smc_trendline")}


def strategy_entry(name):
    """(signal function, settings list) for a forward-test strategy."""
    return FORWARD_ONLY[name]() if name in FORWARD_ONLY else STRATEGIES[name]

TRACKS = {
    "1.2": {"folder": "forward", "strategy": STRATEGY,
            "label": "Doom Bot 1.2 (frozen doom_mix_news)"},
    "1.5": {"folder": "forward_1_5", "strategy": BOOK2R,
            "label": "Doom Bot 1.5 (book at 2R, no time cap)"},
}
# Doom Bot 1.7: the two setups that passed in 1.6, each at 1, 2 and 3 % risk per
# trade (cap 5x, exactly as they were tested). Same machine, own money and folder.
for _name, _short in (("mix_funding", "funding"), ("smc_trendline", "trendline")):
    for _risk in (1, 2, 3):
        TRACKS[f"1.7 {_short} {_risk}%"] = {
            "folder": f"forward_1_7_{_short}_{_risk}", "strategy": _name, "risk_pct": float(_risk),
            "label": f"Doom Bot 1.7 {_name}, {_risk}% risk"}
COINS = [("BTC", "BTCUSDT"), ("ETH", "ETHUSDT"), ("SOL", "SOLUSDT")]
SLEEVE_SIZING = {"sizing": "risk", "risk_pct": 1.0, "max_leverage": 5.0,
                 "vol_target_pct": config.VOL_TARGET_PCT,
                 "max_daily_loss_pct": config.MAX_DAILY_LOSS_PCT}


def track_sizing(track):
    """The frozen sizing of one test (1.2 and 1.5: 1 % risk, cap 5x)."""
    out = dict(SLEEVE_SIZING)
    out["risk_pct"] = TRACKS[track].get("risk_pct", out["risk_pct"])
    return out


REPICK_DAYS = config.TEST_DAYS          # 90, same as the backtest windows
MIN_DAYS_FOR_STATS = 7                  # Sharpe and drawdown need at least a week
DAYS_NEEDED = 30                        # before anyone should read much into it
MIN_MINUTES_PER_HOUR = 50               # use 1-minute candles for an hour only if nearly all are there
HOUR = pd.Timedelta(hours=1)

def paths(track="1.2"):
    """(folder, meta.json, trades.csv, portfolio.csv) of one test."""
    fwd = os.path.join(paper_trader.OUT, TRACKS[track]["folder"])
    return (fwd, os.path.join(fwd, "meta.json"), os.path.join(fwd, "trades.csv"),
            os.path.join(fwd, "portfolio.csv"))


FWD, META_FILE, TRADES_FILE, PORTFOLIO_FILE = paths("1.2")


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


# ---------------------------------------------------------------
# One coin
# ---------------------------------------------------------------
_SHARED = {}
_SHARED_LOCK = threading.Lock()


def _shared(key, seconds, make):
    """One Lighter call serves every test on the same coin for a few seconds."""
    with _SHARED_LOCK:
        hit = _SHARED.get(key)
        if hit is not None and time.time() - hit[0] < seconds:
            return hit[1]
    value = make()
    with _SHARED_LOCK:
        _SHARED[key] = (time.time(), value)
    return value


class SleeveTrader(PaperTrader):
    """The normal paper trader, for one coin, with the plan frozen."""
    live_guard = False      # frozen 1.2 rules: the 1.4 fund guard is NOT added here,
                            # so the forward test keeps measuring the same thing

    def __init__(self, coin, binance_symbol, start_cash, say=print, track="1.2"):
        self.symbol, self.binance_symbol = coin, binance_symbol
        self.track, self.strategy = track, TRACKS[track]["strategy"]
        fwd, _, trades_file, _ = paths(track)
        self.state_file = os.path.join(fwd, f"{coin}_state.json")
        self.equity_file = os.path.join(fwd, f"{coin}_equity.csv")
        self.spread_file = os.path.join(fwd, f"{coin}_spreads.csv")
        self.trades_file = trades_file
        self.start_equity = start_cash
        self.say = say
        if not os.path.exists(data.binance_path(binance_symbol)):
            say(f"{coin}: downloading its Binance history first (one time only)...")
            data.download_binance(binance_symbol)
        self.replay_time, self.replay_px, self.replay_label = None, None, None
        super().__init__(force=True)

    # The plan never comes from summary.json or the learner: it is frozen here.
    def apply_plan(self):
        self.name, self.func = self.strategy, strategy_entry(self.strategy)[0]
        # 1.7.1: only rules that learn (doom_mix, mix_funding...) take the training rows;
        # plain rules like smc_trendline take just the candles and their settings.
        self.trained = getattr(self.func, "trained", False)
        self.sizing = track_sizing(self.track)
        self.s["strategy"] = self.strategy
        if not self.s.get("plan"):
            self.pick()
        self.settings = self.s["plan"]["settings"] or {}
        if self.s["plan"]["settings"] is None:
            self.s["halted"] = "no settings traded often enough last year; sitting out until the next re-pick"

    def pick(self, df=None, day=None):
        """Pick settings and freeze the year the weights are learned on.
        df/day are given during catch-up, so the pick only sees candles up to that hour."""
        df = self.closed_candles() if df is None else df
        b = len(df)
        a = max(0, b - int(config.TRAIN_DAYS * 24))
        if self.strategy in FORWARD_ONLY:          # lend it to latest_pick for this one pick
            STRATEGIES[self.strategy] = strategy_entry(self.strategy)
            try:
                settings = latest_pick(df, self.strategy)
            finally:
                STRATEGIES.pop(self.strategy, None)
        else:
            settings = latest_pick(df, self.strategy)
        bar = pd.Timedelta(hours=1)
        self.s["plan"] = {"settings": settings, "picked_at": day or today(),
                          "fit_from": df["time"].iloc[a].isoformat(),
                          "fit_to": (df["time"].iloc[b - 1] + bar).isoformat()}
        self.s["halted"] = None
        self.say(f"{self.track} {self.symbol}: settings picked for the next {REPICK_DAYS} days: {settings}")

    def repick_due(self, day=None):
        picked = pd.Timestamp(self.s["plan"]["picked_at"])
        return (pd.Timestamp(day or today()) - picked).days >= REPICK_DAYS

    def signal_now(self, df):
        """Signal for the newest candle, with weights learned only on the frozen year."""
        times = df["time"]
        fit_from = int(times.searchsorted(pd.Timestamp(self.s["plan"]["fit_from"])))
        fit_to = int(times.searchsorted(pd.Timestamp(self.s["plan"]["fit_to"])))
        n = len(df)
        sig = self.rule_signal(df, fit_from, fit_to, n - 1, n)
        return int(sig.iloc[-1])

    def rule_signal(self, df, fit_from, fit_to, pred_from, pred_to):
        """Call the frozen rule the same way the backtest does (walkforward.py)."""
        if self.trained:
            return self.func(df, fit_from, fit_to, pred_from, pred_to, **self.settings)
        return self.func(df, **self.settings)

    # No monthly re-tune and no daily learning in a forward test.
    def retune_due(self):
        return False

    def learn_if_due(self):
        pass

    def trade_extra(self):
        return {"coin": self.symbol, "source": self.replay_label or "live", "test": self.track}

    # ---------- catch-up: replay closed candles that were missed ----------
    def clock_iso(self):
        if self.replay_time is not None:
            return self.replay_time.isoformat(timespec="seconds")
        return super().clock_iso()

    def book(self):
        if self.replay_px is not None:         # no old order book: a flat book at the candle price
            return [(self.replay_px, 1e12)], [(self.replay_px, 1e12)]
        return _shared(("book", self.market_id), 5, super().book)

    def closed_candles(self):
        """Same as the paper trader, but shared by every test on this coin (8 tests, 3 coins)."""
        if self._hist is None:
            key = ("hist", self.market_id, int(time.time() // 3600))
            hit = _SHARED.get(key)
            if hit is not None and time.time() - hit[0] < 600:
                self._hist = hit[1]
                self._hist_last_ms = int(self._hist["time"].iloc[-1].timestamp() * 1000)
        df = super().closed_candles()
        _SHARED[("hist", self.market_id, int(time.time() // 3600))] = (time.time(), df)
        return df

    def fill_price(self, buy, units):
        if self.replay_px is not None:         # candle price, plus the usual spread and slippage
            cost = (config.HALF_SPREAD_BPS + config.SLIPPAGE_BPS) / 1e4
            px = self.replay_px
            return px * (1 + cost) if buy else px * (1 - cost), px
        return super().fill_price(buy, units)

    def _exit(self, reason, px, when):
        self.replay_time, self.replay_px = when, px
        self.close_position(reason)

    def replay_path(self, rows, worst_case):
        """
        Check liquidation, the daily loss limit, stop, target and trailing stop
        along one hour. rows: (time, open, high, low, close) for each minute, or
        the one hourly candle. worst_case=True: the losing extreme is assumed first.
        """
        s = self.s
        for t, o, h, l, c in rows:
            end = t + (HOUR if worst_case else pd.Timedelta(minutes=1))
            day = t.date().isoformat()
            if s["day"] != day:
                s["day"], s["day_start_equity"] = day, self.equity(o)
            if not s["side"]:
                continue
            side = s["side"]
            bad, good = (l, h) if side == 1 else (h, l)
            if s["paused_until_day"] and day < s["paused_until_day"]:
                continue
            # walk the candle in order: its open first, then the losing extreme
            done = False
            for px in (o, bad):
                if self.equity(px) < config.MAINTENANCE_MARGIN * s["units"] * px:
                    self._exit("liquidated", px, end)
                    s["halted"] = "account liquidated"
                    return
                if self.equity(px) < s["day_start_equity"] * (1 - self.sizing["max_daily_loss_pct"] / 100):
                    self._exit("daily_loss_limit", px, end)
                    s["paused_until_day"] = (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat()
                    done = True
                    break
                stop = s["stop"]
                if stop and side * (px - stop) <= 0:
                    s["blocked_signal"] = side
                    self._exit("stop_loss", px if px == o else stop, end)   # a gap fills at the open
                    done = True
                    break
            if done:
                continue
            tp, stop = s["tp"], s["stop"]
            if tp and side * (good - tp) >= 0:
                self._exit("take_profit", max(tp, o) if side == 1 else min(tp, o), end)
                continue
            elif s["trail"] and stop:
                s["stop"] = max(stop, good - s["stop_distance"]) if side == 1 \
                    else min(stop, good + s["stop_distance"])
            target = self.booking_target()       # 1.5: book profit at 2R, stop unchanged
            if target is not None and side * (good - target) >= 0:
                self.replay_time = end
                self.replay_px = max(target, o) if side == 1 else min(target, o)
                self.book_profit()

    def replay_bar(self, df, k, minutes, signal):
        """Replay candle k exactly as the live loop would have: the hour's path, funding, then the signal."""
        s = self.s
        bar = df.iloc[k]
        t0 = bar["time"]
        rows, worst = None, True
        if minutes is not None and len(minutes):
            m = minutes[(minutes["time"] >= t0) & (minutes["time"] < t0 + HOUR)]
            if len(m) >= MIN_MINUTES_PER_HOUR:
                rows = list(zip(m["time"], m["open"], m["high"], m["low"], m["close"]))
                worst = False
        if rows is None:
            rows = [(t0, bar["open"], bar["high"], bar["low"], bar["close"])]
        if s["halted"] != "account liquidated":
            self.replay_path(rows, worst)
        # funding paid during the hour (+ rate = longs pay)
        if s["side"] and bar["funding_rate"]:
            pay = s["side"] * s["units"] * bar["close"] * bar["funding_rate"]
            s["cash"] -= pay
            s["funding"] += pay
        close_time = t0 + HOUR
        s["last_bar_ms"] = int(t0.timestamp() * 1000)
        s["last_funding_ms"] = int(close_time.timestamp() * 1000)
        self.replay_time, self.replay_px = close_time, float(bar["close"])
        day = close_time.date().isoformat()
        if s["halted"] or (s["paused_until_day"] and day < s["paused_until_day"]):
            return float(bar["close"])
        self.last_closes = df["close"].iloc[:k + 1]
        wanted = int(signal)
        if s["blocked_signal"] is not None:
            if wanted != s["blocked_signal"]:
                s["blocked_signal"] = None
            else:
                wanted = 0
        if wanted != s["side"]:
            if s["side"]:
                self.close_position("signal")
            if wanted and s["cash"] > 0:
                from indicators import atr
                self.open_position(wanted, float(atr(df.iloc[:k + 1]).iloc[-1]))
        return float(bar["close"])

    def signals_from(self, df, k0):
        """The frozen rule's signal for every candle from k0 on, in one go (same as one at a time)."""
        times = df["time"]
        fit_from = int(times.searchsorted(pd.Timestamp(self.s["plan"]["fit_from"])))
        fit_to = int(times.searchsorted(pd.Timestamp(self.s["plan"]["fit_to"])))
        sig = self.rule_signal(df, fit_from, fit_to, k0, len(df))
        return pd.Series(np.asarray(sig)[-(len(df) - k0):], index=range(k0, len(df)))

    def end_replay(self):
        self.replay_time, self.replay_px, self.replay_label = None, None, None


# ---------------------------------------------------------------
# The 3-coin portfolio
# ---------------------------------------------------------------
class ForwardTest:
    def __init__(self, say=print, track="1.2"):
        self.track = track
        fwd, self.meta_file, _, self.portfolio_file = paths(track)
        os.makedirs(fwd, exist_ok=True)
        self.say = say
        strategy = TRACKS[track]["strategy"]
        self.name, self.settings = f"{track} {strategy} 3-coin forward test", None
        self.is_new = not os.path.exists(self.meta_file)
        self.meta = read_json(self.meta_file) or {"started": now_iso(), "version": config.VERSION,
                                                  "test": track, "start_equity": config.START_EQUITY,
                                                  "strategy": strategy, "sizing": track_sizing(track),
                                                  "coins": [c for c, _ in COINS], "start_prices": {}}
        slice_cash = self.meta["start_equity"] / len(COINS)
        self.sleeves = [SleeveTrader(c, b, slice_cash, say, track) for c, b in COINS]
        if len(self.meta["start_prices"]) < len(COINS):
            for sl in self.sleeves:
                if sl.symbol not in self.meta["start_prices"]:
                    bids, asks = sl.book()
                    self.meta["start_prices"][sl.symbol] = (bids[0][0] + asks[0][0]) / 2
        write_json(self.meta_file, self.meta)
        for sl in self.sleeves:                  # so the dashboard shows the settings at once
            write_json(sl.state_file, sl.s)

    def basket(self, mids):
        """What the money would be worth had we bought the 3 coins at the start and held."""
        p0 = self.meta["start_prices"]
        part = self.meta["start_equity"] / len(COINS)
        return sum(part * mids[c] / p0[c] for c in mids)

    def repick_all(self, upto=None, day=None):
        """Every 90 days: close, re-pick, and split the money equally again (as the backtest does).
        upto/day are given during catch-up: {coin: candles so far} and the replayed date."""
        self.say(f"{self.track}: 90 days are up: re-picking settings and splitting the money equally again.")
        for sl in self.sleeves:
            if sl.s["side"]:
                sl.close_position("repick")
        total = sum(sl.s["cash"] for sl in self.sleeves)
        for sl in self.sleeves:
            sl.s["cash"] = total / len(self.sleeves)
            sl.s["day_start_equity"] = sl.s["cash"]
            sl.pick(upto[sl.symbol] if upto else None, day)
            sl.apply_plan()

    def step(self):
        if all(sl.repick_due() for sl in self.sleeves):
            self.repick_all()
        mids = {}
        for sl in self.sleeves:
            try:
                mid = sl.step()
                sl.save(mid)
                mids[sl.symbol] = mid
            except Exception as e:             # one coin's hiccup must not stop the others
                self.say(f"{self.track} {sl.symbol}: error, will retry next minute: {e}")
        if len(mids) == len(self.sleeves):     # only write complete rows
            row = {"time": now_iso()}
            for sl in self.sleeves:
                row[sl.symbol] = round(sl.equity(mids[sl.symbol]), 4)
            row["portfolio"] = round(sum(row[sl.symbol] for sl in self.sleeves), 4)
            row["basket"] = round(self.basket(mids), 4)
            row["source"] = "live"
            append_csv(self.portfolio_file, row)

    # ---------- catch-up ----------
    def catch_up(self):
        """
        Replay every closed 1-hour candle missed since the last saved state, then
        return. Returns a short summary dict. Does nothing on a brand-new test.
        """
        if any(not sl.s.get("last_bar_ms") for sl in self.sleeves):
            return {"hours": 0, "trades": 0, "note": "new test: nothing to catch up"}
        t_start = time.time()
        self.say(f"{self.track}: catching up on the hours missed while the test was off...")
        frames, minutes, labels = {}, {}, {}
        for sl in self.sleeves:
            try:                                   # newest finished months from the free archive
                data.download_binance(sl.binance_symbol)
            except Exception as e:
                self.say(f"{sl.symbol}: could not refresh Binance history ({type(e).__name__}); using what is here")
            sl._hist = None                        # force a fresh download
            df = sl.closed_candles()
            now = pd.Timestamp.now(tz="UTC")
            src = df.attrs.get("recent_source", "Binance")
            last_closed = now.floor("h") - HOUR
            if df["time"].iloc[-1] < last_closed:  # Lighter's history ran out: fill from Binance
                try:
                    a = int((df["time"].iloc[-1] + HOUR).timestamp() * 1000)
                    c, f = data.binance_recent(a, int(now.timestamp() * 1000), sl.binance_symbol)
                    c = c[c["time"] + HOUR <= now]
                    if len(c):
                        df = pd.concat([df, data.merge_funding(c, f)]).drop_duplicates("time")
                        df = df.sort_values("time").reset_index(drop=True)
                        df.attrs["fallback_from_ms"] = a
                except Exception as e:
                    self.say(f"{sl.symbol}: Binance backup also failed ({type(e).__name__})")
            frames[sl.symbol] = df
            labels[sl.symbol] = (src, df.attrs.get("recent_from_ms", 0), df.attrs.get("fallback_from_ms"))
            first = pd.Timestamp(sl.s["last_bar_ms"], unit="ms", tz="UTC") + HOUR
            try:                                   # Lighter 1-minute candles for the stops inside each hour
                m = data.lighter_candles(sl.market_id, "1m", int(first.timestamp() * 1000),
                                         int(now.timestamp() * 1000))
                minutes[sl.symbol] = m if len(m) else None
            except Exception:
                minutes[sl.symbol] = None

        def label(coin, t):
            src, recent_ms, fb_ms = labels[coin]
            ms = t.timestamp() * 1000
            if fb_ms is not None and ms >= fb_ms:
                return "caught up (Binance)"
            return f"caught up ({src})" if ms >= recent_ms else "caught up (Binance)"

        # the hours to replay: after the last one every coin handled, present for every coin
        last = max(sl.s["last_bar_ms"] for sl in self.sleeves)
        sets = [set(df["time"][data.to_ms(df["time"]) > last]) for df in frames.values()]
        times = sorted(set.intersection(*sets)) if sets else []
        if not times:
            self.say(f"{self.track}: nothing missed, already up to date.")
            return {"hours": 0, "trades": 0, "note": "up to date"}
        trades_before = sum(sl.s["trades"] for sl in self.sleeves)
        index = {c: {t: i for i, t in enumerate(df["time"])} for c, df in frames.items()}
        signals = {}
        for t in times:
            day = t.date().isoformat()
            if all(sl.repick_due(day) for sl in self.sleeves):
                upto = {c: df.iloc[:index[c][t]] for c, df in frames.items()}
                for sl in self.sleeves:            # close at the last candle's price, at this hour
                    sl.replay_label = label(sl.symbol, t)
                    sl.replay_time, sl.replay_px = t, float(upto[sl.symbol]["close"].iloc[-1])
                self.repick_all(upto, day)
                signals = {}                       # new settings: new signals
            closes = {}
            for sl in self.sleeves:
                df = frames[sl.symbol]
                k = index[sl.symbol][t]
                if sl.symbol not in signals:       # one call per coin, not one per hour
                    signals[sl.symbol] = (sl.signals_from(df, k) if not sl.s["halted"]
                                          else pd.Series(0, index=range(k, len(df))))
                sl.replay_label = label(sl.symbol, t)
                closes[sl.symbol] = sl.replay_bar(df, k, minutes[sl.symbol], signals[sl.symbol][k])
            row = {"time": (t + HOUR).isoformat(timespec="seconds")}
            for sl in self.sleeves:
                row[sl.symbol] = round(sl.equity(closes[sl.symbol]), 4)
                append_csv(sl.equity_file, {"time": row["time"], "equity": row[sl.symbol],
                                            "price": round(closes[sl.symbol], 2)})
            row["portfolio"] = round(sum(row[sl.symbol] for sl in self.sleeves), 4)
            row["basket"] = round(self.basket(closes), 4)
            row["source"] = "caught up"
            append_csv(self.portfolio_file, row)
        for sl in self.sleeves:
            sl.end_replay()
            write_json(sl.state_file, sl.s)
        used_minutes = [c for c, m in minutes.items() if m is not None]
        out = {"hours": len(times), "from": times[0].isoformat(), "to": (times[-1] + HOUR).isoformat(),
               "trades": sum(sl.s["trades"] for sl in self.sleeves) - trades_before,
               "minute_checks": used_minutes, "seconds": round(time.time() - t_start)}
        self.say(f"{self.track}: caught up {out['hours']} hours ({out['from'][:16]} to {out['to'][:16]} UTC), "
                 f"{out['trades']} trades closed while off. Stops checked on 1-minute candles for: "
                 f"{', '.join(used_minutes) or 'none (1-hour candles, worst case)'}.")
        return out

    def run(self, stop_event=None):
        stop_event = stop_event or threading.Event()
        try:
            self.catch_up()
        except Exception as e:                     # never let a catch-up problem stop the live test
            self.say(f"catch-up failed, carrying on live: {e}")
        z = self.meta.get("sizing") or SLEEVE_SIZING
        self.say(f"Forward test {self.track} running: {', '.join(c for c, _ in COINS)} with {self.meta['strategy']}, "
                 f"{z['risk_pct']:g}% risk per trade, cap {z['max_leverage']:g}x, fake money. "
                 f"Started {self.meta['started']}.")
        while not stop_event.is_set():
            try:
                self.step()
            except KeyboardInterrupt:
                raise
            except Exception as e:
                self.say(f"error, will retry: {e}")
            stop_event.wait(config.PAPER_POLL_SECONDS)
        self.say("forward test stopped")


# ---------------------------------------------------------------
# Reading the results (the dashboard and monthly_report.py use these;
# they only read files, so they work while the test is stopped)
# ---------------------------------------------------------------
def load_portfolio(track="1.2"):
    pf_file = paths(track)[3]
    if not os.path.exists(pf_file):
        return pd.DataFrame()
    df = pd.read_csv(pf_file)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df


def load_trades(track="1.2"):
    trades_file = paths(track)[2]
    if not os.path.exists(trades_file):
        return pd.DataFrame()
    return pd.read_csv(trades_file)


def summary(track="1.2"):
    """Numbers for the dashboard card and the monthly report. None if never started."""
    meta = read_json(paths(track)[1])
    if not meta:
        return None
    pf, tr = load_portfolio(track), load_trades(track)
    start = meta["start_equity"]
    out = {"test": track, "label": TRACKS[track]["label"],
           "started": meta["started"], "strategy": meta.get("strategy", TRACKS[track]["strategy"]),
           "sizing": meta.get("sizing", SLEEVE_SIZING), "start_equity": start,
           "coins": meta.get("coins"), "days": 0.0, "portfolio_pct": None, "basket_pct": None,
           "per_coin_pct": {}, "trades": int(len(tr)), "win_pct": None, "sharpe": None,
           "basket_sharpe": None, "max_dd_pct": None, "basket_max_dd_pct": None,
           "days_needed": DAYS_NEEDED}
    if len(tr):
        out["win_pct"] = round(float((tr["pnl"] > 0).mean() * 100), 1)
        out["trades_per_coin"] = {str(k): int(v) for k, v in tr["coin"].value_counts().items()}
        if "booked_fraction" in tr:
            out["booked_trades"] = int((pd.to_numeric(tr["booked_fraction"], errors="coerce").fillna(0) > 0).sum())
        if "source" in tr:
            out["caught_up_trades"] = int(tr["source"].astype(str).str.startswith("caught up").sum())
    if pf.empty:
        return out
    out["days"] = round((pf["time"].iloc[-1] - pd.Timestamp(meta["started"])).total_seconds() / 86400, 2)
    last = pf.iloc[-1]
    out["portfolio_pct"] = round((last["portfolio"] / start - 1) * 100, 2)
    out["basket_pct"] = round((last["basket"] / start - 1) * 100, 2)
    for c in meta.get("coins", []):
        if c in pf:
            out["per_coin_pct"][c] = round((last[c] / (start / len(meta["coins"])) - 1) * 100, 2)
    if out["days"] >= MIN_DAYS_FOR_STATS:
        for col, key_s, key_dd in (("portfolio", "sharpe", "max_dd_pct"),
                                   ("basket", "basket_sharpe", "basket_max_dd_pct")):
            s = pf.set_index("time")[col]
            daily = s.resample("1D").last().dropna().pct_change().dropna()
            if len(daily) > 2 and daily.std() > 0:
                out[key_s] = round(float(daily.mean() / daily.std() * np.sqrt(365)), 2)
            out[key_dd] = round(float((s / s.cummax() - 1).min() * 100), 2)
    return out


def dashboard_block(live=None, keep=400, track="1.2"):
    """Everything the dashboard's forward-test card shows, for one test.
    live: the running ForwardTest of that test, or a ForwardTests (both), or None."""
    if isinstance(live, ForwardTests):
        live = live.tests.get(track)
    s = summary(track)
    if s is None:
        return None
    pf = load_portfolio(track)
    series = {}
    if not pf.empty:
        step = max(1, len(pf) // keep)
        part = pd.concat([pf.iloc[::step], pf.iloc[[-1]]]).drop_duplicates("time")
        start, n = s["start_equity"], len(s["coins"] or [])
        for col in ["portfolio", "basket"] + (s["coins"] or []):
            if col not in part:
                continue
            base = start if col in ("portfolio", "basket") else start / n
            series[col] = [{"time": int(t.timestamp()), "value": round((v / base - 1) * 100, 3)}
                           for t, v in zip(part["time"], part[col])]
    coins = []
    sleeves = {sl.symbol: sl for sl in live.sleeves} if live else {}
    for c in s["coins"] or []:
        st = dict(sleeves[c].s) if c in sleeves else \
            read_json(os.path.join(paths(track)[0], f"{c}_state.json"), {}) or {}
        plan = st.get("plan") or {}
        coins.append({"coin": c, "side": st.get("side", 0), "leverage": st.get("leverage"),
                      "entry_price": st.get("entry_price"), "stop": st.get("stop"),
                      "trades": st.get("trades", 0), "wins": st.get("wins", 0),
                      "return_pct": s["per_coin_pct"].get(c), "settings": plan.get("settings"),
                      "picked_at": plan.get("picked_at"), "halted": st.get("halted"),
                      "paused_until_day": st.get("paused_until_day")})
    tr = load_trades(track)
    if len(tr) and "source" not in tr:
        tr["source"] = "live"
    recent = tr.tail(30).iloc[::-1].fillna("").to_dict("records") if len(tr) else []
    return {"summary": s, "coins": coins, "series": series, "trades": recent}


def report_lines():
    """The 'Forward tests' section of monthly_report.py, as markdown lines (both tests)."""
    lines = []
    for track in TRACKS:
        lines += track_lines(track)
    try:
        import forward_1_8
        s = forward_1_8.summary() or {}
        lines += ["## 1.8 paper test (many coins, the strategies that passed research_1_8)", ""]
        if s.get("status") == "running":
            lines += [f"- Since {str(s['started'])[:10]}: {s['days']} days, {s['return_pct']} %, "
                      f"Sharpe {s['sharpe']}, worst drop {s['max_dd_pct']} %, leverage now {s['gross_leverage']}x."]
            lines += [f"- {n}: {v['return_pct']} %" for n, v in s.get("families", {}).items()]
        else:
            lines += ["- " + s.get("note", "Not started yet.")]
        lines += [""]
    except Exception:
        pass
    try:
        import liqmap
        lines += ["## Liquidation heatmap (your 1.6 idea, logged live, estimated map)", "",
                  "- " + liqmap.live_summary(config.RESULTS_DIR),
                  "- Every hour's map and bias: results/liq_heatmap_live.csv. It trades nothing yet.", ""]
    except Exception:
        pass
    return lines


def track_lines(track):
    s = summary(track)
    lines = [f"## Forward test {TRACKS[track]['label']} (live prices, fake money, frozen rules)", ""]
    if s is None:
        lines += ["Not started yet. The 1.7 tests start by themselves while python app.py is open; "
                  "the older 1.2 and 1.5 tests run only with python forward_test.py --catch-up.", ""]
        return lines
    lines += [f"- Rules: {s['strategy']} on {', '.join(s['coins'])}, one third each, "
              f"{s['sizing']['risk_pct']}% risk per trade, cap {s['sizing']['max_leverage']}x.",
              f"- Running since {s['started'][:16].replace('T', ' ')} UTC: {s['days']} days.",
              f"- Portfolio: {fmt(s['portfolio_pct'])}%   Hold the 3 coins: {fmt(s['basket_pct'])}%",
              "- Per coin: " + ", ".join(f"{c} {fmt(v)}%" for c, v in s["per_coin_pct"].items()),
              f"- Trades: {s['trades']}" + (f", {s['win_pct']}% winners" if s["win_pct"] is not None else "")
              + (f" ({s['caught_up_trades']} replayed by catch-up)" if s.get("caught_up_trades") else "")
              + (f", {s['booked_trades']} booked profit at 2R" if s.get("booked_trades") else "")]
    if s["sharpe"] is not None or s["max_dd_pct"] is not None:
        lines.append(f"- Sharpe {fmt(s['sharpe'])} (hold {fmt(s['basket_sharpe'])}), "
                     f"max drawdown {fmt(s['max_dd_pct'])}% (hold {fmt(s['basket_max_dd_pct'])}%)")
    if s["days"] < DAYS_NEEDED:
        lines.append(f"- Only {s['days']} days so far. Read nothing into it before {DAYS_NEEDED} days; "
                     "even 30 days is a small sample.")
    lines.append("")
    return lines


def fmt(v):
    return "n/a" if v is None else v


# ---------------------------------------------------------------
# Both tests together (one command, one dashboard button)
# ---------------------------------------------------------------
class ForwardTests:
    """Runs the 1.2 and 1.5 forward tests side by side. Each keeps its own money and files."""

    def __init__(self, say=print, tracks=None):
        self.say = say
        self.tests = {t: ForwardTest(say, t) for t in (tracks or TRACKS)}
        self.name, self.settings = "forward tests " + " and ".join(self.tests), None
        self.sleeves = [sl for ft in self.tests.values() for sl in ft.sleeves]

    def step(self):
        for ft in self.tests.values():
            ft.step()

    def catch_up(self):
        out = {}
        for t, ft in self.tests.items():
            try:
                out[t] = ft.catch_up()
            except Exception as e:                 # one test's problem must not stop the other
                self.say(f"{t}: catch-up failed: {e}")
        self.log_heatmap()
        return out

    HEATMAP = True        # 2.0: the dashboard's auto-run turns this off (the heatmap idea failed in 1.7)

    def log_heatmap(self):
        """Your liquidation heatmap idea, written down live every hour (estimated map,
        see liqmap.py). It only logs; it never trades and never stops the tests."""
        self._heatmap_at = time.time()
        if not self.HEATMAP:
            return
        try:
            import liqmap
            n = liqmap.log_live(config.RESULTS_DIR, COINS, say=self.say)
            if n:
                self.say(f"liquidation map: logged {n} new hours (results/liq_heatmap_live.csv)")
        except Exception as e:
            self.say(f"liquidation map: skipped this time ({e})")

    def start_new(self):
        """A test that has never run starts now: one live step picks its settings
        and reads the newest candle, so later catch-ups have a place to start from."""
        for t, ft in self.tests.items():
            if any(not sl.s.get("last_bar_ms") for sl in ft.sleeves):
                self.say(f"{t}: first run, starting the test now ({TRACKS[t]['label']}).")
                ft.step()

    def run(self, stop_event=None):
        stop_event = stop_event or threading.Event()
        self.catch_up()
        for t, ft in self.tests.items():
            z = ft.meta.get("sizing") or SLEEVE_SIZING
            self.say(f"Forward test {t} running: {', '.join(c for c, _ in COINS)} with {ft.meta['strategy']}, "
                     f"{z['risk_pct']:g}% risk per trade, cap {z['max_leverage']:g}x, fake money. "
                     f"Started {ft.meta['started']}.")
        while not stop_event.is_set():
            try:
                self.step()
                if time.time() - getattr(self, "_heatmap_at", 0) > 3600:
                    self.log_heatmap()
            except KeyboardInterrupt:
                raise
            except Exception as e:
                self.say(f"error, will retry: {e}")
            stop_event.wait(config.PAPER_POLL_SECONDS)
        self.say("forward tests stopped")


def catch_up_only():
    """python forward_test.py --catch-up : replay what both tests missed, start a new one,
    print where they stand, stop."""
    fts = ForwardTests()
    fts.catch_up()
    fts.start_new()
    try:                                   # 1.7: agents, zone paper test, tradingdigits heatmap
        import side_jobs
        side_jobs.run_all_once(say=print)
    except Exception as e:
        print(f"side jobs skipped ({type(e).__name__}: {e})")
    print()
    for line in report_lines():
        print(line)


if __name__ == "__main__":
    try:
        if "--catch-up" in sys.argv:
            catch_up_only()
        else:
            ForwardTests().run()
    except KeyboardInterrupt:
        print("stopped. State is saved; run again to continue.")
