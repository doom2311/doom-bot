"""
runner.py - one step of the live bot, and every safety rule around it.

Daily step (once per UTC day, after the day's close):
  1. Safety first: kill switch file, total stop, daily stop (if on), account too big.
  2. Signal: the paper champion's breakout rule (20-day high) on Lighter's daily prices,
     decided on the last closed day, exactly like the cloud paper book. Default coins: BTC only.
  3. Size: 'smallest_order' (default) holds one position at Lighter's smallest allowed size
     (about $10). 'risk_rule' sizes as if the account held at most cap_usd. An order smaller
     than Lighter's minimum is SKIPPED and written down. Sizes are only ever rounded down.
     All positions together never above cap_usd x max_notional_x.
  4. Trade with market orders (worst price limited by max_slippage_pct). When the signal
     ends, the position is closed with a reduce-only order.
  5. Protect (only if daily_loss_pct is above 0; it is 0 by default): one reduce-only stop
     per position on the exchange, so the day's loss stays inside daily_loss_pct.
  6. Write results\\live\\daily_summary.md (paste it in chat) and history.csv.

Safety check only (watch mode, every 5 minutes): kill switch, total stop, daily stop (if on).
"""
import csv
import json
import math
import os
import sys
import time
import traceback
from datetime import datetime, timezone

from . import settings

ROOT = settings.HERE
sys.path.insert(0, os.path.join(ROOT, "cloud"))
PRICE_DIR = os.path.join(ROOT, "data", "live_prices")


# ---------------------------------------------------------------- small helpers
def now_utc():
    return datetime.now(timezone.utc)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)


def log_event(out, kind, **info):
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "events.log"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"utc": now_utc().strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, **info},
                           default=str) + "\n")


# ---------------------------------------------------------------- signal
def signal_weights(cfg, today=None, say=print, units=None):
    """Champion weights for today (decided at the last closed UTC day). Returns
    (weights {coin: w}, as_of date string, funding unit, note)."""
    import pandas as pd
    from doom import engine, prices
    today = pd.Timestamp(today or now_utc())
    today = today.tz_localize("UTC") if today.tzinfo is None else today.tz_convert("UTC")
    rep = prices.update(cfg["coins"], PRICE_DIR, today=today, say=say, only="Lighter",
                        known_units=({"Lighter": units} if units else None))
    if not rep.get("source"):
        return None, None, None, "Lighter's prices did not load: " + "; ".join(
            f"{k} {v}" for k, v in rep["tried"].items())
    P = prices.panel(rep["coins"], PRICE_DIR)
    w = engine.max_breakout(P, lookback=int(cfg["lookback"]), variant="max")
    W = engine.run(w, P, engine.DAY, float(cfg["target_vol"]))["weights"]
    as_of = W.index[-1]
    expected = (today or now_utc()).date().toordinal() - 1
    note = ""
    if as_of.date().toordinal() < expected:
        note = f"prices end on {as_of:%Y-%m-%d}, not yesterday: no new positions today"
        return None, f"{as_of:%Y-%m-%d}", rep.get("funding_unit"), note
    row = W.iloc[-1]
    return ({c: float(x) for c, x in row.items() if abs(float(x)) > 1e-9},
            f"{as_of:%Y-%m-%d}", rep.get("funding_unit"), note)


