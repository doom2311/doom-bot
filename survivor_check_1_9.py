"""
survivor_check_1_9.py  -  would the results hold with coins that died?  (optional)

Why this matters: the 20 coins in every 1.9 test were picked in 2026 from coins
that are still alive and still listed. Coins that collapsed on the way (LUNA in
May 2022, FTT and SRM with FTX in Nov 2022) are missing, so the backtest never
held a coin that went to zero. That is "survivorship bias". A Swiss study of
3,904 coins (2014-2021) put it at about 1 % a year for big-coin books and far
more for equal-weight books of small coins. A long-only book suffers from it
most; a long/short trend book may even have profited from the crashes.

What it does:
  1. Downloads Binance's archive for a few big perps that later died or were
     replaced (public data, no key; coins the archive doesn't have are skipped).
  2. Reruns every 1.9 test on the normal coins plus those, with the same
     settings, and shows the Sharpe before and after.

Decided before the run (RESEARCH_1_9.md 4b): a test that passes without the
dead coins but falls under Sharpe 0.8 with them is paper-test only, marked
"could be survivor luck".

    python survivor_check_1_9.py              (needs internet: Binance's public archive)
    python survivor_check_1_9.py --synthetic  (fake data, checks the script only)

Saves results/survivor_check_1_9.json. Reads public data only: no orders, no keys.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

import config
import panel
import portfolio_lab as L

OUT = os.path.join(config.RESULTS_DIR, "survivor_check_1_9.json")
# Big Binance perps from before 2022 that later crashed, were delisted or were replaced.
# Fixed before any run; the archive may not have all of them (those are skipped).
DEAD = ["LUNAUSDT", "FTTUSDT", "SRMUSDT", "RAYUSDT", "MATICUSDT", "OCEANUSDT", "EOSUSDT"]


def compare(D_base, D_more, holdout_start, say=print):
    """Rerun every 1.9 test on both panels. Returns {test: {...}}."""
    quiet = lambda *a: None
    tests = [(n, L.FAMILIES_1_9[n][4]) for n in L.FAMILIES_1_9] + [("max_breakout", 0.10)]
    rows = {}
    say(f"\n{'test':24s}{'Sharpe now':>11}{'with dead':>11}{'holdout now':>13}{'with dead':>11}  verdict")
    for name, tv in tests:
        label = name if name != "max_breakout" else "max_breakout@10%"
        try:
            a = L.evaluate(name, D_base, L.DAY, holdout_start, quiet, target_vol=tv)
            b = L.evaluate(name, D_more, L.DAY, holdout_start, quiet, target_vol=tv)
        except Exception as e:
            say(f"{label:24s} skipped ({type(e).__name__})")
            continue
        if a is None or b is None:
            say(f"{label:24s} skipped (not enough data)")
            continue
        ok_a = L.gate(a)[0] and a["holdout"]["sharpe"] > 0
        ok_b = L.gate(b)[0] and b["holdout"]["sharpe"] > 0
        verdict = ("passes either way" if ok_a and ok_b else
                   "could be survivor luck: paper only" if ok_a else
                   "passes only with dead coins: treat as no edge" if ok_b else
                   "fails either way")
        rows[label] = {"sharpe": a["oos"]["sharpe"], "sharpe_dead": b["oos"]["sharpe"],
                       "holdout": a["holdout"]["sharpe"], "holdout_dead": b["holdout"]["sharpe"],
                       "verdict": verdict}
        say(f"{label:24s}{a['oos']['sharpe']:>11}{b['oos']['sharpe']:>11}"
            f"{a['holdout']['sharpe']:>13}{b['holdout']['sharpe']:>11}  {verdict}")
    return rows


def fake_inputs():
    """Fake market where 2 extra coins trend up for a while, then fall 95 % in a week and stop
    trading (like LUNA)."""
    D = panel.synthetic_daily(n_coins=10, years=6, seed=11, momentum=0.6)
    idx = D["ret"].index
    rng = np.random.default_rng(3)
    more = {k: (v.copy() if isinstance(v, pd.DataFrame) else v) for k, v in D.items()}
    for j, (start, crash) in enumerate([(200, 800), (400, 1100)]):
        name = f"DEAD{j}USDT"
        r = pd.Series(np.nan, index=idx)
        r.iloc[start:crash] = rng.normal(0.004, 0.05, crash - start)   # a long run-up
        r.iloc[crash:crash + 7] = -0.35                                  # about -95 % in a week
        for key, tab in more.items():                                    # new column everywhere
            if isinstance(tab, pd.DataFrame) and list(tab.columns) == list(D["ret"].columns) + \
                    [f"DEAD{k}USDT" for k in range(j)]:
                tab[name] = np.nan
        more["ret"][name] = r
        more["funding"][name] = 0.0
        more["close"][name] = 100 * (1 + r).cumprod()                 # NaN before listing and after death
        more["dollar_volume"][name] = D["dollar_volume"].median(axis=1).where(r.notna())
    return D, more, []


def real_inputs():
    import data
    import research_1_9 as R
    D = R.get_data(False)
    got = []
    for c in DEAD:
        try:
            data.download_binance(c, start="2020-01")
            got.append(c)
        except Exception as e:
            print(f"  {c}: not in Binance's archive ({type(e).__name__}), skipped")
    more = panel.load_daily(list(D["ret"].columns) + got, with_oi=True)
    return D, more, got


def main():
    synthetic = "--synthetic" in sys.argv
    if synthetic:
        print("FAKE DATA: checks the script only.")
        D, more, got = fake_inputs()
        got = [c for c in more["ret"].columns if c.startswith("DEAD")]
    else:
        print("Downloading coins that died (public archive, a few minutes the first time)...")
        D, more, got = real_inputs()
    if not got:
        print("None of the dead coins could be downloaded; nothing to compare.")
        return
    print("Added: " + ", ".join(c.replace("USDT", "") for c in got))
    end = D["ret"].index[-1].floor("1D")
    hold = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    rows = compare(D, more, hold)
    report = {"synthetic": synthetic, "added": got, "tests": rows}
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    out = OUT.replace(".json", "_synthetic.json") if synthetic else OUT
    with open(out, "w") as f:
        json.dump(report, f, indent=1)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
