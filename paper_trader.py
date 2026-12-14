"""
paper_trader.py  -  trades FAKE money against LIVE Lighter prices.

    python paper_trader.py            # runs the strategy run_all.py marked CANDIDATE
    python paper_trader.py --force    # runs the best strategy even if it did NOT pass
                                      # (only to watch it; don't trust its results)

What it does every minute:
  1. Reads the live order book from Lighter's public API.
  2. When a new 1h candle has closed, asks the strategy what position it wants.
     (History = your downloaded Binance file + the newest Lighter candles.)
  3. Sizes the trade the same way the backtest did (risk per trade, leverage cap),
     then "fills" it the way Lighter would: waits 300 ms, then walks the real
     order book to get the real average price for our size.
  4. Checks stop-loss, trailing stop, take-profit, partial profit booking (1.5)
     and liquidation on live prices.
  5. Applies Lighter's real hourly funding rate.
  6. Every RETUNE_EVERY_DAYS (30) it re-downloads data and re-tests everything.
     It keeps trading only if a strategy still passes; otherwise it closes the
     position and stops opening new ones (shown on the dashboard).
  7. Saves everything and rebuilds dashboard.html.

It NEVER sends an order and needs NO API key. Stop it with Ctrl+C;
it remembers its state and carries on when you start it again.
"""
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

import pandas as pd

import config
import data
from backtester import BAR_SECONDS, choose_leverage
from indicators import atr
from strategies import STRATEGIES
import dashboard

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = config.RESULTS_DIR
STATE_FILE = os.path.join(OUT, "paper_state.json")
EQUITY_FILE = os.path.join(OUT, "paper_equity.csv")
TRADES_FILE = os.path.join(OUT, "paper_trades.csv")
SPREAD_FILE = os.path.join(OUT, "paper_spreads.csv")


def now_ms():
    return int(time.time() * 1000)


def today():
    return datetime.now(timezone.utc).date().isoformat()


def append_csv(path, row):
    new = not os.path.exists(path)
    if not new:
        with open(path, newline="") as f:
            header = next(csv.reader(f), [])
        extra = [k for k in row if k not in header]
        if extra:                              # a newer version added a column:
            old = pd.read_csv(path)            # rewrite the file once with it
            for k in extra:
                old[k] = "" if k != "source" else "live"
            old.to_csv(path, index=False)
            header = list(old.columns)
        row = {k: row.get(k, "") for k in header}
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def load_plan(force=False):
    """
    Which strategy, which settings, how to size. Comes from results/summary.json,
    written by run_all.py. Returns (strategy, settings, sizing, message).
    strategy is None when nothing passed (and --force was not given).
    """
    path = os.path.join(OUT, "summary.json")
    if not os.path.exists(path):
        return None, None, None, "No test results yet. Run: python run_all.py"
    with open(path) as f:
        cand = json.load(f).get("candidate") or {}
    sizing = user_sizing()
    if config.PAPER_STRATEGY != "auto":
        from walkforward import latest_pick
        name = config.PAPER_STRATEGY
        return name, latest_pick(data.load(data.binance_path()), name), sizing, \
            f"{name} (chosen in config.py)"
    import learner
    champ = learner.load_state().get("champion")
    passed, _ = learner.gate()
    if champ and champ["strategy"] in passed:
        return champ["strategy"], champ["settings"], sizing, \
            f"Champion {champ['strategy']} (since {champ['since']})"
    if cand.get("is_candidate"):
        return cand["strategy"], cand["settings"], sizing, cand["message"]
    if force and cand.get("best") and cand.get("best_settings"):
        return cand["best"], cand["best_settings"], sizing, \
            f"UNPROVEN: {cand['best']} did NOT pass the checks. Paper money only, never real money."
    return None, None, sizing, cand.get("message", "No candidate strategy.")


USER_SETTINGS = os.path.join(OUT, "user_settings.json")

# What the dashboard lets you change, with safe limits (min, max)
SETTING_LIMITS = {"risk_pct": (0.1, 5.0), "max_leverage": (1.0, 20.0),
                  "vol_target_pct": (5.0, 150.0), "max_daily_loss_pct": (1.0, 20.0)}


