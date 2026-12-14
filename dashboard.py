"""
dashboard.py  -  builds dashboard.html, one page you open in any browser.

    python dashboard.py        # build it from the latest results

The paper trader rebuilds it every minute, and the page reloads itself.
No internet, no JavaScript libraries: charts are drawn as plain SVG.
"""
import html
import json
import os
from datetime import datetime, timezone

import pandas as pd

import config

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = config.RESULTS_DIR
PAGE = os.path.join(HERE, "dashboard.html")


def _read_csv(name):
    path = os.path.join(OUT, name)
    return pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()


def line_chart(values, width=760, height=180, color="#3b82f6"):
    """Draw a list of numbers as an SVG line. Returns an SVG string."""
    values = [float(v) for v in values if pd.notna(v)]
    if len(values) < 2:
        return '<p class="muted">Not enough data yet.</p>'
    if len(values) > 1500:                       # thin out long histories
        step = len(values) // 1500 + 1
        values = values[::step] + [values[-1]]
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1
    pts = " ".join(f"{i / (len(values) - 1) * width:.1f},{height - (v - lo) / span * (height - 10) - 5:.1f}"
                   for i, v in enumerate(values))
    return (f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="none" class="chart">'
            f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{pts}"/></svg>'
            f'<div class="axis"><span>{lo:,.0f}</span><span>{hi:,.0f}</span></div>')


def card(label, value, tone=""):
    return f'<div class="card {tone}"><div class="label">{label}</div><div class="value">{value}</div></div>'


