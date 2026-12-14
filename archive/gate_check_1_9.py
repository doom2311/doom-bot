"""
gate_check_1_9.py  -  how much can we trust the 1.9 checks?  (fake data only, optional)

A pro asks two questions about any test before believing it:
  1. False alarm: if NOTHING works, how often does something still "pass"?
  2. Power:       if a small real edge exists, how often does the test find it?

This script answers both on fake markets that look like ours (20 coins, 7 years,
last 12 months held out), using exactly the same tests and gate as research_1_9.py:
  * "no edge"     : prices are pure noise, nothing can work
  * "weak edge"   : a faint hidden trend (trend_ensemble Sharpe about 0.5 on average)
  * "real edge"   : a hidden trend like the papers report (Sharpe about 0.9)
  * "clear edge"  : a strong hidden trend (Sharpe about 1.5)

    python gate_check_1_9.py             (100 fake markets per level, about 15 minutes; resumable)
    python gate_check_1_9.py --seeds 20  (quicker, rougher)

Saves results/gate_check_1_9.json. Nothing here touches real data, orders or keys.
"""
import json
import os
import sys
import time

import config
import panel
import portfolio_lab as L

LEVELS = {"no edge": 0.0, "weak edge": 0.2, "real edge": 0.25, "clear edge": 0.35}
TESTS = list(L.FAMILIES_1_9) + ["max_breakout"]
OUT = os.path.join(config.RESULTS_DIR, "gate_check_1_9.json")


def one_market(momentum, seed):
    """Run every 1.9 test on one fake market. Returns {test: (passed, oos sharpe, holdout sharpe)}."""
    D = panel.synthetic_daily(n_coins=20, years=7, seed=seed, momentum=momentum)
    end = D["ret"].index[-1].floor("1D")
    hold = end - __import__("pandas").Timedelta(days=L.HOLDOUT_DAYS)
    quiet = lambda *a: None
    out = {}
    for name in TESTS:
        tv = L.FAMILIES_1_9[name][4] if name in L.FAMILIES_1_9 else 0.10
        try:
            r = L.evaluate(name, D, L.DAY, hold, quiet, target_vol=tv)
        except Exception:
            r = None
        if r is None:
            continue
        ok, _ = L.gate(r)
        ok = ok and r["holdout"]["sharpe"] > 0
        out[name] = [bool(ok), r["oos"]["sharpe"], r["holdout"]["sharpe"]]
    return out


def main():
    seeds = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 100
    done = {}
    if os.path.exists(OUT) and "--fresh" not in sys.argv:
        with open(OUT) as f:
            done = json.load(f).get("runs", {})
    t0 = time.time()
    for level, m in LEVELS.items():
        for s in range(seeds):
            key = f"{level}|{s}"
            if key in done:
                continue
            done[key] = one_market(m, 1000 + s)
            os.makedirs(config.RESULTS_DIR, exist_ok=True)
            with open(OUT, "w") as f:
                json.dump({"runs": done}, f)
            print(f"{level} market {s + 1}/{seeds} done ({(time.time() - t0) / 60:.1f} min)", flush=True)

    print("\nHOW MUCH CAN WE TRUST THE 1.9 GATE?  (fake markets, same tests and gate as research_1_9.py)\n")
    summary = {}
    for level in LEVELS:
        runs = [v for k, v in done.items() if k.startswith(level + "|")]
        if not runs:
            continue
        any_pass = sum(any(x[0] for x in r.values()) for r in runs) / len(runs)
        per = {}
        for name in TESTS:
            got = [r[name] for r in runs if name in r]
            if got:
                sh = sorted(x[1] for x in got)
                per[name] = {"pass_rate": round(sum(x[0] for x in got) / len(got), 2),
                             "median_sharpe": round(sh[len(sh) // 2], 2)}
        summary[level] = {"markets": len(runs), "something_passed": round(any_pass, 2), "tests": per}
        print(f"{level.upper()} ({len(runs)} fake markets): at least one test passed in {any_pass:.0%} of them")
        for name, p in per.items():
            print(f"   {name:<23} passed {p['pass_rate']:>4.0%}   median Sharpe {p['median_sharpe']}")
        print()
    print("Read it like this: 'no edge' passes are false alarms (want close to 0 %).\n"
          "'weak/real edge' pass rates are the chance a true edge of that size gets found (power).")
    with open(OUT, "w") as f:
        json.dump({"runs": done, "summary": summary}, f, indent=1)


if __name__ == "__main__":
    main()
