"""
books.py  -  the paper (fake money) books: compute, log, report.

Catch-up is free: every rule only looks at days that already closed, so recomputing a book
from its start day gives exactly what a bot running every day would have done. A run that
was missed (GitHub skipped it, an exchange was down) loses nothing; the next run fills in
every missed day in the log.

Files written (results/):
  latest.md      short report for a person
  summary.json   the same, for scripts
  log.csv        append-only: one row per book per day (never rewritten)
  runs.csv       append-only: one row per run (source, self-tests, status)
"""
import csv
import glob
import json
import math
import os

import pandas as pd

from . import engine, ideas  # noqa: F401  (ideas adds research families to engine.FAMILIES)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FIELDS = ["date", "book", "version", "daily_return", "equity", "gross_leverage", "positions"]
RUN_FIELDS = ["run_utc", "as_of", "source", "coins", "funding_unit", "selftests", "status", "note"]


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


def load_specs(root=ROOT):
    """Champion books + registered challengers. Returns {book_id: spec}."""
    champ = read_json(os.path.join(root, "strategies", "champion.json"))
    if not champ:
        raise RuntimeError("strategies/champion.json missing")
    out = {}
    for name, b in champ["books"].items():
        out[f"champion/{name}"] = dict(b, version=champ["version"], role="champion", name=name)
    for p in sorted(glob.glob(os.path.join(root, "strategies", "challengers", "*.json"))):
        c = read_json(p)
        if not c or c.get("retired"):
            continue
        out[f"challenger/{c['name']}"] = dict(c, version=c.get("version", c["name"]), role="challenger")
    return out


def normal_range(sharpe, vol, days):
    """90 % range of the result after `days` if the backtest is right (low %, high %, chance down %)."""
    if not sharpe or not vol or days < 1:
        return None
    t = days / 365.0
    mu, sd = sharpe * vol * t, vol * math.sqrt(t)
    p_down = 0.5 * math.erfc(mu / sd / math.sqrt(2))
    return [round((mu - 1.645 * sd) * 100, 1), round((mu + 1.645 * sd) * 100, 1), round(p_down * 100)]


def compute(P, spec):
    """Recompute one book from scratch on the panel. Returns a dict of series and the book now."""
    func = engine.FAMILIES[spec["family"]]
    w = func(P, **(spec.get("settings") or {}))
    r = engine.run(w, P, engine.DAY, spec.get("target_vol"))
    start = pd.Timestamp(spec["start"], tz="UTC")
    pnl = r["pnl"].loc[r["pnl"].index >= start]
    cash = float(spec.get("start_cash", 1000.0))
    eq = cash * (1 + pnl).cumprod()
    W = r["weights"]
    return {"pnl": pnl, "equity": eq, "weights": W, "gross": r["gross"], "wiped": r["wiped"],
            "start": start, "cash": cash}


def _positions(row):
    return {c: round(float(x), 4) for c, x in row.items() if abs(float(x)) > 0.0005}


def read_log(path):
    if not os.path.exists(path):
        return pd.DataFrame(columns=LOG_FIELDS)
    return pd.read_csv(path, dtype={"date": str, "book": str})