def build(live_price=None, settings=None):
    state_path = os.path.join(OUT, "paper_state.json")
    state = json.load(open(state_path)) if os.path.exists(state_path) else None
    summary_path = os.path.join(OUT, "summary.json")
    summary = json.load(open(summary_path)) if os.path.exists(summary_path) else None
    equity = _read_csv("paper_equity.csv")
    trades = _read_csv("paper_trades.csv")
    spreads = _read_csv("paper_spreads.csv")

    parts = []

    # ---------- paper trading ----------
    parts.append('<h2>Paper trading <span class="badge">fake money, live prices</span></h2>')
    if state:
        eq = equity["equity"].iloc[-1] if len(equity) else state["cash"]
        ret = (eq / config.START_EQUITY - 1) * 100
        pos = {1: "LONG", -1: "SHORT", 0: "Flat"}[state["side"]]
        win = f'{state["wins"] / state["trades"] * 100:.0f} %' if state["trades"] else "-"
        spread = f'{spreads["half_spread_bps"].tail(1440).mean():.2f} bps' if len(spreads) else "-"
        parts.append('<div class="cards">' +
                     card("Equity", f"${eq:,.2f}") +
                     card("Return", f"{ret:+.2f} %", "good" if ret >= 0 else "bad") +
                     card("Position", pos + (f' @ {state["entry_price"]:,.1f}' if state["side"] else "")) +
                     card(f"{config.SYMBOL} price", f"{live_price:,.1f}" if live_price else "-") +
                     card("Trades / win rate", f'{state["trades"]} / {win}') +
                     card("Real half-spread (24h)", spread) + '</div>')
        if state.get("paused_until_day"):
            parts.append(f'<p class="warn">Paused by daily loss limit until {state["paused_until_day"]} (UTC).</p>')
        parts.append('<h3>Paper equity</h3>' + line_chart(equity["equity"] if len(equity) else []))
        if len(trades):
            rows = "".join(
                f'<tr><td>{html.escape(str(t.exit_time))}</td><td>{t.side}</td>'
                f'<td>{t.entry_price:,.1f}</td><td>{t.exit_price:,.1f}</td>'
                f'<td class="{"good" if t.pnl >= 0 else "bad"}">{t.pnl:+.2f}</td><td>{t.reason}</td></tr>'
                for t in trades.tail(15).iloc[::-1].itertuples())
            parts.append('<h3>Last trades</h3><table><tr><th>closed</th><th>side</th><th>entry</th>'
                         f'<th>exit</th><th>net $</th><th>why</th></tr>{rows}</table>')
        if state.get("halted"):
            parts.append(f'<p class="warn">Not opening new trades: {html.escape(state["halted"])}</p>')
        if state.get("strategy"):
            parts.append(f'<p class="muted">Strategy: {html.escape(state["strategy"])} '
                         f'{html.escape(str(settings or ""))}. Last re-tune: '
                         f'{html.escape(str(state.get("last_retune") or "-"))}</p>')
    else:
        parts.append('<p class="muted">Not started. Run <code>python paper_trader.py</code>.</p>')

    # ---------- backtest ----------
    cand = (summary or {}).get("candidate")
    if cand:
        tone = "good" if cand["is_candidate"] else "warn"
        parts.insert(0, f'<div class="verdict {tone}">{html.escape(cand["message"])}'
                        f'<div class="muted">Tested {html.escape(cand.get("tested_at", ""))} on data up to '
                        f'{html.escape(cand.get("checked_until", ""))}</div></div>')

    parts.append("<h2>Backtest (out-of-sample)</h2>")
    if summary:
        parts.append(f'<p class="muted">{html.escape(summary["source"])}, '
                     f'{summary["from"]} to {summary["to"]}. Each test period used settings '
                     'picked only on the year before it.</p>')
        b = summary.get("buy_and_hold")
        rows = ""
        if b:
            rows += (f'<tr><td>spot buy and hold</td><td>{b["net_return_pct"]}</td><td>{b["max_drawdown_pct"]}</td>'
                     f'<td>{b["sharpe"]}</td><td>1</td><td>-</td><td>-</td><td class="muted">benchmark to beat</td></tr>')
        p = summary.get("buy_and_hold_perp")
        if p:
            rows += (f'<tr><td>perp buy and hold</td><td>{p["net_return_pct"]}</td><td>{p["max_drawdown_pct"]}</td>'
                     f'<td>{p["sharpe"]}</td><td>1</td><td>-</td><td>-</td><td class="muted">pays funding</td></tr>')
        for name, r in summary["strategies"].items():
            s = r["out_of_sample"]
            tone = "good" if r["verdict"].startswith("EDGE") else "bad"
            rows += (f'<tr><td>{name}</td><td>{s["net_return_pct"]}</td><td>{s["max_drawdown_pct"]}</td>'
                     f'<td>{s["sharpe"]}</td><td>{s["trades"]}</td><td>{s["win_rate_pct"]}</td>'
                     f'<td>{r["double_cost_return_pct"]}</td><td class="{tone}">{r["verdict"]}</td></tr>')
        parts.append('<table><tr><th>strategy</th><th>return %</th><th>max drawdown %</th><th>Sharpe</th>'
                     f'<th>trades</th><th>win %</th><th>at 2x costs %</th><th>verdict</th></tr>{rows}</table>')
        eth = summary.get("eth_check")
        if eth:
            o = eth["out_of_sample"]
            parts.append(f'<p>Same rules on {eth["symbol"]}: {eth["strategy"]} return {o["net_return_pct"]} %, '
                         f'Sharpe {o["sharpe"]} (spot {eth["spot_sharpe"]}), drawdown {o["max_drawdown_pct"]} % '
                         f'&rarr; <b>{eth["verdict"]}</b></p>')
        mix = summary.get("doom_mix_parts")
        if mix:
            bars = "".join(
                f'<tr><td>{html.escape(n)}</td><td><div class="bar" style="width:{c["windows_with_vote_pct"]:.0f}%"></div></td>'
                f'<td>{c["windows_with_vote_pct"]:.0f} %</td></tr>'
                for n, c in sorted(mix["components"].items(), key=lambda kv: -kv[1]["windows_with_vote_pct"]))
            nf = mix["news_filter"]
            parts.append('<h3>Doom mix: which ideas earned a vote</h3>'
                         f'<table><tr><th>idea</th><th style="width:50%"></th><th>windows</th></tr>{bars}</table>'
                         f'<p class="muted">News filter: Sharpe {nf["off"]["sharpe"]} off, {nf["on"]["sharpe"]} on.</p>')
        lev = summary.get("leverage_table")
        if lev:
            rows = "".join(
                f'<tr><td>{html.escape(r["sizing"])}</td><td>{r["net_return_pct"]}</td>'
                f'<td>{r["max_drawdown_pct"]}</td><td>{r["sharpe"]}</td>'
                f'<td class="{"bad" if r["liquidations"] else ""}">{r["liquidations"]}</td>'
                f'<td>{r["avg_leverage"]}</td><td>{r["max_leverage_used"]}</td></tr>'
                for r in lev["rows"])
            parts.append(f'<h3>Leverage test: {html.escape(lev["strategy"])}</h3>'
                         '<table><tr><th>position size</th><th>return %</th><th>max drawdown %</th>'
                         '<th>Sharpe</th><th>liquidations</th><th>avg lev</th><th>max lev</th></tr>'
                         f'{rows}</table>')
        for name in summary["strategies"]:
            eq = _read_csv(f"equity_{name}.csv")
            if len(eq):
                parts.append(f"<h3>{name}</h3>" + line_chart(eq["equity"], color="#10b981"))
    else:
        parts.append('<p class="muted">No backtest yet. Run <code>python run_all.py</code>.</p>')

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="60"><title>{config.BOT_NAME} {config.VERSION}</title>
<style>
body {{ font-family: system-ui, sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:20px; }}
main {{ max-width: 820px; margin: auto; }}
h1 {{ font-size: 22px; margin: 0 0 4px; }} h2 {{ font-size: 18px; margin-top: 32px; }} h3 {{ font-size: 15px; color:#94a3b8; }}
.badge {{ font-size: 12px; background:#334155; padding:2px 8px; border-radius:10px; vertical-align: middle; }}
.cards {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(150px,1fr)); gap:10px; }}
.card {{ background:#1e293b; border-radius:10px; padding:12px; }}
.label {{ font-size:12px; color:#94a3b8; }} .value {{ font-size:20px; margin-top:4px; }}
.good, .good .value {{ color:#34d399; }} .bad, .bad .value {{ color:#f87171; }}
.muted {{ color:#94a3b8; font-size:13px; }} .warn {{ color:#fbbf24; }}
.chart {{ width:100%; height:180px; background:#1e293b; border-radius:10px; }}
.axis {{ display:flex; justify-content:space-between; font-size:11px; color:#64748b; }}
table {{ width:100%; border-collapse: collapse; font-size:13px; }}
th, td {{ text-align:left; padding:6px; border-bottom:1px solid #334155; }}
.bar {{ height:10px; background:#3b82f6; border-radius:5px; }}
.verdict {{ background:#1e293b; border-radius:10px; padding:14px; margin-top:16px; font-size:15px; }}
code {{ background:#334155; padding:1px 5px; border-radius:4px; }}
</style></head><body><main>
<h1>{config.BOT_NAME} {config.VERSION} <span class="badge">{config.SYMBOL} perpetual, Lighter</span></h1>
<div class="muted">Updated {updated}. No real orders are ever sent.</div>
{''.join(parts)}
</main></body></html>"""
    with open(PAGE, "w", encoding="utf-8") as f:
        f.write(page)
    return PAGE


if __name__ == "__main__":
    print("written", build())
