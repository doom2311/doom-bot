"""
delay_check_1_9.py  -  does a test still work if the bot trades one day late?  (optional)

Why this matters: every test decides at a daily close and trades at that close.
On your laptop the bot may be asleep, Lighter may be slow, or the daily candle
may arrive late. A slow trend edge (weeks to months) should hardly notice one
day of delay. If a test's profit disappears when it trades one day late, the
profit came from the first day after the signal, which is the part most likely
to be a data quirk or to be gone in real trading.

What it does: reruns every 1.9 test twice with the same settings, once as
normal and once with every trade made one day later, and shows both Sharpes.

Decided before the run (RESEARCH_1_9.md 4b): a test that passes normally but
loses more than half its Sharpe, or whose holdout turns negative, when it
trades one day late is paper-test only, marked "depends on same-day trading".

    python delay_check_1_9.py              (uses the data research_1_9.py downloaded)
    python delay_check_1_9.py --synthetic  (fake data, checks the script only)

Saves results/delay_check_1_9.json. Reads data only: no orders, no keys.
"""
import json
import os
import sys

import pandas as pd

import config
import panel
import portfolio_lab as L

OUT = os.path.join(config.RESULTS_DIR, "delay_check_1_9.json")


def one_day_late(func):
    """The same strategy, but every weight is used one day later."""
    def late(P, **p):
        w = func(P, **p)
        return None if w is None else w.shift(1).fillna(0.0)
    return late


def evaluate_late(name, D, hold, tv):
    """Run evaluate() with the strategy delayed by one day, then put the original back."""
    original = L.ALL_FAMILIES[name]
    L.ALL_FAMILIES[name] = (one_day_late(original[0]),) + tuple(original[1:])
    try:
        return L.evaluate(name, D, L.DAY, hold, lambda *a: None, target_vol=tv)
    finally:
        L.ALL_FAMILIES[name] = original


def verdict(a, b):
    ok_a = L.gate(a)[0] and a["holdout"]["sharpe"] > 0
    if not ok_a:
        return "fails anyway"
    s_a, s_b = a["oos"]["sharpe"], b["oos"]["sharpe"]
    if s_b < 0.5 * s_a or b["holdout"]["sharpe"] <= 0:
        return "depends on same-day trading: paper only"
    return "still works one day late"


def compare(D, hold, say=print):
    tests = [(n, L.FAMILIES_1_9[n][4]) for n in L.FAMILIES_1_9] + [("max_breakout", 0.10)]
    rows = {}
    say(f"\n{'test':24s}{'Sharpe':>8}{'1 day late':>12}{'holdout':>9}{'1 day late':>12}  verdict")
    for name, tv in tests:
        label = name if name != "max_breakout" else "max_breakout@10%"
        try:
            a = L.evaluate(name, D, L.DAY, hold, lambda *x: None, target_vol=tv)
            b = evaluate_late(name, D, hold, tv)
        except Exception as e:
            say(f"{label:24s} skipped ({type(e).__name__})")
            continue
        if a is None or b is None:
            say(f"{label:24s} skipped (not enough data)")
            continue
        v = verdict(a, b)
        rows[label] = {"sharpe": a["oos"]["sharpe"], "sharpe_late": b["oos"]["sharpe"],
                       "holdout": a["holdout"]["sharpe"], "holdout_late": b["holdout"]["sharpe"],
                       "verdict": v}
        say(f"{label:24s}{a['oos']['sharpe']:>8}{b['oos']['sharpe']:>12}"
            f"{a['holdout']['sharpe']:>9}{b['holdout']['sharpe']:>12}  {v}")
    return rows


def main():
    synthetic = "--synthetic" in sys.argv
    if synthetic:
        print("FAKE DATA: checks the script only.")
        D = panel.synthetic_daily(n_coins=10, years=6, seed=11, momentum=0.6)
    else:
        import research_1_9 as R
        D = R.get_data(False)
    end = D["ret"].index[-1].floor("1D")
    hold = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    rows = compare(D, hold)
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    out = OUT.replace(".json", "_synthetic.json") if synthetic else OUT
    with open(out, "w") as f:
        json.dump({"synthetic": synthetic, "tests": rows}, f, indent=1)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
