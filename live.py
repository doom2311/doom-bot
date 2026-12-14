"""
live.py  -  Doom Bot 2.0: everything the dashboard shows, in one answer.

The page asks for this (or gets it pushed every few seconds). It only READS files
that the paper tests and the nightly re-test write, plus live prices from Binance's
public price list. It never trades and never needs a key.

Shown, in this order:
  positions   every open paper position right now, with live profit or loss
  accounts    each paper test's fake money so far
  signals     the signal-strength bar and the similar-days forecast per coin
  autotest    the automatic re-test: when it last ran, what it found
  feeds       is each data source working?
"""
import json
import os
import threading
import time
from datetime import datetime, timezone

import requests

import config

RES = config.RESULTS_DIR
PRICE_URL = "https://fapi.binance.com/fapi/v1/ticker/price"     # one call = every coin's last price

# The paper tests shown on the page. The 1.7 tests also run at the other sizes;
# those are listed under "other sizes" only.
FAMILY_TEXT = {
    "max_breakout_half": ("New-high buyer, half size",
                          "Buys coins that close at a new 10, 20 or 50-day high. Checks once a day at 00:00 UTC."),
    "tsmom_28_5_half": ("28-day trend, half size",
                        "Holds coins that rose over the last 28 days, sized so calm coins get more."),
}
TRACK_MAIN = {"1.7 funding 2%": ("Funding mix, 2 % risk per trade",
                                 "BTC, ETH and SOL. Trades when price and funding agree; every trade has a stop."),
              "1.7 trendline 3%": ("Trendline breaks, 3 % risk per trade",
                                   "BTC, ETH and SOL. Trades breaks of drawn trendlines; every trade has a stop.")}

_lock = threading.Lock()
_prices = {"at": 0.0, "px": {}, "ok": False, "note": "not read yet"}
RETRY_AFTER_FAIL = 30   # seconds to wait after a failed price read
_fetching = False       # True while a background price read is running


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _read_prices(max_age):
    """Ask Binance for every futures price once and store the answer. Runs in the background."""
    global _fetching
    try:
        r = requests.get(PRICE_URL, timeout=4)
        r.raise_for_status()
        px = {row["symbol"][:-4]: float(row["price"]) for row in r.json() if row["symbol"].endswith("USDT")}
        new = {"at": time.time(), "px": px, "ok": True, "note": ""}
    except Exception as e:
        # Wait RETRY_AFTER_FAIL seconds before asking again, so a slow or dead price
        # feed is not asked again and again. Old prices are kept but marked not live.
        new = dict(_prices, at=time.time() + RETRY_AFTER_FAIL - max_age, ok=False,
                   note=f"live prices not available ({type(e).__name__}), trying again soon")
    with _lock:
        _prices.update(new)
        _fetching = False


def live_prices(max_age=5, wait=False):
    """{coin: last price} for every Binance futures coin, at most about 5 seconds old.

    The dashboard never waits for Binance: if the stored prices are older than
    max_age, a background thread asks for new ones and this returns the stored
    ones straight away. Only the very first read (nothing stored yet), or
    wait=True, waits up to 6 seconds for the answer.
    """
    global _fetching
    with _lock:
        start = time.time() - _prices["at"] >= max_age and not _fetching
        if start:
            _fetching = True
        first = _prices["at"] == 0.0
    if start:
        t = threading.Thread(target=_read_prices, args=(max_age,), daemon=True)
        t.start()
        if wait or first:
            t.join(6)
    with _lock:
        return dict(_prices)