# ---------------------------------------------------------------- sizing (pure, tested)
def plan(cfg, weights, account, markets):
    """Turn weights into orders. Pure function: no exchange calls.

    Returns {"targets": {coin: $}, "orders": [...], "skipped": [...]}.
    An order is {"coin", "amount" (coins, signed), "reduce_only", "why"}.
    """
    cap = float(cfg["cap_usd"])
    max_total = cap * float(cfg["max_notional_x"])
    equity = max(0.0, min(float(account["value"]), cap))
    skipped, targets = [], {}

    for c, w in (weights or {}).items():
        if c not in markets or not markets[c].active:
            skipped.append({"coin": c, "why": "not an active Lighter market"})
            continue
        if cfg["sizing"] == "smallest_order":          # one position at Lighter's smallest allowed size
            usd = math.copysign(markets[c].smallest_size() * markets[c].price, w)
        elif cfg["sizing"] == "leverage":              # `leverage` x the account (at most cap_usd), one coin
            usd = math.copysign(float(cfg["leverage"]) * equity, w)
        else:
            usd = w * equity
        targets[c] = usd

    # hard cap on all positions together, never exceeded
    total = sum(abs(v) for v in targets.values())
    if total > max_total > 0:
        if cfg["sizing"] == "smallest_order":        # keep the strongest signals that fit, drop the rest
            kept, used = {}, 0.0
            for c in sorted(targets, key=lambda x: -abs(weights[x])):
                if used + abs(targets[c]) <= max_total + 1e-9:
                    kept[c], used = targets[c], used + abs(targets[c])
                else:
                    skipped.append({"coin": c, "why": f"would take all positions over the ${max_total:.2f} cap"})
            targets = kept
        else:                                         # risk rule: scale everything DOWN, never up
            k = max_total / total
            targets = {c: v * k for c, v in targets.items()}

    # Lighter's minimum: a wanted position below it is not opened
    for c in list(targets):
        m = markets[c]
        amt = m.round_size(targets[c] / m.price)
        if not amt or not m.fits(amt):
            skipped.append({"coin": c, "why": f"wanted ${abs(targets[c]):.2f}, Lighter's smallest order "
                                             f"is ${m.min_order_usd():.2f}"})
            targets[c] = 0.0

    orders = []
    held = account.get("positions") or {}
    for c in sorted(set(targets) | set(held)):
        cur = float(held.get(c, 0.0))
        if c not in markets:
            skipped.append({"coin": c, "why": "position held but no market info: left alone"})
            continue
        m = markets[c]
        tgt = m.round_size(targets.get(c, 0.0) / m.price)
        if abs(tgt - cur) < 10 ** -m.size_decimals / 2:
            continue
        if cfg["sizing"] == "leverage" and cur and tgt and (tgt > 0) == (cur > 0):
            continue                                  # sized once when opened, then held as it is
        if cur and (tgt == 0 or (tgt > 0) != (cur > 0)):
            orders.append({"coin": c, "amount": -cur, "reduce_only": True, "why": "close"})
            cur = 0.0
            if tgt == 0:
                continue
        delta = m.round_size(tgt - cur)
        if not delta:
            continue
        reducing = cur and (delta > 0) != (cur > 0)
        if not m.fits(delta):
            what = "kept a little more than wanted" if reducing else "kept a little less than wanted"
            skipped.append({"coin": c, "why": f"change of ${abs(delta) * m.price:.2f} is below Lighter's "
                                             f"smallest order (${m.min_order_usd():.2f}): {what}"})
            continue
        orders.append({"coin": c, "amount": delta, "reduce_only": bool(reducing),
                       "why": "reduce" if reducing else ("open" if not cur else "add")})
    return {"targets": {c: round(v, 4) for c, v in targets.items() if v}, "orders": orders, "skipped": skipped,
            "equity_used": round(equity, 4), "max_total": max_total}


def stop_prices(cfg, account, markets, allowance_usd):
    """One protective stop per position so all of them together lose at most allowance_usd."""
    pos = {c: a for c, a in (account.get("positions") or {}).items() if c in markets and a}
    notional = sum(abs(a) * markets[c].price for c, a in pos.items())
    if not pos or notional <= 0:
        return [], None
    d = allowance_usd / notional
    if d < 0.002:
        return None, d            # no room left: caller closes everything
    out = []
    for c, a in pos.items():
        p = markets[c].price
        trig = p * (1 - d) if a > 0 else p * (1 + d)
        out.append({"coin": c, "amount": -a, "trigger": round(trig, markets[c].price_decimals)})
    return out, d


# ---------------------------------------------------------------- one run
def _close_all(ex, markets, account, out, why):
    res = [("cancel_all", ex.cancel_all())]
    for c, a in (account.get("positions") or {}).items():
        if a and c in markets:
            res.append((c, ex.market_order(c, -a, reduce_only=True)))
    log_event(out, "close_all", why=why, results=res)
    return res


