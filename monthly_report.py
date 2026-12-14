"""
monthly_report.py  -  the monthly check-up.

Doom Bot 2.0: the report writes itself on the 1st of each month while app.py is open
(after the nightly re-test). You can also run it any time:

    python monthly_report.py          # the 2.0 report, in seconds (no downloads)
    python monthly_report.py --old    # the old 1.x report below (slow: re-downloads and re-tests BTC)

Either way it writes ONE file to send back:  results/doom_bot_report_<date>.md

The 2.0 report has: every paper account (return, worst drop, normal range), the
automatic re-test results (confidence-bar check, 1000-possibilities check, the 2.0
and 1.9 research verdicts), and the change since last month.

The old 1.x report (--old):
  1. runs the self-tests,
  2. downloads the newest data,
  3. re-tests every strategy (same honest walk-forward as run_all.py),
  4. summarises the forward tests (Doom Bot 1.2 and 1.5: 3 coins, live prices, fake money)
     and the last 30 days of BTC paper trading,
  5. compares with last month,
and writes ONE file to send back:  results/doom_bot_report_<date>.md

From that file the next version of the bot is planned (1.1 = re-tuned
settings, 2.0 = new strategies or features). See CHANGELOG.md.
Nothing here places orders or needs an API key.

    python monthly_report.py --forward   # only the forward-test section, in seconds
"""
import glob
import json
import os
import shutil
from datetime import datetime, timezone

import pandas as pd

import sys

import config
import forward_test
import run_all
from run_backtest import RESULTS

HISTORY = os.path.join(RESULTS, "history")


def paper_summary(days=30):
    """What paper trading did in the last `days` days."""
    lines = []
    trades_path = os.path.join(RESULTS, "paper_trades.csv")
    equity_path = os.path.join(RESULTS, "paper_equity.csv")
    spread_path = os.path.join(RESULTS, "paper_spreads.csv")
    since = pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)
    if not os.path.exists(equity_path):
        return ["Paper trading has not run yet."]

    eq = pd.read_csv(equity_path)
    eq["time"] = pd.to_datetime(eq["time"], utc=True)
    eq = eq[eq["time"] >= since]
    if len(eq) > 1:
        ret = (eq["equity"].iloc[-1] / eq["equity"].iloc[0] - 1) * 100
        dd = (eq["equity"] / eq["equity"].cummax() - 1).min() * 100
        hours = (eq["time"].iloc[-1] - eq["time"].iloc[0]).total_seconds() / 3600
        lines.append(f"- Ran for {hours / 24:.1f} of the last {days} days")
        lines.append(f"- Paper equity: {eq['equity'].iloc[0]:,.2f} -> {eq['equity'].iloc[-1]:,.2f} "
                     f"({ret:+.2f} %), worst drop {dd:.2f} %")
        lines.append(f"- {config.SYMBOL} price: {eq['price'].iloc[0]:,.1f} -> {eq['price'].iloc[-1]:,.1f} "
                     f"({(eq['price'].iloc[-1] / eq['price'].iloc[0] - 1) * 100:+.2f} %)")
    if os.path.exists(trades_path):
        t = pd.read_csv(trades_path)
        t["exit_time"] = pd.to_datetime(t["exit_time"], utc=True)
        t = t[t["exit_time"] >= since]
        if len(t):
            wins = (t["pnl"] > 0).mean() * 100
            lines.append(f"- Trades closed: {len(t)}, win rate {wins:.0f} %, net {t['pnl'].sum():+.2f} USD, "
                         f"funding paid {t['funding'].sum():+.2f} USD")
            lines.append("- Exit reasons: " + ", ".join(f"{k} {v}" for k, v in t["reason"].value_counts().items()))
            if "leverage" in t:
                lines.append(f"- Leverage used: average {t['leverage'].mean():.2f}x, max {t['leverage'].max():.2f}x")
        else:
            lines.append("- No trades closed in this period")
    if os.path.exists(spread_path):
        sp = pd.read_csv(spread_path)
        sp["time"] = pd.to_datetime(sp["time"], utc=True)
        sp = sp[sp["time"] >= since]
        if len(sp):
            lines.append(f"- Real Lighter half-spread: average {sp['half_spread_bps'].mean():.2f} bps, "
                         f"worst {sp['half_spread_bps'].max():.2f} bps "
                         f"(backtest assumes {config.HALF_SPREAD_BPS} bps)")
    state_path = os.path.join(RESULTS, "paper_state.json")
    if os.path.exists(state_path):
        with open(state_path) as f:
            s = json.load(f)
        if s.get("halted"):
            lines.append(f"- Stopped opening trades: {s['halted']}")
    return lines


