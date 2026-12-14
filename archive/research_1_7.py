"""
research_1_7.py  -  Doom Bot 1.7: do your supply/demand zones and the news rule work?

    python research_1_7.py            (downloads 1-minute candles the first time:
                                       about 120 MB per coin since Jan 2023)
    python research_1_7.py --no-1m    (skip 1-minute candles: only the 4H zone test
                                       on hourly candles from 2020 runs)

What it tests, on BTC, ETH and SOL together (equal thirds, like 1.5):
  A. 4H zones, trades checked on 1h candles, Dec 2020 to now (longest history)
  B. 4H zones, entries on 15-minute precision and stop fills on 1-minute
     candles, Jan 2023 to now (the honest version of A: shows slippage)
  C. 15-minute zones on 1-minute candles, Jan 2023 to now
     (tighter zones, so your 5x minimum leaves more trades)
  D. The news rule (wait for the first hour after FOMC / jobs / CPI, follow it)
Each with: filters none / slow return / gap / both, and your 5x minimum on and off.
Risk 2 % per trade, cap 30x. Then the best one at 1, 2 and 3 % risk.

Same gate as every version: Sharpe at least 0.8, profitable in 60 % of the
90-day windows, still profitable at double costs, worst drop under 35 %,
better Sharpe than holding the coins. Plus the luck check over every setting
ever tried.

The zone rules have NOTHING fitted to the past (all values were fixed before
running), so every result is out of sample; only the choice between the
variants below is a "try".

Results: results/research_1_7.md and .json
"""
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import data
import event_rule
import portfolio
import zones
from backtester import stats
from run_backtest import verdict
from sizing_research import luck_bar, longest_losing_run

OUT = config.RESULTS_DIR
TRIED_BEFORE_1_7 = 826
RISK = 2.0
FILTERS = {"none": (False, False), "slow": (True, False), "gap": (False, True), "slow+gap": (True, True)}
MIN_LEVS = {"min 5x": 5.0, "no min": 0.0}
ONE_MINUTE_FROM = "2023-01"


def daily(eq):
    return eq.resample("1D").last().ffill()


def bounds_from(start, end, days=90):
    out, t = [], pd.Timestamp(start)
    while t < end:
        out.append((t, min(t + pd.Timedelta(days=days), end)))
        t += pd.Timedelta(days=days)
    return out


def spot_sharpe(closes, bounds):
    curves = {k: daily(v.set_index("time")["close"]) for k, v in closes.items()}
    eq, _ = portfolio.combine(curves, bounds)
    return stats(eq, pd.DataFrame(), "1d")["sharpe"]


def judge(label, per_coin, per_coin_2x, bounds, spot, months_hint=None):
    """per_coin: {coin: (equity, trades)}. Returns one table row."""
    eq, win = portfolio.combine({k: daily(v[0]) for k, v in per_coin.items()}, bounds)
    eq2, _ = portfolio.combine({k: daily(v[0]) for k, v in per_coin_2x.items()}, bounds)
    trades = pd.concat([v[1] for v in per_coin.values() if len(v[1])], ignore_index=True) \
        if any(len(v[1]) for v in per_coin.values()) else pd.DataFrame()
    trades = trades.copy()
    for c in ("spread_cost", "fees", "funding"):      # costs are already inside pnl here
        if c not in trades:
            trades[c] = 0.0
    p, p2 = stats(eq, trades, "1d"), stats(eq2, trades, "1d")
    lab, checks = verdict(p, p2, [{"test_return_pct": x} for x in win], spot)
    checks["at_least_30_trades"] = bool(len(trades) >= 30)   # fewer is too little to judge
    if not checks["at_least_30_trades"]:
        lab = "NO EDGE"
    months = max((eq.index[-1] - eq.index[0]).days / 30.44, 1)
    per_month = ((eq.iloc[-1] / eq.iloc[0]) ** (1 / months) - 1) * 100 if eq.iloc[-1] > 0 else -100.0
    row = {"name": label, "verdict": lab, "sharpe": p["sharpe"], "return_pct": p["net_return_pct"],
           "max_drawdown_pct": p["max_drawdown_pct"], "double_cost_return_pct": p2["net_return_pct"],
           "windows_profitable": f"{sum(x > 0 for x in win)}/{len(win)}",
           "per_month_pct": round(per_month, 2), "trades": int(len(trades)),
           "trades_per_month": round(len(trades) / months, 1),
           "win_rate_pct": p["win_rate_pct"], "checks": checks}
    if len(trades):
        row.update({
            "median_stop_pct": round(float(trades["stop_pct"].median()), 3),
            "median_leverage": round(float(trades["leverage"].median()), 1),
            "at_30x_pct": round(float((trades["leverage"] >= 29.9).mean() * 100), 1),
            "avg_cost_in_R": round(float(trades.get("cost_r", pd.Series([0])).mean()), 3),
            "avg_stop_slip_in_R": round(float(trades.loc[trades["reason"].astype(str).str.startswith("stop"),
                                                       "slip_r"].mean()), 3) if "slip_r" in trades and
                                  trades["reason"].astype(str).str.startswith("stop").any() else 0.0,
            "longest_losing_run": longest_losing_run(trades),
            "avg_R": round(float(trades["r"].mean()), 3)})
    return row, eq, trades


