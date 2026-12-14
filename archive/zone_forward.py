"""
zone_forward.py  -  the ZONE PAPER TEST (Doom Bot 1.7). Fake money, live prices.

    python zone_forward.py        (catch up and print where the tests stand;
                                   the dashboard service also runs it every hour)

Eighteen small tests run side by side, each with its own fake $1,000 split over
BTC, ETH and SOL:
    4H zones  or 15-minute zones
  x bot only  (the zones exactly as the bot finds them)
    or yours  (the bot's zones with your dashboard edits and deletes, plus the
               zones you drew, and nothing new while your Zones switch is off)
    or yours + agents (the same, but the Decider agent may halve the risk or
               stand aside; its history in results/agents/decider.jsonl is used)
  x 1 %, 2 % or 3 % risk per trade (leverage from risk, at least 5x or skip, at most 30x)

How it can catch up: the rules only look at finished candles and your edits
carry the time you made them, so each run replays everything since the start
date with the same rules. A laptop that was off loses nothing. The result is
the same as if it had run all along, except that stops are checked on
15-minute candles (not the order book).

Saved in results/zone_forward/: meta.json (start time), summary.json (what
the dashboard and the monthly report read), trades.csv.

It NEVER sends an order and needs NO API key.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import data
import zone_store
import zones

FOLDER = os.path.join(config.RESULTS_DIR, "zone_forward")
META = os.path.join(FOLDER, "meta.json")
SUMMARY = os.path.join(FOLDER, "summary.json")
TRADES = os.path.join(FOLDER, "trades.csv")
COINS = [("BTC", "BTCUSDT"), ("ETH", "ETHUSDT"), ("SOL", "SOLUSDT")]
RISKS = (1.0, 2.0, 3.0)
TIMEFRAMES = {"4H": 240, "15m": 15}
FINE_DAYS_BEFORE = 20          # 15-minute candles from this long before the start (to find 15m zones)


def now_iso():
    return pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds")


def _read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)


def candles(coin, symbol, start, say=print):
    """(hourly with funding, 15-minute candles) for one coin, finished candles only."""
    mid = data.lighter_market_id(coin)
    hourly = data.full_history(mid, symbol=symbol)
    now_ms = int(time.time() * 1000)
    a = int((start - pd.Timedelta(days=FINE_DAYS_BEFORE)).timestamp() * 1000)
    try:
        fine = data.lighter_candles(mid, "15m", a, now_ms)
        fine = fine[fine["time"] + pd.Timedelta(minutes=15) <= pd.Timestamp(now_ms, unit="ms", tz="UTC")]
    except Exception as e:
        say(f"zone test {coin}: no 15-minute candles from Lighter ({type(e).__name__}); using 1-hour candles")
        fine = pd.DataFrame()
    return hourly, fine.reset_index(drop=True)


def run(say=print, frames=None):
    """
    Replay all tests from the start date to now and save the summary.
    frames: {coin: (hourly, fine)} to use instead of downloading (tests).
    """
    meta = _read(META)
    if not meta:
        meta = {"started": now_iso(), "version": config.VERSION, "start_equity": config.START_EQUITY,
                "coins": [c for c, _ in COINS], "risks": list(RISKS), "min_leverage": zones.MIN_LEVERAGE,
                "max_leverage": zones.MAX_LEVERAGE}
        _write(META, meta)
        say(f"Zone paper test: first run, starting now ({meta['started'][:16]} UTC).")
    start = pd.Timestamp(meta["started"])
    log = zone_store.load()["log"]
    offs = zone_store.off_times(log)
    try:                                   # the Decider agent's risk level over time (agents.py)
        import agents
        agent_scale = agents.stand_aside_spans()
    except Exception:
        agent_scale = []
    tests, all_trades = {}, []
    for coin, symbol in COINS:
        try:
            hourly, fine = frames[coin] if frames else candles(coin, symbol, start, say)
        except Exception as e:
            say(f"zone test {coin}: skipped this time ({type(e).__name__}: {e})")
            continue
        fine_ok = len(fine) > 100
        for tf, minutes in TIMEFRAMES.items():
            if minutes < 60 and not fine_ok:
                continue                               # 15m zones need 15m candles
            bot = zones.find_zones(fine if minutes < 60 else hourly, minutes=minutes)
            yours = bot + zone_store.your_zones(coin, hourly, minutes, log)
            vers = zone_store.versions(coin, log)
            trade_on = fine if fine_ok else hourly
            for who, zs, v, off, sc in (("bot", bot, None, None, None), ("yours", yours, vers, offs, None),
                                        ("yours + agents", yours, vers, offs, agent_scale)):
                for risk in RISKS:
                    key = f"{tf} zones · {who} · {risk:g}%"
                    eq, tr, info = zones.simulate(zs, trade_on, hourly, risk_pct=risk, start=start,
                                                  minutes=minutes, versions=v, off_times=off, risk_scale=sc)
                    eq = eq[eq.index >= start]
                    t = tests.setdefault(key, {"timeframe": tf, "who": who, "risk_pct": risk,
                                               "coins": {}, "open": {}, "skipped": {}})
                    if len(eq):
                        t["coins"][coin] = eq
                    if info.get("open_now"):
                        t["open"][coin] = zones.open_position_info(info)
                    for k_, n_ in info.items():
                        if isinstance(n_, (int, np.integer)):
                            t["skipped"][k_] = t["skipped"].get(k_, 0) + int(n_)
                    if len(tr):
                        tr = tr.drop(columns=["i", "j"], errors="ignore").copy()
                        tr["coin"], tr["test"] = coin, key
                        all_trades.append(tr)
    out = {"started": meta["started"], "updated": now_iso(), "version": config.VERSION,
           "zones_on": zone_store.load()["zones_on"], "tests": []}
    trades = pd.concat(all_trades, ignore_index=True) if all_trades else pd.DataFrame()
    for key, t in tests.items():
        curves = list(t["coins"].values())
        row = {"test": key, "timeframe": t["timeframe"], "who": t["who"], "risk_pct": t["risk_pct"],
               "coins": list(t["coins"]), "open": t["open"], "skipped": t["skipped"],
               "return_pct": None, "max_dd_pct": None, "trades": 0, "win_pct": None, "series": []}
        if curves:
            idx = sorted(set().union(*[c.index for c in curves]))
            grid = pd.concat([c.reindex(idx).ffill().bfill() / c.iloc[0] for c in curves], axis=1).mean(axis=1)
            hourly_curve = grid.resample("1h").last().ffill()
            row["return_pct"] = round(float((grid.iloc[-1] - 1) * 100), 2)
            row["max_dd_pct"] = round(float((grid / grid.cummax() - 1).min() * 100), 2)
            step = max(1, len(hourly_curve) // 300)
            row["series"] = [{"time": int(ts.timestamp()), "value": round(float((v - 1) * 100), 3)}
                             for ts, v in hourly_curve.iloc[::step].items()]
        if len(trades):
            mine = trades[trades["test"] == key]
            done = mine[mine["reason"] != "still open"]
            row["trades"] = int(len(done))
            row["win_pct"] = round(float((done["pnl"] > 0).mean() * 100), 1) if len(done) else None
        out["tests"].append(row)
    out["tests"].sort(key=lambda r: (r["timeframe"], r["who"], r["risk_pct"]))
    if len(trades):
        os.makedirs(FOLDER, exist_ok=True)
        trades.sort_values("entry_time").to_csv(TRADES, index=False)
    _write(SUMMARY, out)
    return out


def summary():
    return _read(SUMMARY)


def recent_trades(n=30):
    if not os.path.exists(TRADES):
        return []
    tr = pd.read_csv(TRADES)
    return tr.tail(n).iloc[::-1].fillna("").to_dict("records")


def report_lines():
    """For monthly_report.py."""
    s = summary()
    lines = ["## Zone paper test (1.7: 4H and 15m zones; bot only, with your edits, and with your edits + agents)", ""]
    if not s:
        return lines + ["Not started yet. Run: python zone_forward.py", ""]
    lines.append(f"Running since {s['started'][:16].replace('T', ' ')} UTC. Zones switch: "
                 f"{'on' if s['zones_on'] else 'off'}.")
    lines.append("")
    lines.append("| test | return % | worst drop % | trades | winners % |")
    lines.append("|---|---|---|---|---|")
    for r in s["tests"]:
        lines.append(f"| {r['test']} | {r['return_pct']} | {r['max_dd_pct']} | {r['trades']} | {r['win_pct']} |")
    lines += ["", "Read nothing into it before 30 days and 30 trades.", ""]
    return lines


if __name__ == "__main__":
    res = run()
    print()
    for line in report_lines():
        print(line)