def learning_summary(days=31):
    """What daily learning decided this month (results/learning.json)."""
    import learner
    st = learner.load_state()
    since = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=days)).date().isoformat()
    log = [e for e in st.get("log", []) if str(e.get("date", "")) >= since]
    champ = st.get("champion")
    lines = [f"- Champion now: {champ['strategy'] + ' (since ' + champ['since'] + ')' if champ else 'none'}"]
    ch = st.get("challenger")
    if ch:
        lines.append(f"- Challenger in shadow test: {ch['strategy']} since {ch['since']}")
    promos = [p for p in st.get("promotions", []) if p["date"] >= since]
    lines.append(f"- Promotions this month: {len(promos)}"
                 + ("" if not promos else " (" + ", ".join(f"{p['strategy']} on {p['date']}" for p in promos) + ")"))
    lines.append(f"- Learning runs this month: {len(log)}")
    if log:
        lines += ["", "Daily decisions:", ""] + [f"- {e['date']}: {e['decision']}" for e in log]
    return lines


def previous_summary():
    files = sorted(glob.glob(os.path.join(HISTORY, "summary_*.json")))
    if not files:
        return None
    with open(files[-1]) as f:
        return json.load(f)


def compare(old, new):
    """What changed since the last monthly report."""
    if not old:
        return ["First monthly report, nothing to compare with yet."]
    lines = []
    for name, r in new["strategies"].items():
        o = old["strategies"].get(name)
        if not o:
            lines.append(f"- {name}: new this month, {r['verdict']}")
            continue
        a, b = o["out_of_sample"]["sharpe"], r["out_of_sample"]["sharpe"]
        change = "same verdict" if o["verdict"] == r["verdict"] else f"{o['verdict']} -> {r['verdict']}"
        lines.append(f"- {name}: Sharpe {a} -> {b}, {change}")
    oc, nc = (old.get("candidate") or {}), new["candidate"]
    if oc.get("strategy") != nc.get("strategy"):
        lines.append(f"- Candidate changed: {oc.get('strategy')} -> {nc.get('strategy')}")
    return lines


def month_section():
    """Month-by-month returns from the last research.py run (results/research.json)."""
    import portfolio
    try:
        with open(os.path.join(RESULTS, "research.json"), encoding="utf-8") as f:
            r = json.load(f)
    except Exception:
        return []
    rows = r.get("monthly") or []
    if not rows:
        return []
    return ["## Month by month (history, out of sample, from research.py " + str(r.get("tested_at")) + ")", ""] \
        + portfolio.month_lines(rows) + [""]


def scalp_section():
    """Doom Bot 1.3 fast limit-order research, from the last scalp_research.py run."""
    path = os.path.join(RESULTS, "scalp_research.md")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        body = f.read().split("\n", 1)[1]
    return ["## Fast limit-order research (scalp_research.py)", body, ""]


def intraday_section():
    """Doom Bot 1.4 one-day trades, from the last intraday_research.py run."""
    path = os.path.join(RESULTS, "intraday_research.md")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        body = f.read().split("\n", 1)[1]
    return ["## One-day trades and the fund guard (intraday_research.py)", body, ""]