def user_sizing():
    """Sizing from config.py, overridden by anything saved from the dashboard."""
    s = {"sizing": config.SIZING, "risk_pct": config.RISK_PER_TRADE_PCT,
         "max_leverage": config.MAX_LEVERAGE, "vol_target_pct": config.VOL_TARGET_PCT,
         "max_daily_loss_pct": config.MAX_DAILY_LOSS_PCT}
    if os.path.exists(USER_SETTINGS):
        with open(USER_SETTINGS) as f:
            s.update(json.load(f))
    return s


def save_user_sizing(new):
    """Validate and save settings sent from the dashboard. Returns (ok, message)."""
    clean = {}
    if "sizing" in new:
        if new["sizing"] not in ("fixed", "risk", "vol"):
            return False, "sizing must be fixed, risk or vol"
        clean["sizing"] = new["sizing"]
    for key, (lo, hi) in SETTING_LIMITS.items():
        if key in new and new[key] not in (None, ""):
            try:
                v = float(new[key])
            except (TypeError, ValueError):
                return False, f"{key} must be a number"
            if not lo <= v <= hi:
                return False, f"{key} must be between {lo} and {hi}"
            clean[key] = v
    s = user_sizing()
    s.update(clean)
    os.makedirs(OUT, exist_ok=True)
    with open(USER_SETTINGS, "w") as f:
        json.dump(s, f, indent=2)
    return True, "saved"


def new_state():
    return {"cash": config.START_EQUITY, "side": 0, "units": 0.0, "leverage": 0.0,
            "entry_price": 0.0, "entry_time": None, "stop": None, "tp": None,
            "stop_distance": 0.0, "trail": False,
            "first_risk": 0.0, "booked": False, "partial_pnl": 0.0, "booked_fraction": 0.0,
            "fees": 0.0, "funding": 0.0, "last_bar_ms": 0, "last_funding_ms": now_ms(),
            "blocked_signal": None, "day": None, "day_start_equity": config.START_EQUITY,
            "paused_until_day": None, "trades": 0, "wins": 0,
            "strategy": None, "halted": None, "last_retune": today(),
            "version": config.VERSION}