def append_log(path, rows):
    new = not os.path.exists(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow(r)


def update(P, specs, results_dir, say=print):
    """Recompute every book, append the days not logged yet, and return the per-book summary."""
    log_path = os.path.join(results_dir, "log.csv")
    log = read_log(log_path)
    last_day = P["close"].index[-1]
    out, new_rows, revisions = {}, [], []
    for book_id, spec in specs.items():
        try:
            b = compute(P, spec)
        except Exception as e:
            say(f"books: {book_id} failed ({type(e).__name__}: {e})")
            out[book_id] = {"error": f"{type(e).__name__}: {e}"[:200]}
            continue
        mine = log[log["book"] == book_id]
        logged = dict(zip(mine["date"], mine["equity"]))
        # day before start: the first positions (decided at that close), no return yet
        days = [b["start"] - pd.Timedelta(days=1)] + list(b["pnl"].index)
        for d in days:
            if d > last_day or d not in b["weights"].index:
                continue
            key = f"{d:%Y-%m-%d}"
            eq = float(b["equity"].get(d, b["cash"]))
            if key in logged:
                old = float(logged[key])
                if abs(old - eq) > 0.005 * b["cash"]:
                    revisions.append(f"{book_id} {key}: logged {old:.2f}, now {eq:.2f}")
                continue
            ret = b["pnl"].get(d)
            new_rows.append({"date": key, "book": book_id, "version": spec["version"],
                             "daily_return": "" if ret is None or pd.isna(ret) else f"{float(ret):.6f}",
                             "equity": f"{eq:.2f}",
                             "gross_leverage": f"{float(b['gross'].get(d, 0.0)):.3f}",
                             "positions": json.dumps(_positions(b["weights"].loc[d]), sort_keys=True)})
        pnl = b["pnl"]
        eq_now = float(b["equity"].iloc[-1]) if len(b["equity"]) else b["cash"]
        book_now = b["weights"].iloc[-1]
        ret_pct = round((eq_now / b["cash"] - 1) * 100, 2)
        st = engine.stats(pnl) if len(pnl) > 2 else {"sharpe": None, "max_dd_pct": 0.0}
        out[book_id] = {
            "role": spec["role"], "name": spec["name"], "version": spec["version"],
            "family": spec["family"], "settings": spec.get("settings"), "target_vol": spec.get("target_vol"),
            "start": spec["start"], "days": int(len(pnl)), "start_cash": b["cash"],
            "equity": round(eq_now, 2), "return_pct": ret_pct,
            "sharpe": st.get("sharpe"), "max_dd_pct": st.get("max_dd_pct"), "wiped": b["wiped"],
            "normal_range": normal_range(spec.get("oos_sharpe"), spec.get("target_vol"), len(pnl)),
            "gross_leverage": round(float(book_now.abs().sum()), 3),
            "positions": _positions(book_now),
            "dollars": {c: round(abs(x) * eq_now, 2) for c, x in _positions(book_now).items()},
            "ref_prices": {c: float(P["close"][c].iloc[-1]) for c in _positions(book_now)},
        }
    if new_rows:
        append_log(log_path, sorted(new_rows, key=lambda r: (r["date"], r["book"])))
    say(f"books: {len(out)} book(s) up to {last_day:%Y-%m-%d}; {len(new_rows)} new log row(s)")
    return {"as_of": f"{last_day:%Y-%m-%d}", "books": out, "new_rows": len(new_rows), "revisions": revisions}


def append_run(results_dir, row):
    path = os.path.join(results_dir, "runs.csv")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=RUN_FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in RUN_FIELDS})


def _pct(x):
    return "n/a" if x is None else f"{x:+.2f} %"


def report_md(summary, prices, selftests, run_utc, btc=None):
    lines = ["# Doom Bot cloud: paper results (fake money)", "",
             f"- Last whole day: **{summary['as_of']}** (UTC). Run at {run_utc} UTC.",
             f"- Prices: **{prices.get('source')}** ({len(prices.get('coins', []))} coins). "
             f"Tried: {'; '.join(f'{k} {v}' for k, v in prices.get('tried', {}).items())}.",
             f"- Funding unit: {prices.get('funding_unit')}. Self-tests: {selftests}.", ""]
    if btc is not None:
        lines += [f"- For comparison, BTC held since {btc[0]}: {_pct(btc[1])}.", ""]
    for book_id, b in summary["books"].items():
        if "error" in b:
            lines += [f"## {book_id}", "", f"Failed this run: {b['error']}", ""]
            continue
        rng = b["normal_range"]
        lines += [f"## {book_id}  ({b['family']} {b['settings']}, {int((b['target_vol'] or 0) * 100)} % yearly volatility)", "",
                  f"- Started {b['start']} with ${b['start_cash']:,.0f}; {b['days']} day(s) so far.",
                  f"- Equity **${b['equity']:,.2f}** ({_pct(b['return_pct'])}); worst drop {b['max_dd_pct']} %"
                  + (f"; Sharpe {b['sharpe']}" if b['sharpe'] is not None and b['days'] >= 30 else "") + ".",
                  (f"- Normal range if the backtest is right: {rng[0]} % to {rng[1]} % "
                   f"(down {rng[2]} % of the time)." if rng else "- Normal range: no backtest number to compare with."),
                  f"- Held now ({b['gross_leverage']}x in total):"]
        if b["positions"]:
            for c, x in sorted(b["positions"].items(), key=lambda kv: -abs(kv[1])):
                lines.append(f"  - {c}: {'long' if x > 0 else 'short'} {abs(x) * 100:.1f} % of the account "
                             f"(${b['dollars'][c]:,.2f}) from {b['ref_prices'][c]:g}")
        else:
            lines.append("  - nothing (cash)")
        lines.append("")
    if summary.get("revisions"):
        lines += ["## Data revisions", "", "Recomputed history differs from the log (the exchange corrected old candles); "
                  "the log keeps what was recorded on the day:", ""] + [f"- {r}" for r in summary["revisions"][:20]] + [""]
    if prices.get("missing"):
        lines += [f"Not listed on {prices.get('source')}: {', '.join(prices['missing'])}.", ""]
    lines += ["Fake money only. Nothing here sends an order or uses a key."]
    return "\n".join(lines) + "\n"
