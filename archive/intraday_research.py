"""
intraday_research.py  -  Doom Bot 1.4: trades that last a few minutes up to ONE day.

    python intraday_research.py

What it tests (everything was fixed BEFORE seeing any result):
  5 ideas (see intraday.py); ideas a) to d) always close within the day
    a) intraday momentum        b) session opening-range breakouts
    c) time-of-day effects      d) drift around funding payments
    e) doom_mix with three one-day limits: no cap, a hard 24h close, and the
       "24h review" (after 24h: close, unless the trade already reached its
       booking point; then keep it at most 3x leverage, stop unchanged)
  x 3 ways of booking profit (none / book part at 1R / book part at 2R;
    the stop is never moved)
  x the fund guard on and off (daily loss limit, losing-streak pause,
    drawdown throttle, liquidation buffer, funding check, news blackout)

Every idea uses the same walk-forward test and the same gate as all
earlier versions, with Lighter's costs (spread, slippage, 300 ms delay,
funding). Anything that passes on BTC is checked again on ETH.
Idea (e) is also run as the 3-coin portfolio (BTC, ETH, SOL) and
compared with the normal doom_mix portfolio, to show what the 24-hour
limit costs.

Results: results/intraday_research.md and .json (also in the monthly report).
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import data
import intraday
import portfolio
from backtester import stats
from run_backtest import verdict
from walkforward import walk_forward, benchmark

OUT = config.RESULTS_DIR
TRIED_BEFORE_1_4 = 197                 # every setting tried in versions 1.0 to 1.3.1
START_1M = "2023-01"                   # 1-minute history (for the 15-minute candles)
PORTFOLIO_VARIANTS = len(intraday.HOLD) * len(intraday.BOOKING) * len(intraday.GUARD)   # 3-coin doom_mix portfolios


def fifteen_minute(m1, h1):
    """15-minute candles from 1-minute ones, with the funding payments from the 1h history."""
    m = m1.set_index("time")
    q = m.resample("15min", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    q["volume"] = 0.0
    fr = h1.set_index("time")["funding_rate"]
    q["funding_rate"] = fr.reindex(q.index).fillna(0.0).values
    return q.reset_index()


def hold_hours(trades):
    if trades is None or not len(trades) or "exit_time" not in trades:
        return 0.0, 0.0
    h = (pd.to_datetime(trades["exit_time"]) - pd.to_datetime(trades["entry_time"])).dt.total_seconds() / 3600
    return round(float(h.mean()), 1), round(float(h.max()), 1)


def test_variant(df, name, timeframe, spot_sharpe, sizing=None):
    """Walk-forward one idea/booking/guard variant at normal, zero and double costs."""
    sizing = sizing or {}
    wf = walk_forward(df, name, timeframe=timeframe, **sizing)
    free = walk_forward(df, name, timeframe=timeframe, cost_multiplier=0.0, chosen=wf["picks"], **sizing)
    dbl = walk_forward(df, name, timeframe=timeframe, cost_multiplier=2.0, chosen=wf["picks"], **sizing)
    label, checks = verdict(wf["stats"], dbl["stats"], wf["windows"], spot_sharpe)
    tr = wf["trades"]
    days = max((df["time"].iloc[-1] - df["time"].iloc[0]).days, 1)
    test_days = len(wf["windows"]) * config.TEST_DAYS or days
    avg_h, max_h = hold_hours(tr)
    booked = float(tr["booked_fraction"].notna().mean() * 100) if len(tr) and "booked_fraction" in tr else 0.0
    up = sum(w["test_return_pct"] > 0 for w in wf["windows"])
    return wf, {
        "stats": wf["stats"], "verdict": label, "checks": checks,
        "zero_cost_return_pct": free["stats"]["net_return_pct"],
        "double_cost_return_pct": dbl["stats"]["net_return_pct"],
        "windows_profitable": f"{up}/{len(wf['windows'])}",
        "trades_per_day": round(len(tr) / test_days, 2),
        "avg_hold_hours": avg_h, "max_hold_hours": max_h,
        "booked_pct_of_trades": round(booked, 1),
        "spot_sharpe": spot_sharpe,
    }


def load(say):
    """1h history for BTC, ETH, SOL and 15-minute candles for BTC and ETH."""
    markets, skipped = portfolio.load_markets(say=say)
    m15 = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        if sym not in markets:
            continue
        try:
            data.download_binance_1m(sym, START_1M, say=lambda *a: None)
        except Exception as e:
            say(f"  could not download new 1-minute months for {sym} ({type(e).__name__}); using what is here")
        try:
            m15[sym] = fifteen_minute(data.load_1m(sym, START_1M), markets[sym])
        except Exception as e:
            say(f"  no 15-minute candles for {sym}: {e}")
    return markets, m15, skipped


def candles_for(idea, sym, markets, m15):
    tf = intraday.TIMEFRAMES[idea]
    return (m15.get(sym) if tf == "15m" else markets.get(sym)), tf


def run(markets=None, m15=None, say=print):
    intraday.register()
    if markets is None:
        markets, m15, _ = load(say)
    m15 = m15 or {}
    spot = {}

    def spot_sharpe(df, tf, key):
        if key not in spot:
            b = benchmark(df.assign(funding_rate=0.0), timeframe=tf)
            spot[key] = b["stats"]["sharpe"] if b else None
        return spot[key]

    # ---------- 1) every idea x booking x guard on BTC, fixed 1x (the gate's size) ----------
    rows, equities = [], {}
    say(f"\nBTC at fixed 1x, Lighter costs, walk-forward.")
    say(f"{'idea | (limit) | booking | guard':52}{'Sharpe':>7}{'ret%':>10}{'maxDD%':>8}{'2x cost%':>11}"
        f"{'win+':>7}{'tr/day':>7}{'hold h':>7}  verdict")
    for idea, booking, guard, hold in intraday.all_variants():
                df, tf = candles_for(idea, "BTCUSDT", markets, m15)
                if df is None:
                    say(f"  {idea}: no {tf} BTC candles, skipped")
                    continue
                sp = spot_sharpe(df, tf, ("BTCUSDT", tf))
                name = intraday.variant(idea, booking, guard, hold)
                t0 = time.time()
                wf, r = test_variant(df, name, tf, sp)
                equities[name] = wf["equity"]
                r.update(idea=idea, hold=hold, booking=booking, guard=guard, coin="BTCUSDT", timeframe=tf,
                         eth=None, name=name)
                s = r["stats"]
                say(f"{name:52}{s['sharpe']:>7}{s['net_return_pct']:>10}{s['max_drawdown_pct']:>8}"
                    f"{r['double_cost_return_pct']:>11}{r['windows_profitable']:>7}{r['trades_per_day']:>7}"
                    f"{r['avg_hold_hours']:>7}  {r['verdict']}  ({time.time() - t0:.0f}s)")
                if r["max_hold_hours"] > 24.01 and hold in (None, "24h close"):
                    say(f"  WARNING: a trade was held {r['max_hold_hours']} hours (limit 24)")
                rows.append(r)

    # ---------- 2) ETH check for anything that passed on BTC ----------
    for r in rows:
        if r["verdict"] != "EDGE":
            continue
        df, tf = candles_for(r["idea"], "ETHUSDT", markets, m15)
        if df is None:
            r["eth"] = {"verdict": "NOT RUN (no ETH data)"}
            continue
        _, e = test_variant(df, r["name"], tf, spot_sharpe(df, tf, ("ETHUSDT", tf)))
        r["eth"] = {"verdict": e["verdict"], "sharpe": e["stats"]["sharpe"],
                    "net_return_pct": e["stats"]["net_return_pct"],
                    "max_drawdown_pct": e["stats"]["max_drawdown_pct"]}
        say(f"  ETH check {r['name']}: {e['verdict']} "
            f"(Sharpe {e['stats']['sharpe']})")

    # ---------- 3) idea (e) as the 3-coin portfolio: what does the 24-hour limit cost? ----------
    port = portfolio_compare(markets, say)

    # ---------- summary ----------
    tried = TRIED_BEFORE_1_4 + intraday.SETTINGS_COUNT + (PORTFOLIO_VARIANTS if port else 0)
    passed = [r for r in rows if r["verdict"] == "EDGE" and (r["eth"] or {}).get("verdict") == "EDGE"]
    port_passed = [p for p in (port or {}).get("results", []) if p["verdict"] == "EDGE"]
    guard_effect = compare(rows, "guard", "guard off", "guard on")
    booking_effect = {b: compare(rows, "booking", "no booking", b) for b in ("book at 1R", "book at 2R")}
    hold_effect = {h: compare(rows, "hold", "no cap", h) for h in ("24h close", "24h review")}
    months = monthly_rows(rows, equities, port)
    if passed or port_passed:
        ranked = sorted([(r["stats"]["sharpe"], "BTC+ETH " + r["name"]) for r in passed] +
                        [(p["stats"]["sharpe"], "3-coin portfolio " + p["variant"]) for p in port_passed], reverse=True)
        names = [n for _, n in ranked[:3]] + ([f"and {len(ranked) - 3} more"] if len(ranked) > 3 else [])
        msg = (f"PASSED: {', '.join(names)}. {tried} settings tried in total across all versions, "
               f"so this is a lead to forward test with fake money, not proof.")
    else:
        msg = (f"No 1-day idea passed the gate on BTC and ETH after costs. {tried} settings tried in "
               f"total across all versions.")
    return {"tested_at": time.strftime("%Y-%m-%d %H:%M"), "version": f"{config.BOT_NAME} {config.VERSION}",
            "rows": rows, "portfolio": port, "guard_effect": guard_effect, "booking_effect": booking_effect,
            "hold_effect": hold_effect,
            "monthly": months, "tried_total": tried, "message": msg,
            "passed": [r["name"] for r in passed],
            "guard_values": {k: getattr(config, k) for k in dir(config) if k.startswith("GUARD_")}}


def portfolio_compare(markets, say):
    """doom_mix on 3 coins (risk 1 %, cap 5x) under each one-day limit, booking way and guard setting."""
    if len(markets) < 2:
        say("\nPortfolio comparison skipped: fewer than 2 markets.")
        return None
    mk = portfolio.align({k: v for k, v in markets.items() if k in portfolio.COINS})
    bounds = portfolio.window_bounds(mk)
    sizing = portfolio.SLEEVE_SIZING
    basket, _ = portfolio.combine({k: benchmark(v.assign(funding_rate=0.0))["equity"] for k, v in mk.items()}, bounds)
    b = stats(basket, pd.DataFrame(), config.TIMEFRAME)

    def one(name):
        wf = {k: walk_forward(v, name, **sizing) for k, v in mk.items()}
        dbl = {k: walk_forward(v, name, cost_multiplier=2.0, chosen=wf[k]["picks"], **sizing) for k, v in mk.items()}
        eq, win = portfolio.combine({k: w["equity"] for k, w in wf.items()}, bounds)
        eq2, _ = portfolio.combine({k: w["equity"] for k, w in dbl.items()}, bounds)
        trades = pd.concat([w["trades"] for w in wf.values()], ignore_index=True)
        p, p2 = stats(eq, trades, config.TIMEFRAME), stats(eq2, trades, config.TIMEFRAME)
        label, checks = verdict(p, p2, [{"test_return_pct": x} for x in win], b["sharpe"])
        avg_h, max_h = hold_hours(trades)
        kept = int(trades["reviewed"].fillna(False).astype(bool).sum()) if "reviewed" in trades else 0
        return eq, {"variant": name, "stats": p, "double_cost_return_pct": p2["net_return_pct"],
                    "windows_profitable": f"{sum(x > 0 for x in win)}/{len(win)}", "verdict": label,
                    "checks": checks, "avg_hold_hours": avg_h, "max_hold_hours": max_h,
                    "kept_past_24h": kept, "trades": int(len(trades))}

    say(f"\n3-coin doom_mix portfolio ({', '.join(mk)}), risk {sizing['risk_pct']:g} % per trade, cap {sizing['max_leverage']:g}x:")
    results, curves = [], {}
    for hold in intraday.HOLD:
        for booking in intraday.BOOKING:
            for guard in intraday.GUARD:
                name = intraday.variant("doom_mix", booking, guard, hold)
                eq, r = one(name)
                r.update(hold=hold, booking=booking, guard=guard)
                curves[name] = eq
                results.append(r)
                say(f"  {name:46} Sharpe {r['stats']['sharpe']:>5}  return {r['stats']['net_return_pct']:>7}%  "
                    f"max DD {r['stats']['max_drawdown_pct']:>7}%  avg hold {r['avg_hold_hours']:>5} h  "
                    f"kept past 24h {r['kept_past_24h']:>4}  {r['verdict']}")
    say(f"  {'spot basket (benchmark)':46} Sharpe {b['sharpe']:>5}  return {b['net_return_pct']:>7}%  max DD {b['max_drawdown_pct']:>7}%")

    # the three one-day limits side by side (same booking and guard)
    def find(h, bk, g):
        return next(r for r in results if (r["hold"], r["booking"], r["guard"]) == (h, bk, g))
    lines = []
    for bk in intraday.BOOKING:
        for g in intraday.GUARD:
            a, c, v = (find(h, bk, g)["stats"] for h in intraday.HOLD)
            lines.append(f"{bk}, {g}: Sharpe no cap {a['sharpe']} / 24h close {c['sharpe']} / 24h review {v['sharpe']}; "
                         f"max drawdown {a['max_drawdown_pct']} / {c['max_drawdown_pct']} / {v['max_drawdown_pct']} %; "
                         f"return {a['net_return_pct']} / {c['net_return_pct']} / {v['net_return_pct']} %")
    base, hard, rev = (find(h, "no booking", "guard off")["stats"] for h in intraday.HOLD)
    hurts = hard["sharpe"] < base["sharpe"]
    line = (f"The hard 24-hour close {'HURTS' if hurts else 'does not hurt'} the trend portfolio "
            f"(Sharpe {base['sharpe']} -> {hard['sharpe']}, max drawdown {base['max_drawdown_pct']}% -> "
            f"{hard['max_drawdown_pct']}%); the 24h review gives Sharpe {rev['sharpe']}, max drawdown "
            f"{rev['max_drawdown_pct']}% (no booking, guard off).")
    say("  " + line)
    for x in lines:
        say("    " + x)
    return {"markets": list(mk), "results": results, "basket": b, "limit_hurts": hurts,
            "limit_line": line, "limit_lines": lines, "_curves": curves, "_basket": basket}


def compare(rows, key, a, b):
    """Average change in Sharpe and max drawdown when switching key from a to b (same idea, rest equal)."""
    pairs = []
    for r in rows:
        if r[key] != a:
            continue
        other = next((x for x in rows if x[key] == b and x["idea"] == r["idea"]
                      and all(x.get(k) == r.get(k) for k in ("booking", "guard", "hold") if k != key)), None)
        if other:
            pairs.append((r["stats"], other["stats"]))
    if not pairs:
        return None
    return {"pairs": len(pairs),
            "sharpe_change": round(float(np.mean([y["sharpe"] - x["sharpe"] for x, y in pairs])), 2),
            "drawdown_change_pct": round(float(np.mean([y["max_drawdown_pct"] - x["max_drawdown_pct"] for x, y in pairs])), 1),
            "return_change_pct": round(float(np.mean([y["net_return_pct"] - x["net_return_pct"] for x, y in pairs])), 1)}


def monthly_rows(rows, equities, port):
    """Month-by-month table: each idea's best BTC variant, the portfolios and the spot basket."""
    out, best = [], {}
    for r in rows:
        if r["idea"] not in best or r["stats"]["sharpe"] > best[r["idea"]]["stats"]["sharpe"]:
            best[r["idea"]] = r
    for idea, r in best.items():
        name = r["name"]
        if name in equities:
            out.append(portfolio.month_stats(equities[name], "BTC " + name.replace(" | ", ", ") + " (1x)"))
    if port:
        for name in [intraday.variant("doom_mix", "no booking", "guard off", h) for h in intraday.HOLD] + \
                [intraday.variant("doom_mix", "book at 1R", "guard on", "24h review")]:
            if name in port["_curves"]:
                out.append(portfolio.month_stats(port["_curves"][name], "3-coin " + name.replace(" | ", ", ")))
        out.append(portfolio.month_stats(port["_basket"], "hold the coins (spot basket)"))
    return [m for m in out if m]