def zone_rows(prefix, coins, fine_of, hourly_of, minutes, start, bounds, spot, say, risk=RISK, only=None):
    rows, keep = [], {}
    zs = {k: zones.find_zones(fine_of(k) if minutes < 60 else hourly_of(k), minutes=minutes) for k in coins}
    for fname, (slow, gap) in FILTERS.items():
        for lname, mn in MIN_LEVS.items():
            label = f"{prefix} · {fname} · {lname}"
            if only and label not in only:
                continue
            t0 = time.time()
            res, res2, info_all = {}, {}, {}
            for k in coins:
                kw = dict(risk_pct=risk, min_lev=mn, slow=slow, fvg=gap, start=start, minutes=minutes)
                e, tr, info = zones.simulate(zs[k], fine_of(k), hourly_of(k), **kw)
                e2, tr2, _ = zones.simulate(zs[k], fine_of(k), hourly_of(k), cost_multiplier=2.0, **kw)
                res[k], res2[k] = (e, tr), (e2, tr2)
                info_all[k] = {a: b for a, b in info.items() if a != "open_now"}
            row, eq, trades = judge(label, res, res2, bounds, spot)
            row["risk_pct"] = risk
            row["skipped"] = {k: v for k, v in pd.DataFrame(info_all).sum(axis=1).astype(int).items()}
            rows.append(row)
            keep[label] = (eq, trades)
            say(f"  {label:<44} {row['verdict']:<8} Sharpe {row['sharpe']:>5}  "
                f"{row['return_pct']:>8}%  DD {row['max_drawdown_pct']:>7}%  "
                f"{row['trades']:>5} trades  ({time.time() - t0:.0f}s)")
    return rows, keep