def step(cfg, ex, state, out, daily=True, weights_fn=signal_weights, today=None, say=print):
    """One run. Returns a report dict. `ex` is a PaperExchange or LighterExchange."""
    t = today or now_utc()
    day = t.strftime("%Y-%m-%d")
    rep = {"utc": t.strftime("%Y-%m-%d %H:%M"), "mode": cfg["mode"], "exchange": ex.name, "orders": [],
           "skipped": [], "stops": [], "notes": []}
    cap = float(cfg["cap_usd"])
    markets = ex.markets()
    if hasattr(ex, "set_prices"):
        ex.set_prices({c: m.price for c, m in markets.items()})
    acc = ex.account()
    value = float(acc["value"])
    rep["value"] = round(value, 4)
    rep["positions"] = acc["positions"]

    # first run ever: remember the starting value
    if "start_value" not in state:
        state["start_value"] = round(min(value, cap), 4)
        state["start_date"] = day
    if state.get("day") != day:
        state["day"], state["day_start_value"] = day, round(value, 4)
        if state.get("paused") == "daily stop":
            state.pop("paused", None)
    rep["start_value"] = state["start_value"]
    rep["day_start_value"] = state["day_start_value"]

    # 1. safety
    if os.path.exists(settings.KILL_FILE) or state.get("kill_now"):
        state.pop("kill_now", None)
        rep["closed"] = _close_all(ex, markets, acc, out, "kill switch")
        state["halted"] = "kill switch"
        rep["notes"].append("Kill switch: closed every position, cancelled every order, stopped.")
        return _finish(ex, rep, state)
    if state.get("halted"):
        rep["notes"].append(f"Stopped ({state['halted']}). Nothing traded. To start again: RESUME.bat.")
        return _finish(ex, rep, state)
    if value > float(cfg["max_account_usd"]):
        rep["notes"].append(f"The account holds ${value:.2f}, more than max_account_usd "
                            f"(${float(cfg['max_account_usd']):.0f}). This bot is for a small separate "
                            "wallet: nothing traded.")
        return _finish(ex, rep, state)
    stop_line = state["start_value"] * (1 - float(cfg["total_stop_pct"]) / 100)
    if value <= stop_line:
        rep["closed"] = _close_all(ex, markets, acc, out, "total stop")
        state["halted"] = f"total stop: value ${value:.2f} at or below ${stop_line:.2f}"
        rep["notes"].append(f"Total stop: the account fell to ${value:.2f} (limit ${stop_line:.2f}). "
                            "Closed everything and stopped.")
        return _finish(ex, rep, state)
    daily_on = float(cfg["daily_loss_pct"]) > 0
    daily_usd = cap * float(cfg["daily_loss_pct"]) / 100
    lost_today = state["day_start_value"] - value
    if daily_on and lost_today >= daily_usd:
        if acc["positions"]:
            rep["closed"] = _close_all(ex, markets, acc, out, "daily stop")
        state["paused"] = "daily stop"
        rep["notes"].append(f"Daily stop: down ${lost_today:.2f} today (limit ${daily_usd:.2f}). "
                            "Flat until tomorrow's run.")
        return _finish(ex, rep, state)
    if daily_on and state.get("paused") == "daily stop":
        rep["notes"].append("Daily stop hit earlier today: flat until tomorrow.")
        return _finish(ex, rep, state)

    # 2-4. daily trading step
    if daily:
        if state.get("last_trade_day") == day:
            rep["notes"].append("Today's trading step already ran; safety check only.")
            daily = False
        else:
            weights, as_of, unit, note = weights_fn(cfg, today=t, say=say, units=state.get("funding_unit"))
            if unit:
                state["funding_unit"] = unit
            rep["signal_day"] = as_of
            if note:
                rep["notes"].append(note)
            if weights is None:
                daily = False
            else:
                p = plan(cfg, weights, acc, markets)
                rep.update(targets=p["targets"], skipped=p["skipped"], equity_used=p["equity_used"])
                ok = ex.cancel_all()
                if not ok.get("ok"):
                    rep["notes"].append(f"Could not cancel old orders ({ok.get('error')}): no trades today.")
                    return _finish(ex, rep, state)
                for o in p["orders"]:
                    r = ex.market_order(o["coin"], o["amount"], reduce_only=o["reduce_only"])
                    rep["orders"].append(dict(o, ok=r.get("ok"), error=r.get("error")))
                    log_event(out, "order", mode=cfg["mode"], **o, ok=r.get("ok"), error=r.get("error"))
                state["last_trade_day"] = day

    # hard cap on what is actually held (manual trades, partial fills, price moves)
    acc = ex.account()
    max_total = cap * float(cfg["max_notional_x"])
    held = {c: a for c, a in acc["positions"].items() if c in markets}
    notional = {c: abs(a) * markets[c].price for c, a in held.items()}
    limit = max_total * 1.10
    if cfg["sizing"] == "leverage":                   # a held position grows with the price: allow up to 3x the account
        limit = max(limit, 3.0 * float(acc["value"]))
    while sum(notional.values()) > limit and notional:
        c = max(notional, key=notional.get)
        r = ex.market_order(c, -held[c], reduce_only=True)
        rep["orders"].append({"coin": c, "amount": -held[c], "reduce_only": True,
                              "why": "over the cap: closed", "ok": r.get("ok"), "error": r.get("error")})
        notional.pop(c)
    acc = ex.account()

    # 5. protective stops for the rest of the day's loss allowance
    allowance = daily_usd - max(0.0, state["day_start_value"] - float(acc["value"]))
    if acc["positions"] and daily and daily_on:   # stops are placed by the daily step and stay on the exchange
        stops, d = stop_prices(cfg, acc, markets, allowance)
        if stops is None:
            rep["closed"] = _close_all(ex, markets, acc, out, "no loss allowance left today")
            state["paused"] = "daily stop"
        else:
            for s in stops:
                r = ex.stop_order(s["coin"], s["amount"], s["trigger"])
                rep["stops"].append(dict(s, ok=r.get("ok"), error=r.get("error")))
            rep["stop_distance_pct"] = round(d * 100, 2)
    acc = ex.account()
    rep["value"], rep["positions"] = round(float(acc["value"]), 4), acc["positions"]
    return _finish(ex, rep, state)