# ---------------------------------------------------------------
# Open positions
# ---------------------------------------------------------------
def positions_1_9(px, folder="forward_1_9"):
    """The 1.9 paper test holds a daily book: each coin gets a share of the account,
    reset once a day at 00:00 UTC. Entry = the price it was last reset at.
    The 2.0 automatic paper tests (folder forward_2_0) work the same way."""
    s = read(os.path.join(RES, folder, "summary.json")) or {}
    rows, accounts = [], []
    for name, f in (s.get("families") or {}).items():
        title, about = FAMILY_TEXT.get(name, (f.get("title") or name, ""))
        if folder == "forward_2_0":
            title = f"New idea: {title}"
            about = (f"Started by itself on {str(f.get('started'))[:10]} after passing the nightly research"
                     f" ({f.get('size')}). Fake money.")
            if f.get("research_changed"):
                about += f" The latest research now says: {f.get('research_now')}."
        if f.get("hedged"):
            about += (" Each coin is held twice: short on the perp and bought as the coin itself,"
                      " so price moves cancel and the profit is the funding longs pay. The account"
                      " value updates once a day.")
        held = 0
        for coin, w in (f.get("positions") or {}).items():
            usd = (f.get("dollars") or {}).get(coin, 0.0)
            ref = (f.get("ref_prices") or {}).get(coin)
            now = px.get(coin)
            side = 1 if w > 0 else -1
            pnl = side * usd * (now / ref - 1) if (ref and now) else None
            if f.get("hedged"):                   # short perp + the coin held: price moves cancel,
                rows.append({"test": title, "coin": coin, "side": "hedged",   # the profit is funding
                             "size_usd": round(usd, 2), "leverage": round(abs(w), 2), "entry": ref, "now": now,
                             "pnl_usd": None, "pnl_pct": None, "since": f"{s.get('as_of')} close",
                             "stop": None, "too_small": coin in (f.get("too_small") or [])})
                held += 1
                continue
            rows.append({"test": title, "coin": coin, "side": "long" if side > 0 else "short",
                         "size_usd": round(usd, 2), "leverage": round(abs(w), 2), "entry": ref, "now": now,
                         "pnl_usd": round(pnl, 2) if pnl is not None else None,
                         "pnl_pct": round(pnl / usd * 100, 2) if (pnl is not None and usd) else None,
                         "since": f"{s.get('as_of')} close", "stop": None,
                         "too_small": coin in (f.get("too_small") or [])})
            held += 1
        start = (s.get("start_cash") or 0) / max(1, len(s.get("families") or {})) or None
        accounts.append({"name": title, "about": about, "start": start, "equity": f.get("equity"),
                         "return_pct": f.get("return_pct"), "days": f.get("days", s.get("days")),
                         "started": f.get("started") or s.get("started"),
                         "verdict": f.get("verdict") or "too early to judge", "normal_range": f.get("normal_range"),
                         "max_dd_pct": f.get("max_dd_pct"), "open": held,
                         "lev_total": f.get("gross_leverage")})
    status = s.get("status") or "waiting"
    note = s.get("note") if status != "running" else s.get("rank_note")
    return rows, accounts, {"status": status, "note": note, "updated": s.get("updated")}


def _track_rows(track, px, title):
    import forward_test
    folder = forward_test.paths(track)[0]
    rows = []
    for coin, _ in forward_test.COINS:
        st = read(os.path.join(folder, f"{coin}_state.json")) or {}
        side, units = st.get("side") or 0, st.get("units") or 0.0
        if not side or not units:
            continue
        entry, now = st.get("entry_price"), px.get(coin)
        size = units * (now or entry)
        pnl = side * units * (now - entry) if now and entry else None
        rows.append({"test": title, "coin": coin, "side": "long" if side > 0 else "short",
                     "size_usd": round(size, 2), "leverage": st.get("leverage"), "entry": entry, "now": now,
                     "pnl_usd": round(pnl, 2) if pnl is not None else None,
                     "pnl_pct": round(pnl / (units * entry) * 100, 2) if (pnl is not None and entry) else None,
                     "since": st.get("entry_time"), "stop": st.get("stop"), "too_small": False})
    return rows