class PaperTrader:
    # Which market and which files. forward_test.py makes one trader per coin
    # by changing these.
    symbol = config.SYMBOL                 # Lighter symbol
    live_guard = True                      # the fund guard (1.4); the frozen forward test turns it off
    _feed_ok, _last_mid, _stale_px = None, None, None
    binance_symbol = config.BINANCE_SYMBOL  # long history
    state_file, equity_file = STATE_FILE, EQUITY_FILE
    trades_file, spread_file = TRADES_FILE, SPREAD_FILE
    start_equity = config.START_EQUITY

    def __init__(self, force=False):
        os.makedirs(OUT, exist_ok=True)
        self.force = force
        self.market_id = data.lighter_market_id(self.symbol)
        self.bar_ms = BAR_SECONDS[config.TIMEFRAME] * 1000
        fresh = {**new_state(), "cash": self.start_equity, "day_start_equity": self.start_equity}
        if os.path.exists(self.state_file):
            with open(self.state_file) as f:
                self.s = {**fresh, **json.load(f)}
        else:
            self.s = fresh
        self.last_closes = None
        self._hist, self._hist_last_ms = None, 0
        self.apply_plan()

    # ---------- plan and history ----------
    def apply_plan(self):
        name, settings, sizing, message = load_plan(self.force)
        print(f"{config.BOT_NAME} {config.VERSION}: {message}")
        if name is None:
            self.s["halted"] = message
            self.name, self.settings, self.sizing = None, None, sizing
            return
        self.name, self.settings, self.sizing = name, settings, sizing
        if self.s["side"] and self.s.get("strategy") not in (None, name):
            self.close_position("strategy_changed")
        self.func = STRATEGIES[name][0]
        self.trained = getattr(self.func, "trained", False)
        self.s["strategy"], self.s["halted"] = name, None
        print(f"Paper trading {self.symbol} (Lighter market {self.market_id}) with {name} {settings}")

    # ---------- market data ----------
    def book(self):
        """Live order book: lists of (price, size), best price first."""
        b = data.lighter_get("/api/v1/orderBookOrders", market_id=self.market_id, limit=100)
        asks = sorted((float(o["price"]), float(o["remaining_base_amount"])) for o in b["asks"])
        bids = sorted(((float(o["price"]), float(o["remaining_base_amount"])) for o in b["bids"]),
                      reverse=True)
        return bids, asks

    def closed_candles(self):
        """Binance history + Lighter candles (with Lighter funding) since it ends.
        Downloaded again only when a new candle should have closed, so the
        once-a-minute loop stays light."""
        now = now_ms()
        if self._hist is None or now >= self._hist_last_ms + 2 * self.bar_ms:
            self._hist = data.full_history(self.market_id, symbol=self.binance_symbol)
            self._hist_last_ms = int(self._hist["time"].iloc[-1].timestamp() * 1000)
        return self._hist

    def signal_now(self, df):
        if self.trained:
            horizon = getattr(self.func, "horizon", 0)
            n = len(df)
            pred_from = max(n - 200, 0)
            fit_from = max(0, pred_from - horizon - int(config.TRAIN_DAYS * 24))
            sig = self.func(df, fit_from, pred_from - horizon, pred_from, n, **self.settings)
        else:
            sig = self.func(df, **self.settings)
        return int(sig.iloc[-1])

    # ---------- simulated execution ----------
    def fill_price(self, buy, units):
        """Wait like Lighter would, then walk the real book for our size."""
        if self._stale_px:                 # (8) no live prices: close at the last one we saw
            return self._stale_px, self._stale_px
        time.sleep(config.LATENCY_SECONDS)
        bids, asks = self.book()
        levels = asks if buy else bids
        left, cost = units, 0.0
        for price, size in levels:
            take = min(left, size)
            cost += take * price
            left -= take
            if left <= 0:
                break
        if left > 0:                       # book thinner than our order: assume last price
            cost += left * levels[-1][0]
        fill = cost / units
        mid = (bids[0][0] + asks[0][0]) / 2
        return fill, mid

    def equity(self, mid):
        s = self.s
        return s["cash"] + s["side"] * s["units"] * (mid - s["entry_price"])

    def open_position(self, side, atr_value):
        s = self.s
        bids, asks = self.book()
        ref = (bids[0][0] + asks[0][0]) / 2
        stop_atr = self.settings.get("stop_atr", 0)
        if self.sizing["sizing"] == "risk" and not stop_atr:
            stop_atr = config.RISK_STOP_ATR
        stop_distance = stop_atr * atr_value
        import numpy as np
        closes = self.last_closes
        vol = float(np.log(closes).diff().tail(720).std() * np.sqrt(24 * 365)) if closes is not None else None
        lev, _ = choose_leverage(stop_distance / ref, self.sizing["sizing"], config.LEVERAGE,
                                 self.sizing["risk_pct"], self.sizing["max_leverage"],
                                 vol, self.sizing.get("vol_target_pct"))
        if self.live_guard:
            peak = s["peak_equity"] = max(s.get("peak_equity") or 0.0, s["cash"])
            if s["cash"] < peak * (1 - config.GUARD_THROTTLE_DD_PCT / 100):
                s["throttled"] = True
            elif s["cash"] >= peak * (1 - config.GUARD_RESTORE_DD_PCT / 100):
                s["throttled"] = False
            if s.get("throttled"):                       # (3) half size in a deep drawdown
                lev *= 0.5
            liq_distance = 1 / lev - config.MAINTENANCE_MARGIN
            stop_fraction = stop_distance / ref
            if (stop_fraction == 0 and lev > 1) or stop_fraction * config.GUARD_LIQ_BUFFER > liq_distance:
                print("Fund guard: no new trade (stop too close to liquidation)")
                return                                   # (4) liquidation buffer
        units = s["cash"] * lev / ref
        fill, mid = self.fill_price(side == 1, units)
        fee = units * fill * config.TAKER_FEE
        s.update(side=side, units=units, leverage=round(lev, 2), entry_price=fill, fees=fee,
                 funding=0.0, stop_distance=stop_distance,
                 trail=bool(self.settings.get("trail")),
                 entry_time=self.clock_iso())
        s["cash"] -= fee
        # partial profit booking (1.5): R = the stop distance when the trade opened
        s.update(first_risk=stop_distance, booked=False, partial_pnl=0.0, booked_fraction=0.0)
        tp_atr = self.settings.get("tp_atr", 0)
        s["stop"] = fill - side * stop_distance if stop_distance else None
        s["tp"] = fill + side * tp_atr * atr_value if tp_atr else None
        print(f"OPEN {'LONG' if side == 1 else 'SHORT'} {units:.5f} @ {fill:.2f} "
              f"leverage {lev:.2f}x (slippage {abs(fill - mid) / mid * 1e4:.2f} bps)")

    def close_position(self, reason):
        s = self.s
        fill, mid = self.fill_price(s["side"] == -1, s["units"])
        fee = s["units"] * fill * config.TAKER_FEE
        price_pnl = s["side"] * s["units"] * (fill - s["entry_price"])
        s["cash"] += price_pnl - fee
        if reason == "liquidated":
            s["cash"] = 0.0
        net = price_pnl + s.get("partial_pnl", 0.0) - s["fees"] - fee - s["funding"]
        append_csv(self.trades_file, {
            **self.trade_extra(),
            "entry_time": s["entry_time"],
            "exit_time": self.clock_iso(),
            "strategy": s.get("strategy"), "side": "long" if s["side"] == 1 else "short",
            "leverage": s.get("leverage"),
            "entry_price": round(s["entry_price"], 2), "exit_price": round(fill, 2),
            "pnl": round(net, 4), "funding": round(s["funding"], 4), "reason": reason,
            "booked_fraction": s.get("booked_fraction", 0.0)})
        s["trades"] += 1
        s["wins"] += int(net > 0)
        if self.live_guard:                              # (2) losing streak
            s["loss_streak"] = s.get("loss_streak", 0) + 1 if net < 0 else 0
            if s["loss_streak"] >= config.GUARD_LOSS_STREAK:
                until = pd.Timestamp(self.clock_iso()) + pd.Timedelta(hours=config.GUARD_PAUSE_HOURS)
                s["guard_paused_until"], s["loss_streak"] = until.isoformat(), 0
                print(f"Fund guard: {config.GUARD_LOSS_STREAK} losses in a row, no new trades until {until}")
        print(f"CLOSE ({reason}) @ {fill:.2f}  net {net:+.2f} USD")
        s.update(side=0, units=0.0, entry_price=0.0, entry_time=None, stop=None, tp=None,
                 first_risk=0.0, booked=False, partial_pnl=0.0, booked_fraction=0.0)

    # ---------- partial profit booking (Doom Bot 1.5, same rule as backtester.py) ----------
    def booking_target(self):
        """The price where profit gets booked, or None (no booking, already booked, flat)."""
        s, k = self.s, (self.settings or {}).get("book_at_r", 0)
        if not k or not s["side"] or s.get("booked") or not s.get("first_risk"):
            return None
        return s["entry_price"] + s["side"] * k * s["first_risk"]

    def book_profit(self):
        """
        Close just enough of the position that the profit booked now pays for
        what the rest would lose at the ORIGINAL stop, plus costs:
            fraction = (1 + c) / (k + 1),  c = round-trip costs in R
        The stop is NOT moved. A market order, like every other fill.
        """
        s, k = self.s, self.settings["book_at_r"]
        cost = (config.HALF_SPREAD_BPS + config.SLIPPAGE_BPS) / 1e4
        c_in_r = 2 * (cost + config.TAKER_FEE) * s["entry_price"] / s["first_risk"]
        part = min(0.9, (1 + c_in_r) / (k + 1)) * s["units"]
        fill, _ = self.fill_price(s["side"] == -1, part)
        fee = part * fill * config.TAKER_FEE
        pnl = s["side"] * part * (fill - s["entry_price"])
        s["booked_fraction"] = round(part / s["units"], 3)
        s["cash"] += pnl - fee
        s["fees"] += fee
        s["partial_pnl"] = s.get("partial_pnl", 0.0) + pnl
        s["units"] -= part
        s["booked"] = True
        print(f"BOOKED {s['booked_fraction'] * 100:.0f}% at {fill:.2f} (+{pnl - fee:.2f} USD); stop stays at {s['stop']:.2f}")

    # ---------- monthly re-tune ----------
    def retune_due(self):
        last = pd.Timestamp(self.s.get("last_retune") or today())
        return (pd.Timestamp(today()) - last).days >= config.RETUNE_EVERY_DAYS

    def retune(self):
        print("Monthly re-tune: downloading new data and re-testing everything...")
        import run_all
        run_all.pipeline(skip_tests=True)
        self.s["last_retune"] = today()
        import learner
        learner.after_monthly_retest()
        self.apply_plan()
        if self.name is None and self.s["side"]:
            self.close_position("retune_failed")

    # ---------- one minute of work ----------
    def step(self):
        s = self.s
        bids, asks = self.book()
        best_bid, best_ask = bids[0][0], asks[0][0]
        mid = (best_bid + best_ask) / 2
        self._feed_ok, self._last_mid = time.time(), mid
        append_csv(self.spread_file, {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                 "half_spread_bps": round((best_ask - best_bid) / mid / 2 * 1e4, 3)})

        # liquidation (Lighter maintenance margin), on the price we would exit at
        if s["side"]:
            exit_price = best_bid if s["side"] == 1 else best_ask
            if self.equity(exit_price) < config.MAINTENANCE_MARGIN * s["units"] * exit_price:
                self.close_position("liquidated")
                s["halted"] = "account liquidated"
                return mid

        # daily loss limit
        day = today()
        if s["day"] != day:
            s["day"], s["day_start_equity"] = day, self.equity(mid)
        if s["paused_until_day"] and day < s["paused_until_day"]:
            return mid
        if self.equity(mid) < s["day_start_equity"] * (1 - self.sizing["max_daily_loss_pct"] / 100):
            if s["side"]:
                self.close_position("daily_loss_limit")
            s["paused_until_day"] = (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat()
            print("Daily loss limit hit: paused until tomorrow (UTC)")
            return mid

        # stop-loss / take-profit / trailing stop on live prices (exit side of the book)
        if s["side"] == 1:
            if s["stop"] and best_bid <= s["stop"]:
                s["blocked_signal"] = 1
                self.close_position("stop_loss")
            elif s["tp"] and best_bid >= s["tp"]:
                self.close_position("take_profit")
            elif s["trail"] and s["stop"]:
                s["stop"] = max(s["stop"], best_bid - s["stop_distance"])
        elif s["side"] == -1:
            if s["stop"] and best_ask >= s["stop"]:
                s["blocked_signal"] = -1
                self.close_position("stop_loss")
            elif s["tp"] and best_ask <= s["tp"]:
                self.close_position("take_profit")
            elif s["trail"] and s["stop"]:
                s["stop"] = min(s["stop"], best_ask + s["stop_distance"])

        # partial profit booking at k x R, on the price we would exit at (stop unchanged)
        target = self.booking_target()
        if target is not None:
            exit_price = best_bid if s["side"] == 1 else best_ask
            if s["side"] * (exit_price - target) >= 0:
                self.book_profit()

        # funding payments since last check (+ rate = longs pay)
        f = data.lighter_fundings(self.market_id, s["last_funding_ms"], now_ms(), quiet=True) \
            if s["side"] else pd.DataFrame()
        for _, row in f.iterrows():
            t = int(row["time"].timestamp() * 1000)
            if t > s["last_funding_ms"]:
                pay = s["side"] * s["units"] * mid * row["funding_rate"]
                s["cash"] -= pay
                s["funding"] += pay
        s["last_funding_ms"] = now_ms()

        if s["halted"] or self.name is None:
            return mid

        # new closed candle -> ask the strategy
        df = self.closed_candles()
        last_ms = int(df["time"].iloc[-1].timestamp() * 1000)
        if last_ms > s["last_bar_ms"]:
            s["last_bar_ms"] = last_ms
            self.last_closes = df["close"]
            wanted = self.signal_now(df)
            if s["blocked_signal"] is not None:
                if wanted != s["blocked_signal"]:
                    s["blocked_signal"] = None
                else:
                    wanted = 0
            if wanted != s["side"]:
                if s["side"]:
                    self.close_position("signal")
                why = self.guard_blocks(wanted, mid, best_bid, best_ask) if wanted and self.live_guard else None
                if why:
                    print("Fund guard: no new trade (" + why + ")")
                elif wanted and s["cash"] > 0:
                    self.open_position(wanted, float(atr(df).iloc[-1]))
        return mid

    # ---------- the fund guard (Doom Bot 1.4), values in config.py ----------
    def guard_blocks(self, side, mid, best_bid, best_ask):
        """The reason a NEW trade must not start now, or None."""
        s = self.s
        now = pd.Timestamp.now(tz="UTC")
        if self.equity(mid) <= s["day_start_equity"] * (1 - config.GUARD_DAILY_LOSS_PCT / 100):
            return f"down {config.GUARD_DAILY_LOSS_PCT:g} % today"                     # (1)
        if s.get("guard_paused_until") and now < pd.Timestamp(s["guard_paused_until"]):
            return "pause after a losing streak"                                       # (2)
        to_next_hour = 60 - now.minute - now.second / 60    # Lighter pays funding every hour
        if to_next_hour <= config.GUARD_FUNDING_MINUTES:
            f = data.lighter_fundings(self.market_id, now_ms() - 3 * 3_600_000, now_ms(), quiet=True)
            if len(f) and side * float(f["funding_rate"].iloc[-1]) > 0:
                return "funding payment we would pay in under 15 minutes"              # (5)
        if config.GUARD_NEWS:
            from events import event_times
            ev = event_times(now.year, now.year)
            if ((ev > now - pd.Timedelta(hours=2)) & (ev < now + pd.Timedelta(hours=2))).any():
                return "big US news within 2 hours"                                   # (6)
        if os.path.exists(self.spread_file):                                          # (7)
            past = pd.read_csv(self.spread_file)["half_spread_bps"].tail(1440)
            now_bps = (best_ask - best_bid) / mid / 2 * 1e4
            if len(past) >= 30 and now_bps > config.GUARD_SPREAD_MULT * max(past.median(), 1e-9):
                return f"spread {now_bps:.2f} bps is over {config.GUARD_SPREAD_MULT:g}x its usual {past.median():.2f}"
        return None

    def feed_is_stale(self):
        """(8) True if we have had no fresh price for too long while holding a position."""
        return (self.live_guard and self.s["side"] and self._feed_ok is not None
                and time.time() - self._feed_ok > config.GUARD_STALE_SECONDS)

    def stop_on_stale_feed(self):
        """(8) Close the paper position at the last price we saw, then stop."""
        self._stale_px = self._last_mid
        try:
            self.close_position("price_feed_stale")
        finally:
            self._stale_px = None
        self.s["halted"] = "price feed stale for over 2 minutes"
        print("Fund guard: no fresh price for 2 minutes. Paper position closed, trader stopped.")

    def save(self, mid):
        with open(self.state_file, "w") as f:
            json.dump(self.s, f, indent=2)
        append_csv(self.equity_file, {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                      "equity": round(self.equity(mid), 4), "price": round(mid, 2)})
        if self.state_file == STATE_FILE:
            dashboard.build(live_price=mid, settings=self.settings)

    def clock_iso(self):
        """The time stamped on trades (the forward test's catch-up uses the candle's time)."""
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def trade_extra(self):
        """Extra columns for the trade log (the forward test adds the coin)."""
        return {}

    def learn_if_due(self):
        import learner
        if learner.due():
            learner.learn_daily(self.closed_candles())
            self.apply_plan()           # a promotion changes the strategy

    def run(self, stop_event=None):
        """Main loop. stop_event (from the dashboard) ends it cleanly."""
        import threading
        stop_event = stop_event or threading.Event()
        while not stop_event.is_set():
            try:
                if self.retune_due():
                    self.retune()
                self.learn_if_due()
                if self.name is None and not self.s["side"]:
                    print("Paused: " + str(self.s.get("halted")))
                mid = self.step()
                self.save(mid)
            except KeyboardInterrupt:
                raise
            except Exception as e:                 # network hiccup: log and keep going
                print("error, will retry:", e)
                if self.feed_is_stale():
                    self.stop_on_stale_feed()
                    self.save(self._last_mid)
                    break
            stop_event.wait(config.PAPER_POLL_SECONDS)
        print("paper trading stopped")


if __name__ == "__main__":
    try:
        t = PaperTrader(force="--force" in sys.argv)
        if t.name is None:
            print("\nNot starting: no strategy passed the checks, so paper trading it would "
                  "only show luck.\nTo watch the best one anyway: python paper_trader.py --force")
        else:
            t.run()
    except KeyboardInterrupt:
        print("stopped. State is saved; run again to continue.")
