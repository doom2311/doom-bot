"""
weekly_review.py  -  compares each challenger with the champion book it challenges.
Read-only: it never changes a rule. It writes results/weekly_review.md.

Promotion rule (fixed Dec 14 2026, before any forward day):
  - only forward days count: days on or after the challenger's registered start,
    on which both books have a logged return (neither was tuned on them);
  - at least 28 such days;
  - the challenger's mean daily return beats the champion's, and a one-sided paired
    test on the daily differences gives p < 0.05 / (number of active challengers)
    (Bonferroni luck check: more challengers means a stricter bar);
  - and the challenger's worst drop is no deeper than 1.5x the champion's.
If all hold: PROMOTE (done by hand in a session: old champion to archive/, never deleted).
"""
import math
import os

import pandas as pd

from doom import books

ROOT = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(ROOT, "results")
MIN_DAYS = 28
ALPHA = 0.05


def p_one_sided(diff):
    n = len(diff)
    sd = diff.std()
    if n < 3 or sd == 0 or math.isnan(sd):
        return 1.0
    t = diff.mean() / (sd / math.sqrt(n))
    return 0.5 * math.erfc(t / math.sqrt(2))     # normal approximation, fine from 28 days


def drop(r):
    eq = (1 + r).cumprod()
    return float((eq / eq.cummax() - 1).min()) * 100


def research_section():
    """What the history tests found in the last 7 days, and what is still queued."""
    p = os.path.join(RESULTS, "research", "log.csv")
    queue = books.read_json(os.path.join(ROOT, "strategies", "research_queue.json"), {"ideas": []})["ideas"]
    out = ["", "## Research this week (history tests)", ""]
    if not os.path.exists(p):
        return out + ["No research results yet."]
    log = pd.read_csv(p, dtype=str)
    week = log[pd.to_datetime(log["tested_utc"], utc=True) >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=7)]
    for _, r in week.iterrows():
        out.append(f"- {r['idea']} vs {r['challenges']}: Sharpe {float(r['sharpe']):.2f} vs "
                   f"{float(r['champ_sharpe']):.2f}, p = {float(r['p_value']):.2f}. **{r['verdict']}**")
    if not len(week):
        out.append("No ideas were tested this week.")
    pending = [i["name"] for i in queue if i["name"] not in set(log["idea"])]
    out += ["", f"Ideas tested so far: {log['idea'].nunique()}. Waiting in the queue: {len(pending)}"
            + (f" ({', '.join(pending)})" if pending else " (add next week's ideas to strategies/research_queue.json)") + "."]
    return out


def main():
    specs = books.load_specs(ROOT)
    log = books.read_log(os.path.join(RESULTS, "log.csv"))
    log = log[log["daily_return"].astype(str).str.len() > 0]
    rets = {b: g.set_index("date")["daily_return"].astype(float) for b, g in log.groupby("book")}
    chal = {k: v for k, v in specs.items() if v["role"] == "challenger"}
    lines = ["# Weekly review", "", f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. "
             f"Active challengers: {len(chal)}. Bar: {MIN_DAYS}+ forward days, p < {ALPHA}/{max(len(chal), 1)}.", ""]
    if not chal:
        lines.append("No challengers registered yet. The champion books keep running.")
    for cid, c in chal.items():
        champ = f"champion/{c['challenges']}"
        a, b = rets.get(cid), rets.get(champ)
        if a is None or b is None:
            lines.append(f"- {cid}: no forward days yet.")
            continue
        both = pd.concat([a, b], axis=1, keys=["c", "k"]).dropna()
        both = both.loc[both.index >= c["start"]]
        n = len(both)
        diff = both["c"] - both["k"]
        p = p_one_sided(diff)
        bar = ALPHA / max(len(chal), 1)
        ok = (n >= MIN_DAYS and diff.mean() > 0 and p < bar
              and drop(both["c"]) >= 1.5 * min(drop(both["k"]), -1e-9))
        verdict = "PROMOTE" if ok else ("WAIT (too few days)" if n < MIN_DAYS else "KEEP CHAMPION")
        lines.append(f"- {cid} vs {champ}: {n} forward days, challenger {both['c'].sum() * 100:+.2f} %, "
                     f"champion {both['k'].sum() * 100:+.2f} %, p = {p:.3f} (bar {bar:.3f}). **{verdict}**")
    lines += research_section()
    out = "\n".join(lines) + "\n"
    with open(os.path.join(RESULTS, "weekly_review.md"), "w", encoding="utf-8") as f:
        f.write(out)
    print(out)


if __name__ == "__main__":
    main()