def run(say=print, use_1m=True):
    os.makedirs(OUT, exist_ok=True)
    markets, _ = portfolio.load_markets(say=say)
    mk = portfolio.align({k: v for k, v in markets.items() if k in portfolio.COINS})
    coins = list(mk)
    say(f"Coins: {', '.join(coins)}")
    rows, notes = [], []
    tried = 0

    # ---- A: 4H zones on hourly candles, longest history --------------------
    bounds = portfolio.window_bounds(mk)
    start = bounds[0][0]
    spotA = spot_sharpe(mk, bounds)
    say(f"\nA. 4H zones, hourly candles, {start.date()} to {bounds[-1][1].date()} "
        f"(spot basket Sharpe {spotA})")
    rA, keepA = zone_rows("A 4H zones (1h candles)", coins, lambda k: mk[k], lambda k: mk[k],
                          240, start, bounds, spotA, say)
    rows += rA
    tried += len(rA)
    years_A = (bounds[-1][1] - bounds[0][0]).days / 365.25

    # ---- B, C, D: 1-minute candles -------------------------------------------
    keep1 = {}
    years_1m = 0
    if use_1m:
        say("\n1-minute candles (Binance archive, first run downloads them):")
        m1 = {}
        for k in coins:
            try:
                data.download_binance_1m(k, start=ONE_MINUTE_FROM, say=lambda s: None)
                m1[k] = data.load_1m(k, start=ONE_MINUTE_FROM)
                say(f"  {k}: {len(m1[k]):,} one-minute candles from {m1[k]['time'].iloc[0].date()}")
            except Exception as e:
                say(f"  {k}: no 1-minute candles ({str(e)[:80]})")
        coins1 = [k for k in coins if k in m1]
        if coins1:
            start1 = max(m1[k]["time"].iloc[0] for k in coins1).ceil("D") + pd.Timedelta(days=31)
            end1 = min(m1[k]["time"].iloc[-1] for k in coins1)
            b1 = bounds_from(start1, end1)
            years_1m = (end1 - start1).days / 365.25
            spot1 = spot_sharpe({k: mk[k][mk[k]["time"] >= start1] for k in coins1}, b1)
            say(f"\nB. 4H zones, 15-minute entries and 1-minute stop fills, {start1.date()} to {end1.date()} "
                f"(spot Sharpe {spot1})")
            rB, keepB = zone_rows("B 4H zones (1m candles)", coins1, lambda k: m1[k], lambda k: mk[k],
                                  240, start1, b1, spot1, say)
            rows += rB          # same rules as A, more precise fills: not new tries
            # same period with hourly fills, to show what 1-minute precision changes
            say("   same period, hourly fills (to compare):")
            rB1, _ = zone_rows("B' 4H zones (1h candles, same period)", coins1, lambda k: mk[k], lambda k: mk[k],
                               240, start1, b1, spot1, say,
                               only={"B' 4H zones (1h candles, same period) · none · min 5x",
                                     "B' 4H zones (1h candles, same period) · none · no min"})
            rows += rB1
            say(f"\nC. 15-minute zones on 1-minute candles, {start1.date()} to {end1.date()}")
            rC, keepC = zone_rows("C 15m zones (1m candles)", coins1, lambda k: m1[k], lambda k: mk[k],
                                  15, start1, b1, spot1, say)
            rows += rC
            tried += len(rC)
            keep1.update(keepB)
            keep1.update(keepC)

            say(f"\nD. News rule (first hour after FOMC / jobs / CPI), {start1.date()} to {end1.date()}")
            table = event_rule.event_table()
            kinds = table[(table["time"] >= start1) & (table["time"] <= end1)]["kind"].value_counts().to_dict()
            say(f"   events in this period: {kinds}")
            notes.append(f"News rule events used: {kinds}. Older CPI and PCE dates are not built in; "
                         "add them to data/events.csv (columns time, kind) to include them.")
            for hold in event_rule.HOLDS:
                for lname, mn in MIN_LEVS.items():
                    label = f"D news rule · hold {hold}h · {lname}"
                    res, res2 = {}, {}
                    for k in coins1:
                        e, tr, info = event_rule.simulate(m1[k], mk[k], table, hold_hours=hold, min_lev=mn, risk_pct=RISK)
                        e2, tr2, _ = event_rule.simulate(m1[k], mk[k], table, hold_hours=hold, min_lev=mn,
                                                         risk_pct=RISK, cost_multiplier=2.0)
                        e, e2 = e[e.index >= start1], e2[e2.index >= start1]
                        if len(tr):
                            tr = tr[tr["entry_time"] >= start1]
                            tr2 = tr2[tr2["entry_time"] >= start1] if len(tr2) else tr2
                        res[k], res2[k] = (e, tr), (e2, tr2)
                    row, eq, trades = judge(label, res, res2, b1, spot1)
                    row["risk_pct"] = RISK
                    rows.append(row)
                    keep1[label] = (eq, trades)
                    tried += 1
                    say(f"  {label:<44} {row['verdict']:<8} Sharpe {row['sharpe']:>5}  "
                        f"{row['return_pct']:>8}%  DD {row['max_drawdown_pct']:>7}%  {row['trades']:>5} trades")
            del m1

    # ---- risk table for the best rows ---------------------------------------
    total = TRIED_BEFORE_1_7 + tried
    yrs = years_1m or years_A
    bar_all, bar_ideas = luck_bar(total, yrs), luck_bar(max(40 + 3, 2), yrs)
    ranked = sorted([r for r in rows if r["trades"] >= 10], key=lambda r: r["sharpe"], reverse=True)
    res = {"version": config.VERSION, "made": pd.Timestamp.now(tz="UTC").isoformat(), "rows": rows,
           "tried_total": total, "tried_new": tried, "luck_bar_all": bar_all, "luck_bar_ideas": bar_ideas,
           "notes": notes, "best": ranked[0]["name"] if ranked else None}
    if ranked and use_1m is not None:
        best = ranked[0]["name"]
        say(f"\nBest: {best}. Its result at 1, 2 and 3 % risk per trade:")
        res["risk_table"] = risk_table(best, mk, say)
    save(res)
    say(f"\nLuck check: {total} settings tried in all. Luck alone reaches Sharpe {bar_ideas} to {bar_all}.")
    say(f"Report: {os.path.join(OUT, 'research_1_7.md')}")
    return res


