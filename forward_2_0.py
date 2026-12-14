"""
forward_2_0.py  -  Doom Bot 2.0: automatic paper tests for new ideas that pass (fake money).

This is the "test strategies without me running anything" part:

  1. Every night, nightly.py re-runs the 2.0 research (research_2_0.py) on the newest data.
  2. If one of the new ideas earns a paper test there (verdict "CANDIDATE" or "paper at
     half size", rules in RESEARCH_2_0.md section 4b), it gets its own $1,000 of fake money
     here from the next day on, by itself. You don't run anything.
  3. Its settings freeze on that day. Later research runs never change a running paper
     test; if the research later says "no edge", the dashboard says so next to it, and the
     paper account keeps running as the honest record.

Limits (fixed Dec 13 2026, before any real result):
  - at most 4 automatic paper accounts (the first 4 that pass);
  - "CANDIDATE" runs at 20 % yearly volatility, "paper at half size" at 10 %;
  - the H8 combo is not paper-tested here (its parts are);
  - only results from REAL data count; fake-data runs never start anything.

Real money never starts from here. That needs 3 months of paper and your own yes.

    python forward_2_0.py      update once and print where it stands
    (app.py updates it by itself once a day, after the daily candle closes)

Nothing here sends an order or uses a key. Prices: Binance public data.
"""
import json
import os

import pandas as pd

import config
import forward_1_9 as F
import panel
import portfolio_lab as L

FOLDER = os.path.join(config.RESULTS_DIR, "forward_2_0")
META = os.path.join(FOLDER, "meta.json")
SUMMARY = os.path.join(FOLDER, "summary.json")
RESEARCH = os.path.join(config.RESULTS_DIR, "research_2_0_summary.json")
START_CASH = 1000.0
MAX_ACCOUNTS = 4
SIZE = {"CANDIDATE": 0.20, "paper": 0.10}            # yearly volatility of the book
HEDGED_NAMES = {"funding_harvest"}                    # = research_2_0.HEDGED (1x, or 0.5x at half size)


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def new_passes(research, meta):
    """Ideas that earned a paper test in the newest REAL research run and are not running yet."""
    if not research or research.get("synthetic"):
        return []
    running = set((meta or {}).get("families", {}))
    out = []
    for r in research.get("rows", []):
        status = r.get("status") or ""
        key = "CANDIDATE" if status.startswith("CANDIDATE") else "paper" if status.startswith("paper") else None
        if key and r["name"] not in running:
            out.append((r, SIZE[key]))
    return out


def update_meta(today, say=print):
    """Add today's new passes (at most MAX_ACCOUNTS in all). Returns (meta, names added)."""
    meta = _read(META) or {"families": {}, "start_cash": START_CASH}
    research = _read(RESEARCH)
    added = []
    for r, vol in new_passes(research, meta):
        if len(meta["families"]) >= MAX_ACCOUNTS:
            break
        hedged = r["name"] in HEDGED_NAMES
        meta["families"][r["name"]] = {
            "family": r["name"], "settings": {}, "title": r.get("title", r["name"]),
            # a price-hedged book has no volatility target: it runs at a fixed size instead
            "target_vol": None if hedged else vol, "hedged": hedged,
            "gross": (1.0 if vol == SIZE["CANDIDATE"] else 0.5) if hedged else None,
            "oos_sharpe": r.get("sharpe"), "status_when_started": r.get("status"),
            "started": today.isoformat()}
        added.append(r["name"])
    if added:
        F._write(META, meta)
        say("2.0 paper test: started " + ", ".join(added) + " (fake money, settings frozen today).")
    return meta, added


