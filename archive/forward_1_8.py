"""
forward_1_8.py  -  Doom Bot 1.8 paper test (fake money) of the strategies that passed.

After research_1_8.py, results/picks_1_8.json lists the families that passed
and their frozen settings. This test runs all of them together, each with an
equal share of risk, on new hours as they arrive, from the day it starts.

    python forward_1_8.py            update once and print where it stands
    (the dashboard and forward_test.py --catch-up also update it, about once an hour)

Why "catch-up" is free here: every strategy only ever looks at candles that
had already closed, so recomputing the test from its start day gives exactly
what a bot running all along would have done. A laptop that was off for a
week loses nothing.

The settings are frozen on the first run (saved in results/forward_1_8/meta.json).
A later research run does NOT change a running test; delete that folder to
start a new test with new picks.

Nothing here sends an order or uses a key. Prices: Binance public data.
"""
import json
import os

import numpy as np
import pandas as pd

import config
import panel
import portfolio_lab as L

FOLDER = os.path.join(config.RESULTS_DIR, "forward_1_8")
META = os.path.join(FOLDER, "meta.json")
SUMMARY = os.path.join(FOLDER, "summary.json")
PICKS = os.path.join(config.RESULTS_DIR, "picks_1_8.json")
START_CASH = 1000.0


def _read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)


def start_or_load():
    meta = _read(META)
    if meta:
        return meta
    picks = _read(PICKS)
    if not picks or not picks.get("families") or picks.get("synthetic"):
        return None
    meta = {"started": pd.Timestamp.now(tz="UTC").floor("1D").isoformat(),
            "families": picks["families"], "start_cash": START_CASH}
    _write(META, meta)
    return meta


def family_pnl(name, settings, D, H):
    func, _, freq, _ = L.FAMILIES[name]
    P, per_year = (D, L.DAY) if freq == "daily" else (H, L.HOUR)
    w = func(P, **settings)
    r = L.run(w, P, per_year)
    pnl = r["pnl"]
    if per_year == L.HOUR:
        pnl = (1 + pnl).groupby(pnl.index.floor("1D")).prod() - 1
    return pnl, r["weights"].iloc[-1]          # what it holds from now (share of the account per coin)


def run(say=print):
    meta = start_or_load()
    if not meta:
        _write(SUMMARY, {"status": "waiting", "note": "No 1.8 strategy has passed yet. Run python research_1_8.py first."})
        say("1.8 paper test: nothing to test yet (no passing strategy in results/picks_1_8.json).")
        return None
    fams = meta["families"]
    coins = list(panel.COINS)
    panel.top_up(coins, say)
    need_hourly = any(v.get("freq") == "hourly" for v in fams.values())
    h = panel.load_hourly(coins, recent=True)
    D = panel.to_daily(h)
    today = pd.Timestamp.now(tz="UTC").floor("1D")
    D = {k: v.loc[v.index < today] for k, v in D.items()}           # whole days only
    H = L.hourly_panel(h) if need_hourly else None
    if H is not None:
        H = {k: v.loc[v.index < today] for k, v in H.items()}

    start = pd.Timestamp(meta["started"])
    parts, books = {}, {}
    for name, info in fams.items():
        try:
            pnl, book = family_pnl(name, info["settings"], D, H)
            parts[name] = pnl.loc[pnl.index >= start]
            books[name] = book
        except Exception as e:
            say(f"1.8 paper test: {name} failed this time ({type(e).__name__}: {e})")
    if not parts:
        return None
    mix = pd.concat(parts, axis=1).fillna(0.0).mean(axis=1)            # equal risk: each is at 20 % vol
    eq = START_CASH * (1 + mix).cumprod()
    st = L.stats(mix) if len(mix) > 2 else {"sharpe": None, "max_dd": 0.0}
    book = (pd.concat(books, axis=1).fillna(0.0).mean(axis=1) if books else pd.Series(dtype=float))
    book = book[book.abs() > 0.001].sort_values()
    summary = {
        "status": "running", "started": meta["started"], "updated": pd.Timestamp.now(tz="UTC").isoformat(),
        "days": int(len(mix)), "equity": round(float(eq.iloc[-1]), 2) if len(eq) else START_CASH,
        "return_pct": round(float((eq.iloc[-1] / START_CASH - 1) * 100), 2) if len(eq) else 0.0,
        "sharpe": st.get("sharpe"), "max_dd_pct": st.get("max_dd"),
        "families": {n: {"return_pct": round(float(((1 + p).prod() - 1) * 100), 2), "settings": fams[n]["settings"]}
                     for n, p in parts.items()},
        "positions": {c.replace("USDT", ""): round(float(x), 3) for c, x in book.items()},
        "gross_leverage": round(float(book.abs().sum()), 2),
        "equity_curve": [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in eq.items()][-400:],
    }
    _write(SUMMARY, summary)
    say(f"1.8 paper test: {summary['days']} days, {summary['return_pct']} %, "
        f"leverage {summary['gross_leverage']}x across {len(summary['positions'])} coins.")
    return summary


def summary():
    return _read(SUMMARY)


if __name__ == "__main__":
    s = run()
    if s:
        print(json.dumps({k: v for k, v in s.items() if k != "equity_curve"}, indent=1))