def positions_1_7(px):
    import forward_test
    rows, accounts, others = [], [], []
    for track in forward_test.TRACKS:
        if not track.startswith("1.7 "):
            continue
        s = forward_test.summary(track)
        if track in TRACK_MAIN:
            title, about = TRACK_MAIN[track]
            rows += _track_rows(track, px, title)
            accounts.append({"name": title, "about": about,
                             "start": (s or {}).get("start_equity"),
                             "equity": None if not s or s.get("portfolio_pct") is None else
                             round(s["start_equity"] * (1 + s["portfolio_pct"] / 100), 2),
                             "return_pct": (s or {}).get("portfolio_pct"), "days": (s or {}).get("days"),
                             "started": (s or {}).get("started"), "trades": (s or {}).get("trades"),
                             "win_pct": (s or {}).get("win_pct"), "max_dd_pct": (s or {}).get("max_dd_pct"),
                             "verdict": None if s else "not started yet", "open": None})
        elif s:
            others.append({"name": track.replace("1.7 ", ""), "return_pct": s.get("portfolio_pct"),
                           "trades": s.get("trades")})
    for a in accounts:
        a["open"] = sum(1 for r in rows if r["test"] == a["name"])
    return rows, accounts, others


# ---------------------------------------------------------------
# Signals, automatic re-test, feeds
# ---------------------------------------------------------------
def signals_view():
    n = read(os.path.join(RES, "nightly_2_0.json")) or {}
    snap = n.get("signals") or {}
    fc = n.get("forecast_today") or {}
    check = n.get("forecast_check") or {}
    skill = bool(check.get("has_skill"))
    rows = []
    for coin, v in (snap.get("coins") or {}).items():
        f = fc.get(coin) or {}
        rows.append({"coin": coin, "strength_pct": v["strength_pct"], "checks": v["checks"],
                     "p_up": f.get("p_up") if skill else None,
                     "range": [f.get("low_pct"), f.get("high_pct")] if f else None,
                     "median_pct": f.get("median_pct")})
    rows.sort(key=lambda r: -r["strength_pct"])
    sc = n.get("strength_check") or {}
    # the one headline bar: how much of the whole market's trend checks say up
    overall = round(sum(r["strength_pct"] for r in rows) / len(rows)) if rows else None
    strong = [r["coin"] for r in rows if r["strength_pct"] >= 83]          # 5 or 6 of 6 checks up
    return {"day": snap.get("day"), "coins": rows,
            "overall_pct": overall, "strong_coins": strong,
            "strength_note": sc.get("plain") or "Not tested yet: the first automatic re-test fills this in.",
            "forecast_note": check.get("plain") or "Not tested yet: the first automatic re-test fills this in.",
            "forecast_skill": skill, "forecast_detail": {k: check.get(k) for k in ("before", "last_12_months")}
            if check.get("status") == "tested" else None}


def news_view():
    """Next big US news and how BTC usually moved after it (from event_odds.py, run nightly).
    The hours-away count is worked out now, so it stays right between nightly runs."""
    n = read(os.path.join(RES, "nightly_2_0.json")) or {}
    e = n.get("event_odds") or {}
    if not e:
        return {"ready": False, "plain": "Not measured yet: the first automatic re-test fills this in."}
    import event_odds
    now = datetime.now(timezone.utc)
    nxt = []
    for x in e.get("next") or []:
        t = datetime.fromisoformat(x["time"])
        hours = (t - now).total_seconds() / 3600
        if hours > -24:
            nxt.append(dict(x, hours_away=round(hours, 1)))
    kinds = e.get("kinds") or {}
    first = nxt[0] if nxt else None
    usual = (kinds.get(first["kind"]) or {}) if first else {}
    return {"ready": True, "plain": event_odds.plain(kinds, nxt), "next": nxt[:4],
            "usual": {h: usual.get(h) for h in ("h4", "h24")} if usual else None,
            "measured": e.get("made"), "data_to": e.get("data_to")}