def _finish(ex, rep, state):
    rep["state"] = {k: state.get(k) for k in ("start_value", "start_date", "day_start_value", "halted", "paused",
                                               "last_trade_day")}
    return rep


# ---------------------------------------------------------------- summary
def summary_md(rep, cfg):
    v, s0 = rep.get("value", 0), rep.get("start_value") or 0
    lines = [f"Doom Bot 2.1 live runner, {rep['utc']} UTC, mode {rep['mode'].upper()}"
             + (" (no real orders)" if rep["mode"] != "live" else " (REAL MONEY)"), ""]
    lines.append(f"- Account value: ${v:.2f} (start ${s0:.2f}, "
                 f"{(v / s0 - 1) * 100 if s0 else 0:+.1f} % since {rep['state'].get('start_date')}; "
                 f"today {v - (rep.get('day_start_value') or v):+.2f} $)")
    pos = rep.get("positions") or {}
    lines.append("- Positions: " + (", ".join(f"{c} {a:+g}" for c, a in pos.items()) if pos else "none (in cash)"))
    if rep.get("signal_day"):
        tg = rep.get("targets") or {}
        lines.append(f"- Signal from {rep['signal_day']} close: "
                     + (", ".join(f"{c} ${x:.2f}" for c, x in tg.items()) if tg else
                        ("nothing big enough for Lighter (see Skipped)" if rep.get("skipped") else "nothing to hold")))
    for o in rep.get("orders") or []:
        lines.append(f"- Order {o['why']} {o['coin']} {o['amount']:+g}: "
                     + ("done" if o.get("ok") else f"FAILED ({o.get('error')})"))
    for s in rep.get("skipped") or []:
        lines.append(f"- Skipped {s['coin']}: {s['why']}")
    if rep.get("stops"):
        lines.append(f"- Protective stops ({rep.get('stop_distance_pct')} % away): "
                     + ", ".join(f"{s['coin']} at {s['trigger']}" + ("" if s.get("ok") else " FAILED")
                                 for s in rep["stops"]))
    for n in rep.get("notes") or []:
        lines.append(f"- {n}")
    st = rep["state"]
    daily_txt = f"daily stop {cfg['daily_loss_pct']} %" if float(cfg["daily_loss_pct"]) > 0 else "daily stop off"
    size_txt = (f"size {float(cfg['leverage']):g}x the account, " if cfg.get("sizing") == "leverage" else "")
    lines.append(f"- Limits: {', '.join(cfg.get('coins') or [])} only, {size_txt}cap ${float(cfg['cap_usd']):.0f}, {daily_txt}, "
                 f"total stop {cfg['total_stop_pct']} %. "
                 + (f"STOPPED: {st['halted']}" if st.get("halted") else "Running."))
    return "\n".join(lines) + "\n"


def save_report(rep, cfg, out):
    os.makedirs(out, exist_ok=True)
    md = summary_md(rep, cfg)
    with open(os.path.join(out, "daily_summary.md"), "w", encoding="utf-8") as f:
        f.write(md)
    path = os.path.join(out, "history.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc", "mode", "value", "positions", "orders", "skipped", "notes"])
        w.writerow([rep["utc"], rep["mode"], rep.get("value"), json.dumps(rep.get("positions")),
                    len(rep.get("orders") or []), len(rep.get("skipped") or []), " | ".join(rep.get("notes") or [])])
    write_json(os.path.join(out, "last_run.json"), rep)
    return md