def save(res):
    os.makedirs(OUT, exist_ok=True)
    port = res.get("portfolio")
    clean = dict(res)
    if port:
        clean["portfolio"] = {k: v for k, v in port.items() if not k.startswith("_")}
    with open(os.path.join(OUT, "intraday_research.json"), "w") as f:
        json.dump(clean, f, indent=2, default=str)
    g = res["guard_values"]
    lines = [f"# {res['version']}: trades of a few minutes up to one day", "",
             f"Tested {res['tested_at']}. All numbers are out of sample (walk-forward), BTC at fixed 1x "
             f"with Lighter costs. Ideas a) to d) close within the day; doom_mix is tested with no cap, a hard 24 h close and the 24h review (kept past a day only if it reached its booking point, then at most {config.REVIEW_MAX_LEVERAGE:g}x). The stop is never moved. "
             f"Fund guard: down {g['GUARD_DAILY_LOSS_PCT']:g} % in a day = no new trades that day; "
             f"{g['GUARD_LOSS_STREAK']} losses in a row = {g['GUARD_PAUSE_HOURS']} h pause; "
             f"over {g['GUARD_THROTTLE_DD_PCT']:g} % below the peak = half size until back within "
             f"{g['GUARD_RESTORE_DD_PCT']:g} %; liquidation at least {g['GUARD_LIQ_BUFFER']:g}x farther than "
             f"the stop; no entry that pays funding at once; no position around big US news.", "",
             "| idea | one-day limit | booking | guard | verdict | Sharpe | return % | max DD % | at 2x costs % | with no costs % | "
             "windows up | trades/day | avg hold h | max hold h | trades that booked % | ETH check |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        s = r["stats"]
        eth = r["eth"]["verdict"] if r.get("eth") else "-"
        lines.append(f"| {r['idea']} | {r.get('hold') or 'closes within the day'} | {r['booking']} | {r['guard']} | {r['verdict']} | {s['sharpe']} | "
                     f"{s['net_return_pct']} | {s['max_drawdown_pct']} | {r['double_cost_return_pct']} | "
                     f"{r['zero_cost_return_pct']} | {r['windows_profitable']} | {r['trades_per_day']} | "
                     f"{r['avg_hold_hours']} | {r['max_hold_hours']} | {r['booked_pct_of_trades']} | {eth} |")
    ge = res.get("guard_effect")
    if ge:
        lines += ["", f"Fund guard on vs off (average over {ge['pairs']} pairs): Sharpe {ge['sharpe_change']:+}, "
                      f"max drawdown {ge['drawdown_change_pct']:+} points, return {ge['return_change_pct']:+} points."]
    for b, e in (res.get("booking_effect") or {}).items():
        if e:
            lines.append(f"{b} vs no booking (average over {e['pairs']} pairs): Sharpe {e['sharpe_change']:+}, "
                         f"max drawdown {e['drawdown_change_pct']:+} points, return {e['return_change_pct']:+} points.")
    for h, e in (res.get("hold_effect") or {}).items():
        if e:
            lines.append(f"doom_mix {h} vs no cap (BTC, average over {e['pairs']} pairs): Sharpe {e['sharpe_change']:+}, "
                         f"max drawdown {e['drawdown_change_pct']:+} points, return {e['return_change_pct']:+} points.")
    if port:
        lines += ["", f"## doom_mix with the three one-day limits, 3-coin portfolio ({', '.join(port['markets'])}), risk 1 %, cap 5x", "",
                  "| setup | verdict | Sharpe | return % | max DD % | at 2x costs % | windows up | avg hold h | kept past 24h |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in port["results"]:
            s = r["stats"]
            lines.append(f"| {r['variant'].replace(' | ', ', ')} | {r['verdict']} | {s['sharpe']} | {s['net_return_pct']} | {s['max_drawdown_pct']} | "
                         f"{r['double_cost_return_pct']} | {r['windows_profitable']} | {r['avg_hold_hours']} | {r['kept_past_24h']} |")
        b = port["basket"]
        lines += [f"| spot basket (benchmark) | - | {b['sharpe']} | {b['net_return_pct']} | {b['max_drawdown_pct']} | - | - | - | - |",
                  "", port["limit_line"], ""] + ["- " + x for x in port["limit_lines"]]
    if res.get("monthly"):
        lines += ["", "## Month by month", ""] + portfolio.month_lines(res["monthly"])
    lines += ["", f"Settings tried in total, all versions: {res['tried_total']}", "", res["message"]]
    with open(os.path.join(OUT, "intraday_research.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    print(f"{config.BOT_NAME} {config.VERSION}: 1-day trades. {intraday.SETTINGS_COUNT} new settings and "
          f"{PORTFOLIO_VARIANTS} portfolios (5 ideas, 3 one-day limits for doom_mix, 3 ways of booking profit, "
          f"fund guard on and off), same walk-forward and gate.")
    print("This takes a while (about 30 to 60 minutes). Results are saved at the end.\n")
    t0 = time.time()
    res = run()
    save(res)
    print("\n" + res["message"])
    print(f"Saved results/intraday_research.md ({(time.time() - t0) / 60:.0f} minutes)")


if __name__ == "__main__":
    main()
