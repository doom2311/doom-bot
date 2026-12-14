"""
funding_gap_1_9.py  -  does Lighter charge longs more funding than Binance?  (optional)

Why this matters: every backtest uses Binance's funding history, because Lighter
has only a short history. Funding is the "rent" a long position pays (shorts
receive it). Lighter's funding has a built-in base rate of 0.01 % per 8 hours
(about 11 % a year) whenever its price sits close to the index, like Hyperliquid
and BitMEX. In Q3 2025 Binance averaged about 6 % a year on BTC, Hyperliquid
about 13 % (BitMEX research). If Lighter sits nearer Hyperliquid, every long book
pays several % a year more on Lighter than the backtest charged, and every short
earns that much more.

What it does:
  1. Downloads Lighter's hourly funding for the last 365 days (BTC, ETH, SOL and
     up to 7 more of our coins), and compares each with Binance's on the same days.
  2. Takes the middle (median) gap, in % a year.
  3. Reruns every 1.9 test with that gap added to every coin's funding
     (longs pay it, shorts earn it), and shows the Sharpe before and after.

Decided before the run (RESEARCH_1_9.md 4b): a test that passes with Binance
funding but fails with Lighter's (Sharpe under 0.8 or a losing holdout) is
paper-test only, marked "depends on cheap funding".

    python funding_gap_1_9.py              (needs internet: Lighter's public API, no key)
    python funding_gap_1_9.py --synthetic  (fake data, checks the script only)

Saves results/funding_gap_1_9.json. Reads public data only: no orders, no keys.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

import config
import panel
import portfolio_lab as L

OUT = os.path.join(config.RESULTS_DIR, "funding_gap_1_9.json")
MAJORS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
MAX_COINS = 10


def measure_gap(lighter_daily, binance_daily):
    """lighter_daily: {coin: daily summed funding (fraction)}; binance_daily: DataFrame of the same.
    Fixes two things we can't be sure of in Lighter's API answer: if the numbers look like
    percents (over 300 % a year), divide by 100; if they move opposite to Binance's, flip
    the sign. Returns {coin: {...}} with yearly % for each venue and the gap."""
    out = {}
    for coin, lf in lighter_daily.items():
        if coin not in binance_daily.columns:
            continue
        both = pd.concat([lf.rename("L"), binance_daily[coin].rename("B")], axis=1, sort=True).dropna()
        both = both[both["B"] != 0]                  # Binance days with no funding row = missing data
        if len(both) < 60:
            continue
        note = []
        if abs(both["L"].mean() * 365) > 3.0:
            both["L"] /= 100.0
            note.append("divided by 100 (API gave percent)")
        corr = both["L"].corr(both["B"])
        if corr < 0:
            both["L"] = -both["L"]
            note.append("sign flipped (API sign is opposite)")
        lt, bt = both["L"].mean() * 365 * 100, both["B"].mean() * 365 * 100
        out[coin] = {"days": len(both), "lighter_pct_yr": round(lt, 2), "binance_pct_yr": round(bt, 2),
                     "gap_pct_yr": round(lt - bt, 2), "corr": round(abs(corr), 2), "note": ", ".join(note)}
    return out


def shifted(D, gap_per_year):
    """A copy of the daily panel where every listed coin pays `gap_per_year` more funding."""
    D2 = dict(D)
    listed = D["ret"].notna()
    D2["funding"] = D["funding"] + (gap_per_year / 365.0) * listed.astype(float)
    return D2


def lighter_daily_funding(coins, say=print):
    import data
    ids = {str(s).upper(): mid for s, mid, *_ in data.lighter_markets()}
    end = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    start = end - 365 * 86_400_000
    out = {}
    for c in coins:
        mid = ids.get(c.replace("USDT", ""))
        if mid is None:
            continue
        try:
            f = data.lighter_fundings(mid, start, end, quiet=True)
        except Exception as e:
            say(f"  {c}: Lighter funding download failed ({type(e).__name__})")
            continue
        if f.empty:
            continue
        out[c] = f.set_index("time")["funding_rate"].astype(float).resample("1D").sum(min_count=1)
        say(f"  {c}: {len(f)} hours of Lighter funding")
    return out


def fake_inputs():
    """Fake coins, plus fake 'Lighter' funding = Binance + 6 % a year, sent in percent with the
    sign flipped (both quirks must be caught)."""
    D = panel.synthetic_daily(n_coins=8, years=6, seed=11, momentum=0.6)
    rng = np.random.default_rng(2)
    light = {}
    for c in list(D["funding"].columns)[:5]:
        b = D["funding"][c].iloc[-365:]
        light[c] = -100 * (b + 0.06 / 365 + rng.normal(0, 0.00005, len(b)))
    return D, light


def main():
    synthetic = "--synthetic" in sys.argv
    if synthetic:
        print("FAKE DATA: checks the script only.")
        D, light = fake_inputs()
    else:
        import research_1_9 as R
        D = R.get_data(False)
        coins = [c for c in MAJORS if c in D["ret"].columns]
        coins += [c for c in D["ret"].columns if c not in coins][:MAX_COINS - len(coins)]
        print("Downloading Lighter funding (public API, last 365 days)...")
        light = lighter_daily_funding(coins)
    gaps = measure_gap(light, D["funding"])
    if not gaps:
        print("No overlap between Lighter and Binance funding; nothing to compare.")
        return
    print("\nFunding, % a year that a 1x long pays (shorts earn it):")
    for c, g in gaps.items():
        print(f"  {c.replace('USDT', ''):6s} Lighter {g['lighter_pct_yr']:6.2f}   Binance {g['binance_pct_yr']:6.2f}"
              f"   gap {g['gap_pct_yr']:+6.2f}   ({g['days']} days{'; ' + g['note'] if g['note'] else ''})")
    gap = float(np.median([g["gap_pct_yr"] for g in gaps.values()])) / 100
    print(f"\nMiddle gap: {gap * 100:+.2f} % a year. Rerunning every 1.9 test with it...")

    end = D["ret"].index[-1].floor("1D")
    hold = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    D2 = shifted(D, gap)
    quiet = lambda *a: None
    tests = [(n, L.FAMILIES_1_9[n][4]) for n in L.FAMILIES_1_9] + [("max_breakout", 0.10)]
    rows = {}
    print(f"\n{'test':24s}{'Sharpe now':>11}{'with gap':>10}{'holdout now':>13}{'with gap':>10}  verdict")
    for name, tv in tests:
        try:
            a = L.evaluate(name, D, L.DAY, hold, quiet, target_vol=tv)
            b = L.evaluate(name, D2, L.DAY, hold, quiet, target_vol=tv)
        except Exception as e:
            print(f"{name:24s} skipped ({type(e).__name__})")
            continue
        if a is None or b is None:
            print(f"{name:24s} skipped (not enough data)")
            continue
        ok_a = L.gate(a)[0] and a["holdout"]["sharpe"] > 0
        ok_b = L.gate(b)[0] and b["holdout"]["sharpe"] > 0
        verdict = ("passes either way" if ok_a and ok_b else
                   "depends on cheap funding: paper only" if ok_a else
                   "passes only with Lighter funding (shorts earn more): treat as no edge" if ok_b else
                   "fails either way")
        label = name if name != "max_breakout" else "max_breakout@10%"
        rows[label] = {"sharpe": a["oos"]["sharpe"], "sharpe_gap": b["oos"]["sharpe"],
                       "holdout": a["holdout"]["sharpe"], "holdout_gap": b["holdout"]["sharpe"],
                       "verdict": verdict}
        print(f"{label:24s}{a['oos']['sharpe']:>11}{b['oos']['sharpe']:>10}"
              f"{a['holdout']['sharpe']:>13}{b['holdout']['sharpe']:>10}  {verdict}")
    report = {"synthetic": synthetic, "coins": gaps, "median_gap_pct_yr": round(gap * 100, 2), "tests": rows}
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    out = OUT.replace(".json", "_synthetic.json") if synthetic else OUT
    with open(out, "w") as f:
        json.dump(report, f, indent=1)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