def file_section(name, title):
    """Copy the last run of a research script into the report (skipped if it never ran)."""
    path = os.path.join(RESULTS, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        body = f.read().split("\n", 1)[1]
    return [f"## {title}", body, ""]


# ---------------------------------------------------------------
# Doom Bot 2.0 report (default)
# ---------------------------------------------------------------
def _read_json(name):
    try:
        with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _num(v, unit=""):
    return "n/a" if v is None else f"{v}{unit}"


def accounts_lines():
    """Every paper account, the same numbers the dashboard shows."""
    import live
    v = live.view()
    lines = ["## Paper accounts (live prices, fake money)", "",
             "| account | days | return % | worst drop % | open positions | how it is doing |",
             "|---|---|---|---|---|---|"]
    snap = {}
    for a in v["accounts"]:
        rng = a.get("normal_range")
        verdict = a.get("verdict") or ""
        if rng:
            verdict += f" (normal range so far {rng[0]} to {rng[1]} %)"
        lines.append(f"| {a['name']} | {_num(a.get('days'))} | {_num(a.get('return_pct'))} | "
                     f"{_num(a.get('max_dd_pct'))} | {_num(a.get('open'))} | {verdict} |")
        snap[a["name"]] = a.get("return_pct")
    if not v["accounts"]:
        lines.append("| (none started yet: keep python app.py open) | | | | | |")
    for o in v.get("other_sizes") or []:
        lines.append(f"| {o['name']} (other size) | | {_num(o.get('return_pct'))} | | | {o.get('trades')} trades |")
    lines += ["", "Read nothing into a paper account before about 60 days; the 'normal range' says "
              "how far luck alone can move it in that time.", ""]
    return lines, snap


def autotest_lines():
    n = _read_json("nightly_2_0.json") or {}
    lines = ["## Automatic re-test (runs every night while app.py is open)", ""]
    if not n:
        return lines + ["It has not run yet. Keep python app.py open overnight, or run python nightly.py.", ""], {}
    lines.append(f"- Last run finished {str(n.get('finished'))[:16].replace('T', ' ')} UTC, data up to "
                 f"{n.get('data_to')}; last full research re-run {n.get('last_full_research') or 'not yet'}.")
    bad = [k for k, st in (n.get("steps") or {}).items() if not st.get("ok")]
    lines.append("- Every step worked." if not bad else "- Steps that failed (old values kept): " + ", ".join(bad))
    sc = n.get("strength_check") or {}
    fc = n.get("forecast_check") or {}
    lines.append("- Confidence bar check: " + (sc.get("plain") or "not tested yet"))
    lines.append("- 1000-possibilities check: " + (fc.get("plain") or "not tested yet"))
    for part in ("before", "last_12_months"):
        d = fc.get(part)
        if d:
            lines.append(f"  - {part.replace('_', ' ')}: {d['n']} forecasts, Brier {d['brier']} vs "
                         f"{d['brier_base']} for the plain base rate ({d['skill_pct']} % better), "
                         f"the 80 % range held {d['range_held_pct']} % of the time")
    return lines + [""], {"strength_gap_12m": sc.get("gap_last_12"),
                          "forecast_skill_12m": (fc.get("last_12_months") or {}).get("skill_pct")}


def verdict_1_9_lines():
    v = _read_json("verdict_1_9.json")
    if not v:
        return []
    lines = ["## 1.9 research verdict (re-run every week)", "", "| test | verdict |", "|---|---|"]
    lines += [f"| {name} | {d.get('status')} |" for name, d in v.items()]
    return lines + [""]


def compare_2_0(old, new):
    if not old:
        return ["First 2.0 report, nothing to compare with yet."]
    out = []
    for name, ret in new.get("accounts", {}).items():
        before = (old.get("accounts") or {}).get(name)
        if ret is not None and before is not None:
            out.append(f"- {name}: {before} % last report -> {ret} % now")
    for k, label in (("strength_gap_12m", "confidence bar gap (last 12 months, points)"),
                     ("forecast_skill_12m", "1000-possibilities skill (last 12 months, %)")):
        a, b = (old.get("checks") or {}).get(k), (new.get("checks") or {}).get(k)
        if a is not None or b is not None:
            out.append(f"- {label}: {_num(a)} -> {_num(b)}")
    return out or ["Nothing comparable yet."]


def main_2_0():
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    os.makedirs(HISTORY, exist_ok=True)
    olds = sorted(glob.glob(os.path.join(HISTORY, "monthly_2_0_*.json")))
    olds = [p for p in olds if not p.endswith(f"monthly_2_0_{stamp}.json")]
    old = None
    if olds:
        with open(olds[-1], encoding="utf-8") as f:
            old = json.load(f)

    out = [f"# {config.BOT_NAME} {config.VERSION} monthly report, {stamp}", "",
           "Fake money only. Nothing here placed an order.", ""]
    acc, snap = accounts_lines()
    auto, checks = autotest_lines()
    out += acc + auto
    out += file_section("research_2_0.md", "2.0 research (re-run every week by the nightly job)")
    out += verdict_1_9_lines()
    for track in forward_test.TRACKS:          # only the forward tests that have run
        if forward_test.summary(track) is not None:
            out += forward_test.track_lines(track)
    new = {"date": stamp, "accounts": snap, "checks": checks}
    out += ["## Changes since last report", ""] + compare_2_0(old, new) + [""]

    with open(os.path.join(HISTORY, f"monthly_2_0_{stamp}.json"), "w", encoding="utf-8") as f:
        json.dump(new, f, indent=1)
    path = os.path.join(RESULTS, f"doom_bot_report_{stamp}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"Monthly report written: {path}")
    print("Send that one file back in the chat.")
    return path


def main():
    """The old 1.x report (python monthly_report.py --old)."""
    old = previous_summary()
    summary = run_all.pipeline()
    clean = {k: v for k, v in summary.items() if not k.startswith("_")}
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    os.makedirs(HISTORY, exist_ok=True)
    shutil.copy(os.path.join(RESULTS, "summary.json"), os.path.join(HISTORY, f"summary_{stamp}.json"))

    c = clean["candidate"]
    spot = clean["buy_and_hold"]
    out = [f"# {config.BOT_NAME} {config.VERSION} monthly report, {stamp}", "",
           f"Data: {clean['source']} up to {clean['to']}", "",
           "## Verdict", "", c["message"], ""]
    out += forward_test.report_lines()
    try:
        import zone_forward
        out += zone_forward.report_lines()
    except Exception as e:
        out += [f"Zone paper test: could not read it ({type(e).__name__}).", ""]
    out += month_section()
    out += scalp_section()
    out += intraday_section()
    out += file_section("sizing_research.md", "Risk per trade (sizing_research.py)")
    out += file_section("smc_research.md", "Smart-money ideas and market data (smc_research.py)")
    out += [
           "## Strategies (out of sample, 1x, after costs and funding)", "",
           "| strategy | return % | max DD % | Sharpe | trades | at 2x costs % | verdict |",
           "|---|---|---|---|---|---|---|",
           f"| spot buy and hold | {spot['net_return_pct']} | {spot['max_drawdown_pct']} | {spot['sharpe']} | 1 | - | benchmark |"]
    for name, r in clean["strategies"].items():
        s = r["out_of_sample"]
        out.append(f"| {name} | {s['net_return_pct']} | {s['max_drawdown_pct']} | {s['sharpe']} | "
                   f"{s['trades']} | {r['double_cost_return_pct']} | {r['verdict']} |")
        failed = [k for k, ok in r["checks"].items() if not ok]
        if failed and r["out_of_sample"]["sharpe"] > 0.3:
            out.append(f"|  ↳ failed: {', '.join(failed)} | | | | | | |")
    eth = clean.get("eth_check")
    if eth:
        o = eth["out_of_sample"]
        out += ["", f"{config.CHECK_SYMBOL} check for {eth['strategy']}: return {o['net_return_pct']} %, "
                    f"Sharpe {o['sharpe']} (spot {eth['spot_sharpe']}), {eth['verdict']}"]
    mix = clean.get("doom_mix_parts")
    if mix:
        out += ["", "## Doom mix: which ideas earned a vote", "",
                "| idea | earned a vote | average weight |", "|---|---|---|"]
        out += [f"| {n} | {c['windows_with_vote_pct']:.0f} % | {c['avg_weight']} |"
                for n, c in sorted(mix["components"].items(), key=lambda kv: -kv[1]["windows_with_vote_pct"])]
        nf = mix["news_filter"]
        out += ["", f"News filter: off Sharpe {nf['off']['sharpe']}, on Sharpe {nf['on']['sharpe']}"]
    lev = clean.get("leverage_table")
    if lev:
        out += ["", f"## Leverage test ({lev['strategy']})", "",
                "| position size | return % | max DD % | liquidations | avg lev |", "|---|---|---|---|---|"]
        out += [f"| {r['sizing']} | {r['net_return_pct']} | {r['max_drawdown_pct']} | "
                f"{r['liquidations']} | {r['avg_leverage']} |" for r in lev["rows"]]
    out += ["", "## Paper trading, last 30 days", ""] + paper_summary()
    out += ["", "## Daily learning, last 30 days", ""] + learning_summary()
    out += ["", "## Changes since last report", ""] + compare(old, clean)
    out += ["", f"Settings tried: {clean['settings_tried']}. Tests took {summary['_seconds'] // 60} min."]

    path = os.path.join(RESULTS, f"doom_bot_report_{stamp}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print("\n" + "=" * 70)
    print(c["message"])
    print(f"Monthly report written: {path}")
    print("Send that one file back in the chat.")
    print("=" * 70)


if __name__ == "__main__":
    if "--forward" in sys.argv:
        print("\n".join(forward_test.report_lines()))
    elif "--old" in sys.argv:
        main()
    else:
        main_2_0()
