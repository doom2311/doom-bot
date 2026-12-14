"""
verdict_1_9.py  -  one table with the final answer for every 1.9 test.

research_1_9.py and the optional checks (funding_gap, survivor_check,
delay_check) each print their own table. This script reads all their saved
results and applies the rules written in RESEARCH_1_9.md section 4b BEFORE
any real run, so nobody (me included) can bend them after seeing numbers.

Run it after research_1_9.py, and again after any optional check:

    python verdict_1_9.py
    python verdict_1_9.py --synthetic   (reads the fake-data results instead)

It only reads files in results/. No orders, no keys, no internet.
"""
import json
import os
import sys

import config

LUCK_DSR = 0.95          # 4b: DSR 0.95 or more
CHECK_DAY_MIN = 0.80     # 4b: tsmom must keep Sharpe 0.8 on every check day
DROP_ONLY = ["worst drop under 30 %"]

# the optional checks, the verdict text each uses for "not OK", and the 4b label
CHECKS = [("funding_gap_1_9", "depends on cheap funding", "Lighter funding"),
          ("survivor_check_1_9", "could be survivor luck", "dead coins"),
          ("delay_check_1_9", "depends on same-day trading", "one day late")]


def _read(name, synthetic):
    path = os.path.join(config.RESULTS_DIR, name + ("_synthetic" if synthetic else "") + ".json")
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def label_of(name):
    return name   # optional checks use the same names, e.g. "max_breakout@10%"


def verdict(name, t, summary, checks):
    """Returns (final status, list of reasons, list of checks not run yet)."""
    hi = (summary.get("luck_bar") or [None, None])[1]
    pbo = summary.get("pbo")
    not_run = [lab for key, _, lab in CHECKS if checks.get(key) is None]
    if not t["pass"]:
        if name == "max_breakout@10%":
            return "paper at half size (planned 1.8 lead, not evidence)", [], not_run
        if t["failed"] == DROP_ONLY:
            return "paper at half size (failed only the drop check)", [], not_run
        if name.startswith("max_breakout@"):
            return "not used (only the 10 % size is paper-tested)", [], not_run
        return "no edge", [], not_run
    reasons = []
    if pbo is not None and pbo >= 0.5:
        reasons.append(f"PBO {pbo} (0.5+ means every pass is treated as luck)")
    if hi is not None and t["sharpe"] <= hi:
        reasons.append(f"Sharpe {t['sharpe']} not above the luck bar {hi}")
    if t.get("dsr") is None or t["dsr"] < LUCK_DSR:
        reasons.append(f"DSR {t.get('dsr')} under {LUCK_DSR}")
    days_key = {"tsmom_28_5": "tsmom_days", "tsmom_index_28_5": "index_days"}.get(name)
    if days_key and summary.get(days_key):
        low = min(summary[days_key])
        if low < CHECK_DAY_MIN:
            reasons.append(f"depends on the check day (worst day Sharpe {low})")
    for key, bad, lab in CHECKS:
        row = ((checks.get(key) or {}).get("tests") or {}).get(label_of(name))
        if row and bad in row.get("verdict", ""):
            reasons.append(f"{bad} ({lab} check)")
    if name.startswith("max_breakout@"):
        if name != "max_breakout@10%":
            return "not used (only the 10 % size is paper-tested)", [], []
        return "paper at half size (planned)", reasons, not_run
    if reasons:
        return "paper only (no real money from 1.9)", reasons, not_run
    return "CANDIDATE: paper test 3 months, then real money only on your yes", [], not_run


def compute(synthetic=False):
    """{test: {"status", "reasons", "not_checked"}} from the saved results, or None before any run.
    The dashboard calls this too, so its verdict column follows the same 4b rules."""
    summary = _read("summary_1_9", synthetic)
    if not summary:
        return None
    checks = {key: _read(key, synthetic) for key, _, _ in CHECKS}
    out = {}
    for name, t in summary["tests"].items():
        status, reasons, not_run = verdict(name, t, summary, checks)
        out[name] = {"status": status, "reasons": reasons, "not_checked": not_run}
    return out


def main():
    synthetic = "--synthetic" in sys.argv
    summary = _read("summary_1_9", synthetic)
    if not summary:
        print("No results yet: run research_1_9.py first" + (" --synthetic" if synthetic else "") + ".")
        return
    checks = {key: _read(key, synthetic) for key, _, _ in CHECKS}
    if synthetic:
        print("FAKE DATA: these verdicts check the script only.\n")
    lo, hi = summary.get("luck_bar") or [None, None]
    print(f"Luck bar {lo} to {hi} (a pass must beat {hi}); PBO {summary.get('pbo')}.\n")
    out = {}
    for name, t in summary["tests"].items():
        status, reasons, not_run = verdict(name, t, summary, checks)
        out[name] = {"status": status, "reasons": reasons, "not_checked": not_run}
        print(f"{name:24s} Sharpe {t['sharpe']:>5}  holdout {t['holdout']:>5}  ->  {status}")
        for r in reasons:
            print(f"{'':28s}- {r}")
        if t["pass"] and not_run:
            print(f"{'':28s}- not checked yet: {', '.join(not_run)} (run the optional scripts)")
    if not any(v["status"].startswith("CANDIDATE") for v in out.values()):
        print("\nNo candidate for real money in 1.9. The paper tests keep running; the gate is not loosened.")
    # The profit ladder from research_1_9.py: the largest safe size for each book, in one line each.
    # It answers "how big", never "whether": real money still follows the verdicts above.
    ladder = _read("ladder_1_9", synthetic) or {}
    if ladder:
        print("\nSIZE (largest size where a 30 % drop stays under 5 % even if the edge halves):")
    for book, b in ladder.items():
        key = "risk" if b.get("unit") == "risk" else "vol"
        pick = [r for r in b.get("rows", []) if r.get(key) == b.get("suggested")]
        if not pick:
            print(f"  {book:24s} no size is safe enough")
            continue
        r = pick[0]
        print(f"  {book:24s} {r['size']}: typical {r['per_month_pct']} %/month ({r.get('per_month_cut', '-')} % if the"
              f" edge halves), typical drop {r['dd_median_pct']} %, bad-year drop {r['dd_worst5_pct']} %")
    path = os.path.join(config.RESULTS_DIR, "verdict_1_9" + ("_synthetic" if synthetic else "") + ".json")
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