def autotest_view():
    import autorun
    n = read(os.path.join(RES, "nightly_2_0.json")) or {}
    rows = []
    try:
        import verdict_1_9
        final = verdict_1_9.compute() or {}
        prog = read(os.path.join(RES, "research_1_9_progress.json")) or {}
        for name, v in final.items():
            p = prog.get(name) or {}
            rows.append({"name": name, "status": v.get("status"),
                         "sharpe": (p.get("oos") or {}).get("sharpe"),
                         "holdout_sharpe": (p.get("holdout") or {}).get("sharpe"),
                         "holdout_pct": (p.get("holdout") or {}).get("total")})
    except Exception as e:
        rows = [{"name": "1.9 verdict", "status": f"could not read ({type(e).__name__})"}]
    r20 = read(os.path.join(RES, "research_2_0_summary.json")) or {}
    return {"state": autorun.status["nightly"], "last_finished": n.get("finished"), "data_to": n.get("data_to"),
            "minutes": n.get("minutes"), "steps": n.get("steps") or {},
            "last_full_research": n.get("last_full_research"),
            "research_1_9": rows, "research_2_0": r20}


def feeds_view(prices):
    rows = [{"feed": "Live prices (Binance public price list)", "ok": prices["ok"],
             "note": prices["note"] or "every 5 seconds while the page is open"}]
    import autorun
    p = autorun.status["paper"]
    rows.append({"feed": "Paper tests (funding mix, trendlines)", "ok": p["state"] in ("running", "catching up"),
                 "note": f"{p['state']}: {p['note']}" if p.get("note") else p["state"]})
    try:
        import side_jobs
        j = side_jobs.status.get("1.9 test")
        rows.append({"feed": "1.9 paper test (updates hourly)", "ok": None if not j else j["ok"],
                     "note": "waiting for its first hourly update" if not j else (j["note"] or f"last {j['last']}")})
    except Exception:
        pass
    try:
        import orderbook
        st = orderbook.status
        rows.append({"feed": "Crypto.com order book (every minute)",
                     "ok": (st.get("ok", 0) > 0 and not st.get("note")) if st.get("last") else None,
                     "note": st.get("note") or f"{st.get('ok', 0)} snapshots since app.py started"})
    except Exception as e:
        rows.append({"feed": "Crypto.com order book", "ok": False, "note": str(e)[:150]})
    try:
        import coin_rank
        import panel
        v = coin_rank.view([c.replace("USDT", "") for c in panel.COINS])
        ok, note = v["status"].get("ok"), v["status"].get("note")
        if ok is None and v.get("day"):
            age = (datetime.now(timezone.utc).date() - datetime.strptime(v["day"], "%Y-%m-%d").date()).days
            ok, note = age <= 2, ("" if age <= 2 else f"last saved reading is {age} days old")
        out = v.get("outside_top") or []
        rows.append({"feed": "CoinGecko coin ranks (daily)", "ok": ok,
                     "note": note or (f"outside the top {v['top']}: {', '.join(out)}" if out
                                      else f"all our coins are in the top {v['top']}")})
    except Exception as e:
        rows.append({"feed": "CoinGecko coin ranks", "ok": False, "note": str(e)[:150]})
    return rows


def view(log_lines=()):
    prices = live_prices()
    px = prices["px"]
    p19, a19, s19 = positions_1_9(px)
    p20, a20, s20 = positions_1_9(px, folder="forward_2_0")
    p17, a17, others = positions_1_7(px)
    positions = p19 + p20 + p17
    known = [r["pnl_usd"] for r in positions if r["pnl_usd"] is not None]
    # no live price for any row: say "unknown" (None) instead of a made-up $0.00
    total_pnl = round(sum(known), 2) if known else None
    return {"bot": f"{config.BOT_NAME} {config.VERSION}",
            "now": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "prices_ok": prices["ok"], "prices": px,
            "positions": positions, "open_pnl_usd": total_pnl,
            "accounts": a19 + a20 + a17, "other_sizes": others, "paper_1_9": s19, "paper_2_0": s20,
            "signals": signals_view(), "news": news_view(), "autotest": autotest_view(),
            "feeds": feeds_view(prices), "log": list(log_lines)[-60:]}