def risk_table(best, mk, say):
    """Re-run the best zone row at 1, 2 and 3 % risk (hourly zone test or 1m tests)."""
    prefix, fname, lname = [s.strip() for s in best.split("·")]
    out = []
    if prefix.startswith("D "):
        hold = int(fname.split()[1].rstrip("h"))
        mn = MIN_LEVS[lname]
        m1 = {k: data.load_1m(k, start=ONE_MINUTE_FROM) for k in mk}
        start = max(m1[k]["time"].iloc[0] for k in m1).ceil("D") + pd.Timedelta(days=31)
        end = min(m1[k]["time"].iloc[-1] for k in m1)
        b = bounds_from(start, end)
        spot = spot_sharpe({k: mk[k][mk[k]["time"] >= start] for k in m1}, b)
        table = event_rule.event_table()
        for risk in (1.0, 2.0, 3.0):
            res, res2 = {}, {}
            for k in m1:
                e, tr, _ = event_rule.simulate(m1[k], mk[k], table, hold_hours=hold, min_lev=mn, risk_pct=risk)
                e2, tr2, _ = event_rule.simulate(m1[k], mk[k], table, hold_hours=hold, min_lev=mn,
                                                 risk_pct=risk, cost_multiplier=2.0)
                tr = tr[tr["entry_time"] >= start] if len(tr) else tr
                res[k], res2[k] = (e[e.index >= start], tr), (e2[e2.index >= start], tr2)
            row, _, _ = judge(best, res, res2, b, spot)
            out.append({"risk_pct": risk, **{x: row[x] for x in ("verdict", "sharpe", "per_month_pct",
                                                               "return_pct", "max_drawdown_pct", "trades")}})
            say(f"  {risk:g} % risk: {row['per_month_pct']}% a month, Sharpe {row['sharpe']}, "
                f"worst drop {row['max_drawdown_pct']}%, {row['verdict']}")
        return out
    coins = list(mk)
    minutes = 15 if prefix.startswith("C") else 240
    one_min = "1m candles" in prefix
    for risk in (1.0, 2.0, 3.0):
        if one_min:
            m1 = {k: data.load_1m(k, start=ONE_MINUTE_FROM) for k in coins}
            start = max(m1[k]["time"].iloc[0] for k in coins).ceil("D") + pd.Timedelta(days=31)
            end = min(m1[k]["time"].iloc[-1] for k in coins)
            b = bounds_from(start, end)
            spot = spot_sharpe({k: mk[k][mk[k]["time"] >= start] for k in coins}, b)
            r, _ = zone_rows(prefix, coins, lambda k: m1[k], lambda k: mk[k], minutes, start, b, spot,
                             lambda s: None, risk=risk, only={best})
        else:
            b = portfolio.window_bounds(mk)
            spot = spot_sharpe(mk, b)
            r, _ = zone_rows(prefix, coins, lambda k: mk[k], lambda k: mk[k], minutes, b[0][0], b, spot,
                             lambda s: None, risk=risk, only={best})
        if r:
            row = r[0]
            out.append({"risk_pct": risk, **{k: row[k] for k in ("verdict", "sharpe", "per_month_pct",
                                                                 "return_pct", "max_drawdown_pct", "trades")}})
            say(f"  {risk:g} % risk: {row['per_month_pct']}% a month, Sharpe {row['sharpe']}, "
                f"worst drop {row['max_drawdown_pct']}%, {row['verdict']}")
    return out


def save(res):
    with open(os.path.join(OUT, "research_1_7.json"), "w") as f:
        json.dump(res, f, indent=1, default=str)
    lines = [f"# Doom Bot {res['version']} research: zones and the news rule", "",
             f"Made {res['made'][:16]} UTC. Risk {RISK:g} % per trade, leverage cap 30x, BTC/ETH/SOL in equal thirds.", "",
             "| Setup | Verdict | Sharpe | Return % | Per month % | Worst drop % | 2x costs % | Windows up | Trades | Median stop % | Median lev | Skipped (lev < 5x) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(res["rows"], key=lambda r: r["sharpe"], reverse=True):
        lines.append(f"| {r['name']} | {r['verdict']} | {r['sharpe']} | {r['return_pct']} | {r['per_month_pct']} | "
                     f"{r['max_drawdown_pct']} | {r['double_cost_return_pct']} | {r['windows_profitable']} | "
                     f"{r['trades']} | {r.get('median_stop_pct', '-')} | {r.get('median_leverage', '-')} | "
                     f"{(r.get('skipped') or {}).get('leverage_under_min', '-')} |")
    lines += ["", f"Luck check: {res['tried_total']} settings tried in all ({res['tried_new']} new). "
                  f"Pure luck reaches a Sharpe of about {res['luck_bar_ideas']} to {res['luck_bar_all']}.", ""]
    if res.get("risk_table"):
        lines += [f"## {res['best']} at different risk", "", "| Risk % | Per month % | Sharpe | Worst drop % | Verdict |",
                  "|---|---|---|---|---|"]
        for r in res["risk_table"]:
            lines.append(f"| {r['risk_pct']} | {r['per_month_pct']} | {r['sharpe']} | {r['max_drawdown_pct']} | {r['verdict']} |")
        lines.append("")
    lines += ["## Notes", ""] + [f"- {n}" for n in res["notes"]] + [
        "- 'min 5x' is your rule: a trade whose stop is so far that 5x would risk more than 2 % is skipped.",
        "- 'avg_cost_in_R' and 'avg_stop_slip_in_R' in the .json show what costs and stop slippage take from each trade, "
        "as a share of the planned risk. Tight stops make both bigger.",
        "- B vs B': same rules, 1-minute fills vs hourly fills over the same period. The gap is the price of precision."]
    with open(os.path.join(OUT, "research_1_7.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    run(use_1m="--no-1m" not in sys.argv)