def run(say=print, D=None):
    """Update every automatic paper account. D (optional) = a ready daily panel (tests use it)."""
    import research_2_0 as R                      # registers the 2.0 strategies in portfolio_lab
    today = pd.Timestamp.now(tz="UTC").floor("1D")
    meta, added = update_meta(today, say)
    fams = meta.get("families") or {}
    research = _read(RESEARCH) or {}
    if not fams:
        note = ("No new idea has earned a paper test yet. The nightly re-test checks again every week; "
                "anything that passes starts here by itself.")
        F._write(SUMMARY, {"status": "waiting", "note": note,
                           "updated": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")})
        return None
    old = _read(SUMMARY) or {}
    if D is None:
        coins = ((_read(F.META) or {}).get("coins") or panel.lighter_coins(say) or list(panel.COINS))
        if (not added and old.get("as_of") == f"{today - pd.Timedelta(days=1):%Y-%m-%d}"
                and not old.get("error") and set(old.get("families", {})) == set(fams)):
            return old                            # already up to date (the book only changes once a day)
        panel.top_up(coins, say)
        D = panel.to_daily(panel.load_hourly(coins, recent=True))
        D = {k: v.loc[v.index < today] for k, v in D.items()}        # whole days only
        D, _ = F.lighter_funding(D)
        R.attach_dvol(D, synthetic=False, say=say, download=False)   # the file the nightly run saved
    mins, min_source = F.min_orders(say)
    status_now = {r["name"]: r.get("status") for r in research.get("rows", [])}
    out, curves = {}, {}
    for name, info in fams.items():
        try:
            if info.get("hedged"):                # short perp + the coin held: only funding is left
                g = info.get("gross") or 0.5
                pnl, book = F.family_pnl(info, R.hedged_panel(D), transform=lambda w, g=g: w * g)
            else:
                pnl, book = F.family_pnl(info, D)
        except Exception as e:
            say(f"2.0 paper test: {name} failed this time ({type(e).__name__}: {e})")
            continue
        p = pnl.loc[pnl.index >= pd.Timestamp(info["started"])]
        eq = START_CASH * (1 + p).cumprod()
        st = L.stats(p) if len(p) > 2 else {"sharpe": None, "max_dd": 0.0}
        book = book[book.abs() > 0.001].sort_values()
        equity_now = float(eq.iloc[-1]) if len(eq) else START_CASH
        dollars = {c.replace("USDT", ""): round(abs(float(x)) * equity_now, 2) for c, x in book.items()}
        ret_pct = round(float(((1 + p).prod() - 1) * 100), 2) if len(p) else 0.0
        rng = F.normal_range(info.get("oos_sharpe"), info.get("target_vol"), len(p))
        now = status_now.get(name)
        out[name] = {"title": info.get("title", name), "started": info["started"], "days": int(len(p)),
                     "equity": round(equity_now, 2), "return_pct": ret_pct,
                     "normal_range": list(rng) if rng else None,
                     "verdict": ((f"earning {ret_pct / len(p) * 365:.1f} % a year so far, from funding only"
                                  if len(p) >= 7 else "too early to judge") if info.get("hedged")
                                 else F.range_verdict(ret_pct, rng, len(p)) or "too early to judge"),
                     "research_now": now, "research_changed": bool(now and now != info.get("status_when_started")),
                     "sharpe": st.get("sharpe"), "max_dd_pct": st.get("max_dd"),
                     "hedged": bool(info.get("hedged")),
                     "size": (f"{info.get('gross') or 0.5:g}x, price hedged" if info.get("hedged")
                              else f"{int(info['target_vol'] * 100)} % yearly volatility"),
                     "positions": {c.replace("USDT", ""): round(float(x), 3) for c, x in book.items()},
                     "gross_leverage": round(float(book.abs().sum()), 2), "dollars": dollars,
                     "too_small": [c for c, usd in dollars.items() if usd < mins.get(c, F.ASSUMED_MIN_ORDER)],
                     "ref_prices": {c.replace("USDT", ""): float(D["close"][c].iloc[-1]) for c in book.index}}
        curves[name] = eq
    if not out:
        F._write(SUMMARY, dict(old, error="every 2.0 paper account failed this time; see the log"))
        return None
    summary = {"status": "running", "updated": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
               "as_of": f"{D['close'].index[-1]:%Y-%m-%d}", "start_cash": START_CASH * len(out),
               "families": out, "min_order_source": min_source,
               "days": max(len(c) for c in curves.values())}
    F._write(SUMMARY, summary)
    say(f"2.0 paper test: {len(out)} automatic account(s) updated to {summary['as_of']}.")
    return summary


def summary():
    return _read(SUMMARY)


if __name__ == "__main__":
    s = run()
    print(json.dumps(s, indent=1, default=str) if s else (summary() or {}).get("note", "nothing yet"))
