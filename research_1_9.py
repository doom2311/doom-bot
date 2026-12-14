"""
research_1_9.py  -  Doom Bot 1.9 research: the pre-registered tests from RESEARCH_1_9.md.

Run on your laptop:
    python research_1_9.py              (uses the coin history 1.8 already downloaded, adds new days)
    python research_1_9.py --fresh      (forget saved progress and test everything again)
    python research_1_9.py --synthetic  (fake data only, to check the script works)

If it stops, run the same command again: finished tests are kept.

What is tested (settings were fixed BEFORE testing, see RESEARCH_1_9.md section 4):
  H1 trend_ensemble          Zarattini/Pagani/Barbon 2025 trend ensemble, long only
  H2 trend_ensemble_ls       the same, long and short
  H3 trend_ensemble_regime   H1, longs only while BTC is above its 200-day average
  H4 max_breakout @10/15/20% the 1.8 lead at smaller sizes
  H5 tsmom_28_5              long-only 28-day trend per coin, checked every 5 days
  H5b tsmom_index_28_5      the AUT paper's own rule: market index, long when its 28-day
                            return is in the top third of its history, else cash
  H6 oi_aggressor            open interest + funding signal (BTC, ETH, SOL)
  H7 carver_ewmac            blend of 4 moving-average speeds, long and short
  H8 combo book              every pass + max_breakout + mix_funding + smc_trendline

The rules (same as 1.8, plus two new checks):
  * The last 12 months are a HOLDOUT that no choice ever looks at.
  * Walk-forward before it; costs per coin, and everything again at 2x costs.
  * Lighter's per-coin maximum leverage is respected (new in 1.9).
  * Luck bar counts every setting ever tried (928 before 1.9, 939 after).
  * NEW: Deflated Sharpe (chance the edge is real after 939 tries) and
    PBO (chance that picking the best backtest picks a dud).

Saves: results/research_1_9.md, results/picks_1_9.json, results/montecarlo_1_9.json
Nothing here sends an order or uses a key.
"""
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import montecarlo as MC
import overfit
import panel
import portfolio_lab as L
from sizing_research import luck_bar

RES = config.RESULTS_DIR
PROGRESS = os.path.join(RES, "research_1_9_progress.json")
PNL_DIR = os.path.join(RES, "research_1_9_pnl")
OLD_PNL_DIR = os.path.join(RES, "research_1_8_pnl")          # 1.8 saved mix_funding / smc_trendline here
TRIED_BEFORE = 928
OI_COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
TESTS = list(L.FAMILIES_1_9) + [f"max_breakout@{int(v * 100)}%" for v in L.MAX_BREAKOUT_VOLS]


def say(*a):
    print(*a, flush=True)


def load_progress(fresh):
    if fresh or not os.path.exists(PROGRESS):
        return {}
    with open(PROGRESS) as f:
        return json.load(f)


def save_progress(done):
    with open(PROGRESS, "w") as f:
        json.dump(done, f, indent=1, default=str)


# ---------------------------------------------------------------
# Data
# ---------------------------------------------------------------
def get_data(synthetic):
    """One daily panel of ~20 coins (open interest changes for BTC/ETH/SOL)."""
    if synthetic:
        say("Using FAKE data (a mild trend planted, nothing else) - only to check the script runs.")
        D = panel.synthetic_daily(n_coins=14, years=6, seed=11, momentum=0.6)
        rng = np.random.default_rng(5)
        oi = pd.DataFrame(np.nan, index=D["ret"].index, columns=D["ret"].columns)
        for c in list(D["ret"].columns)[:3]:
            oi[c] = rng.normal(0, 0.03, len(oi))
        oi.iloc[:700] = np.nan                               # open interest starts later, like the real data
        D["oi_change"] = oi
        return D

    coins = list(panel.COINS)
    listed = panel.lighter_coins(say)
    if listed:
        dropped = [c.replace("USDT", "") for c in coins if c not in listed]
        coins = [c for c in coins if c in listed] or coins
        say(f"Lighter lists {len(coins)} of our {len(panel.COINS)} coins"
            + (f" (not listed: {', '.join(dropped)})" if dropped else "") + "; testing only those.")
    else:
        say("Couldn't read Lighter's market list; testing all 20 coins.")
    say("Updating price + funding history (only new days are downloaded)...")
    panel.download_all(coins, say)
    import data
    for c in OI_COINS:
        if c in coins:
            try:
                data.download_metrics(c, start="2021-12-01", say=say)
            except Exception as e:                           # oi_aggressor is skipped if this fails
                say(f"  open interest download failed for {c}: {e}")
    D = panel.load_daily(coins, with_oi=True)
    holes = panel.gap_report(D)                              # holes too long to fill (over 3 days)
    if holes:
        say("WARNING: some coins have missing days in the downloaded history:")
        for c, day, n in holes[:10]:
            say(f"  {c.replace('USDT', '')}: {n} days missing from {day}"
                f" (file: {data.binance_path(c)})")
        say("  Tests treat those days as 'not trading'. To re-download a coin, delete")
        say("  the file named above and run this script again.")
    else:
        say("Data check: no missing days longer than 3 days in any coin.")
    return D


def daily(x):
    return x


def at_vol(pnl, vol=0.20):
    """The same daily results rescaled to a yearly volatility (for sizing tables only)."""
    sd = pnl.std() * math.sqrt(L.DAY)
    return pnl * (vol / sd) if sd > 0 else pnl


# ---------------------------------------------------------------
# One test
# ---------------------------------------------------------------
def run_test(name, D, holdout_start):
    if name.startswith("max_breakout@"):
        fam, tv = "max_breakout", float(name.split("@")[1].rstrip("%")) / 100
        src = "QP-MAX (1.8 lead, smaller size)"
    else:
        fam, tv, src = name, L.FAMILIES_1_9[name][4], L.FAMILIES_1_9[name][3]
    res = L.evaluate(fam, D, L.DAY, holdout_start, say, target_vol=tv)
    if res is None:
        return None
    ok, failed = L.gate(res)
    if res["holdout"]["sharpe"] <= 0:
        ok, failed = False, failed + ["last 12 months (holdout) lost"]
    os.makedirs(PNL_DIR, exist_ok=True)
    pd.DataFrame({"pnl": res["oos_pnl"]}).to_csv(os.path.join(PNL_DIR, f"{name}_oos.csv"))
    pd.DataFrame({"pnl": res["holdout_pnl"]}).to_csv(os.path.join(PNL_DIR, f"{name}_holdout.csv"))
    o = res["oos_pnl"]
    vol = float(o.std() * math.sqrt(L.DAY))
    s20 = L.stats(at_vol(o))
    return {"name": name, "family": fam, "source": src, "target_vol": tv, "settings": 1,
            "oos": res["oos"], "oos_2x": res["oos_2x"], "windows_up": res["windows_up"],
            "windows": res["windows"], "holdout": res["holdout"], "pass": ok, "failed": failed,
            "wiped": res["wiped"], "real_vol": round(vol * 100, 1),
            "pm_20": s20["per_month"], "dd_20": s20["max_dd"],
            "holdout_pick": res["holdout_pick"], "live_pick": res["live_pick"]}


def read_pnl(name, part, folder=None):
    p = os.path.join(folder or PNL_DIR, f"{name}_{part}.csv" if part else f"{name}.csv")
    return pd.read_csv(p, index_col=0, parse_dates=True)["pnl"]


# ---------------------------------------------------------------
# Overfitting checks
# ---------------------------------------------------------------
def trial_matrix(D, holdout_start, say):
    """Daily results (before the holdout) of EVERY daily setting tried in 1.8 and 1.9."""
    cols = {}
    for name, (func, grid, freq, _) in L.FAMILIES.items():
        if freq != "daily":
            continue
        for k, p in enumerate(grid):
            try:
                w = func(D, **p)
                if w is not None:
                    cols[f"{name}#{k}"] = L.run(w, D, L.DAY)["pnl"]
            except Exception as e:
                say(f"  (skipped {name} {p}: {type(e).__name__})")
    for name, (func, grid, _, _, tv) in L.FAMILIES_1_9.items():
        w = func(D, **grid[0])
        if w is not None:
            cols[name] = L.run(w, D, L.DAY, tv)["pnl"]
    X = pd.DataFrame(cols)
    return X.loc[X.index < holdout_start].iloc[400:]           # skip the warm-up year


# ---------------------------------------------------------------
# Combined book (H8)
# ---------------------------------------------------------------
def old_champions(say):
    """mix_funding and smc_trendline at 1 % risk: read from 1.8's results (or rebuild them)."""
    out = {}
    for n in ("mix_funding", "smc_trendline"):
        p = os.path.join(OLD_PNL_DIR, f"old_{n}.csv")
        if os.path.exists(p):
            out[n] = pd.read_csv(p, index_col=0, parse_dates=True)["pnl"]
    if len(out) < 2:
        import research_1_8
        research_1_8.PNL_DIR = OLD_PNL_DIR
        out = research_1_8.old_champions(say)
    return out


def equal_risk(series, holdout_start):
    """Each member scaled to 20 % volatility using only past days, averaged,
    then the mix scaled to 20 % again. Returns (before-holdout, holdout) daily results."""
    scaled = []
    for s in series:
        s = s.sort_index()
        v = s.ewm(span=60, min_periods=30).std().shift(1) * math.sqrt(L.DAY)
        scaled.append((s * (L.TARGET_VOL / v).clip(upper=5)).dropna())
    mix = pd.concat(scaled, axis=1).fillna(0.0).mean(axis=1)
    v = mix.ewm(span=60, min_periods=30).std().shift(1) * math.sqrt(L.DAY)
    mix = (mix * (L.TARGET_VOL / v).clip(upper=3)).dropna()
    return mix.loc[mix.index < holdout_start], mix.loc[mix.index >= holdout_start]


# ---------------------------------------------------------------
# Report
# ---------------------------------------------------------------
def table(rows):
    head = (f"{'test':<23}{'Sharpe':>7}{'2x cost':>8}{'90d up':>8}{'worst':>7}{'vol%':>6}"
            f"{'%/mo@20%':>9}{'worst@20%':>10}{'HOLDOUT':>9}{'hold %':>8}{'DSR':>6}  verdict")
    out = [head, "-" * len(head)]
    for r in rows:
        o = r["oos"]
        out.append(f"{r['name']:<23}{o['sharpe']:>7}{r['oos_2x']['sharpe']:>8}"
                   f"{str(r['windows_up']) + '/' + str(r['windows']):>8}{o['max_dd']:>7}{r['real_vol']:>6}"
                   f"{r['pm_20']:>9}{r['dd_20']:>10}{r['holdout']['sharpe']:>9}{r['holdout']['total']:>8}"
                   f"{(r.get('dsr') if r.get('dsr') is not None else '-'):>6}  "
                   + ("EDGE" if r["pass"] else "no edge: " + ", ".join(r["failed"])
                      + ("  <- only the drop: a size problem, see RESEARCH_1_9.md 4b"
                         if r["failed"] == ["worst drop under 30 %"] else "")))
    return "\n".join(out)


def build_picks(rows, done, synthetic, p_all, luck_bar):
    # what the 1.9 paper test runs: every pass, anything that failed only the drop check at
    # half size, plus max_breakout at half size (10 % volatility)
    picks = {"made": pd.Timestamp.now(tz="UTC").isoformat(), "synthetic": synthetic,
             "families": {}, "pbo": p_all, "luck_bar": luck_bar}
    for r in rows:
        if r["pass"] and not r["name"].startswith("max_breakout@"):
            picks["families"][r["name"]] = {"family": r["family"], "settings": r["live_pick"],
                                            "target_vol": r["target_vol"], "oos_sharpe": r["oos"]["sharpe"],
                                            "holdout_sharpe": r["holdout"]["sharpe"], "dsr": r.get("dsr"),
                                            "real_vol": r["real_vol"] / 100}
        # decided before the run (RESEARCH_1_9.md 4b): failing ONLY the drop check is a size
        # problem, so it gets a paper test at half its size (paper only, never real money from 1.9)
        elif (r["failed"] == ["worst drop under 30 %"] and r.get("target_vol")
              and not r["name"].startswith("max_breakout@")):
            picks["families"][r["name"] + "_half"] = {
                "family": r["family"], "settings": r["live_pick"], "target_vol": r["target_vol"] / 2,
                "oos_sharpe": r["oos"]["sharpe"], "holdout_sharpe": r["holdout"]["sharpe"],
                "dsr": r.get("dsr"), "real_vol": r["real_vol"] / 200,
                "note": "failed only the drop check: half size (paper test only)"}
    mbr = done.get("max_breakout@10%")
    if mbr and not mbr.get("skipped"):
        picks["families"]["max_breakout_half"] = {"family": "max_breakout", "settings": mbr["live_pick"],
                                                  "target_vol": 0.10, "oos_sharpe": mbr["oos"]["sharpe"],
                                                  "holdout_sharpe": mbr["holdout"]["sharpe"], "dsr": mbr.get("dsr"),
                                                  "real_vol": mbr["real_vol"] / 100,
                                                  "note": "1.8 lead at half size (paper test only)"}
    return picks


def main():
    synthetic = "--synthetic" in sys.argv
    os.makedirs(RES, exist_ok=True)
    global PROGRESS, PNL_DIR
    if synthetic:                                             # never mix fake results with real ones
        PROGRESS = os.path.join(RES, "research_1_9_progress_synthetic.json")
        PNL_DIR = os.path.join(RES, "research_1_9_pnl_synthetic")
    done = load_progress("--fresh" in sys.argv)
    t0 = time.time()
    D = get_data(synthetic)
    end = D["ret"].index[-1].floor("1D")
    holdout_start = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    years = (holdout_start - D["ret"].index[0]).days / 365
    say(f"\nData: {D['ret'].shape[1]} coins, {D['ret'].index[0]:%Y-%m-%d} to {end:%Y-%m-%d}."
        f" Holdout (never used for picking): {holdout_start:%Y-%m-%d} onward.\n")

    for name in TESTS:
        if name in done:
            say(f"{name}: already done, skipping (use --fresh to redo)")
            continue
        say(f"{name}: testing...")
        t = time.time()
        try:
            r = run_test(name, D, holdout_start)
        except Exception as e:
            say(f"  {name} failed: {type(e).__name__}: {e}")
            r = None
        done[name] = r or {"name": name, "skipped": True}
        save_progress(done)
        say(f"  done in {time.time() - t:.0f}s")

    rows = [r for r in done.values() if r and not r.get("skipped")]
    skipped = [r["name"] for r in done.values() if r and r.get("skipped")]
    tried = TRIED_BEFORE + L.SETTINGS_1_9
    bar_lo, bar_hi = luck_bar(L.SETTINGS_1_9, years), luck_bar(tried, years)

    say("\nOverfitting checks (PBO over every daily setting tried in 1.8 and 1.9)...")
    X = trial_matrix(D, holdout_start, say)
    p_all = overfit.pbo(X)
    p_19 = overfit.pbo(X[[c for c in X.columns if "#" not in c]])
    for r in rows:
        # The hurdle is "the best of 939 tries if every try were pure noise" (the same idea as the
        # luck bar). Noise gives a daily Sharpe that wobbles by about 1/sqrt(days), hence 1/days.
        # (Using the spread of all 1.8/1.9 results instead lets one very bad family, like reversal,
        # raise the hurdle for everything, which says nothing about luck.)
        p = read_pnl(r["name"], "oos")
        r["dsr"] = overfit.deflated_sharpe(p, tried, 1.0 / max(len(p), 2))
    rows.sort(key=lambda r: (r["pass"], r["oos"]["sharpe"]), reverse=True)
    passed = [r["name"] for r in rows if r["pass"]]

    lines = ["", "DOOM BOT 1.9 RESEARCH (pre-registered tests; walk-forward before the holdout;"
             " holdout = last 12 months, untouched)", "", table(rows), "",
             "Sharpe/2x cost/90d up/worst: out-of-sample before the holdout, at the test's own size"
             " (trend_ensemble*: the paper's sizing; others: 20 % yearly volatility; max_breakout@x: x).",
             "vol%: how much the book actually moved per year. %/mo@20% and worst@20%: the same results"
             " rescaled to 20 % yearly volatility, so all rows compare at the same risk.",
             f"Luck bar: {bar_lo} ({L.SETTINGS_1_9} settings in 1.9) to {bar_hi} ({tried} settings tried in all versions).",
             "DSR = Deflated Sharpe: chance the Sharpe beats the best of 939 pure-luck tries (0.95+ is strong).",
             f"PBO over {p_all.get('settings')} daily settings (1.8 + 1.9): {p_all.get('pbo')}"
             f"  |  PBO over the 1.9 tests only: {p_19.get('pbo')}"
             "  (0 = picking the best backtest is reliable, 0.5 = a coin flip).",
             "A result is only believable if it passes, beats the luck bar, has a positive HOLDOUT, and a high DSR."]
    top_at = len(lines)          # the profit ladder is put here, near the top, once it is known
    if skipped:
        lines += [f"Skipped (no data or error): {', '.join(skipped)}"]
    if not passed:
        lines += ["", "Nothing passed. That is a real answer, not a reason to try more variants."]

    # robustness only (never used for picking): does H5 depend on which day of the 5 it checks?
    tsmom_days = index_days = None
    try:
        sh = []
        for off in range(5):
            p = L.run(L.tsmom_28_5(D, offset=off), D, L.DAY, 0.20)["pnl"]
            sh.append(L.stats(p.loc[p.index < holdout_start].iloc[400:])["sharpe"])
        p = L.run(L.tsmom_28_5_sliced(D), D, L.DAY, 0.20)["pnl"]
        sliced = L.stats(p.loc[p.index < holdout_start].iloc[400:])["sharpe"]
        lines += ["", "ROBUSTNESS (not a pick): tsmom_28_5 Sharpe before the holdout, checked on each of the 5 days: "
                  + ", ".join(str(x) for x in sh) + ". A real edge should not care much which day it checks.",
                  f"  All 5 days at once (5 slices, the version the paper test would hold if it passes): {sliced}"]
        tsmom_days = sh
        sh_i = []
        for off in range(5):
            p = L.run(L.tsmom_index_28_5(D, offset=off), D, L.DAY, 0.20)["pnl"]
            sh_i.append(L.stats(p.loc[p.index < holdout_start].iloc[400:])["sharpe"])
        lines += ["  tsmom_index_28_5 (H5b) the same way, each of the 5 days: " + ", ".join(str(x) for x in sh_i)]
        index_days = sh_i
    except Exception as e:
        lines += ["", f"(tsmom robustness check skipped: {type(e).__name__})"]

    # second engine (never used for picking): does a plain day-by-day account agree with run()?
    try:
        chk = []
        for r in rows:
            if r["name"] not in L.FAMILIES_1_9 or not (r["pass"] or r["name"] == "trend_ensemble"):
                continue
            fn, kws, tv = L.FAMILIES_1_9[r["name"]][0], L.FAMILIES_1_9[r["name"]][1][0], L.FAMILIES_1_9[r["name"]][4]
            res = L.run(fn(D, **kws), D, L.DAY, tv)
            a = res["pnl"].loc[res["pnl"].index < holdout_start]
            b = L.second_engine(res["weights"], D).loc[a.index]
            chk.append(f"{r['name']} {L.stats(a)['sharpe']} vs {L.stats(b)['sharpe']}")
        if chk:
            lines += ["", "SECOND ENGINE (not a pick): Sharpe before the holdout, main engine vs a plain day-by-day "
                      "account: " + "; ".join(chk) + ". These should be almost the same; if not, tell Claude."]
    except Exception as e:
        lines += ["", f"(second engine check skipped: {type(e).__name__})"]

    # correlation and combined book (H8)
    old = {}
    if not synthetic:
        try:
            old = old_champions(say)
        except Exception as e:
            lines += ["", f"(1.6 champions skipped: {type(e).__name__}: {e})"]
    mb = "max_breakout@10%" if "max_breakout@10%" in done and not done["max_breakout@10%"].get("skipped") else None
    members = {n: pd.concat([read_pnl(n, "oos"), read_pnl(n, "holdout")]) for n in passed if not n.startswith("max_breakout@")}
    if mb:
        members["max_breakout"] = pd.concat([read_pnl(mb, "oos"), read_pnl(mb, "holdout")])
    members.update({f"{n} (1.6)": p for n, p in old.items()})
    combo, combo_h = None, None
    if len(members) >= 2:
        C = pd.concat({k: v.loc[v.index < holdout_start] for k, v in members.items()}, axis=1).dropna().corr().round(2)
        lines += ["", "CORRELATION of daily results before the holdout (1 = move together, 0 = unrelated):", C.to_string()]
        o, h = equal_risk(list(members.values()), holdout_start)
        so, sh = L.stats(o), L.stats(h)
        combo, combo_h = o, h
        lines += ["", f"H8 COMBO BOOK ({', '.join(members)}; equal risk, 20 % volatility): Sharpe {so['sharpe']},"
                  f" worst {so['max_dd']} %, {so['per_month']} %/mo; HOLDOUT Sharpe {sh['sharpe']}, {sh['total']} %"
                  f" (worst {sh['max_dd']} %)."]
        pd.DataFrame({"pnl": pd.concat([o, h])}).to_csv(os.path.join(PNL_DIR, "combo_book.csv"))

    say("\nMonte Carlo (10,000 fake years each)...")
    mc_lines, mc_dash = [], {}
    for r in rows:
        # max_breakout at 10/15/20 % is the same trade at three sizes, so one Monte Carlo covers it
        if r["name"] == "max_breakout@10%" or (r["pass"] and not r["name"].startswith("max_breakout@")):
            label = "max_breakout" if r["name"].startswith("max_breakout@") else r["name"]
            t, best = MC.table(at_vol(read_pnl(r["name"], "oos")), haircut=0.5)
            mc_lines += MC.lines(label, t, best) + [""]
            mc_dash[label] = {"rows": t, "suggested": best, "unit": "vol"}
    if combo is not None:
        t, best = MC.table(combo, haircut=0.5)
        mc_lines += MC.lines("COMBO BOOK", t, best) + [""]
        mc_dash["COMBO BOOK"] = {"rows": t, "suggested": best, "unit": "vol"}
    # PROFIT LADDER (1.9): more profit from the same edges by sizing, not by new strategies.
    # Choosing a size is not a new tested idea, so the luck bar does not move. Sizes are chosen on
    # days before the holdout; the holdout year is then shown at the chosen size as a check.
    entries, ladder_dash = [], {}
    if combo is not None:
        t, best = MC.ladder(combo)
        entries.append(("COMBO BOOK (all pots)", t, best))
        ladder_dash["COMBO BOOK"] = {"rows": t, "suggested": best, "unit": "vol"}
    for n, p in old.items():
        t, best = MC.risk_table(p.loc[p.index < holdout_start], haircut=0.5)
        entries.append((f"{n} (1.6) alone", t, best))
        ladder_dash[f"{n} (1.6)"] = {"rows": t, "suggested": best, "unit": "risk"}
    if mb:
        t, best = MC.ladder(at_vol(read_pnl(mb, "oos")))
        entries.append(("max_breakout alone", t, best))
        ladder_dash["max_breakout"] = {"rows": t, "suggested": best, "unit": "vol"}
    if entries:
        top = ["", "=" * 60, "HOW TO MAKE MORE FROM THE SAME EDGE: SIZE (read this first)", "=" * 60]
        top += MC.ladder_lines(entries)
        cb = ladder_dash.get("COMBO BOOK", {}).get("suggested")
        if cb:
            hs = L.stats(combo_h * (cb / L.TARGET_VOL))
            top += [f"  Check on the untouched last 12 months: the combo at {int(cb * 100)} % vol made {hs['total']} %"
                    f" (Sharpe {hs['sharpe']}, worst drop {hs['max_dd']} %)."]
        # does mixing pay? compare the safe size's typical month: combo vs the best pot alone
        def safe_month(b):
            key = "risk" if b.get("unit") == "risk" else "vol"
            hit = [r for r in b["rows"] if r.get(key) == b.get("suggested")]
            return hit[0].get("per_month_cut") if hit else None
        alone = {k: safe_month(v) for k, v in ladder_dash.items() if k != "COMBO BOOK"}
        alone = {k: v for k, v in alone.items() if v is not None}
        if "COMBO BOOK" in ladder_dash and alone and safe_month(ladder_dash["COMBO BOOK"]) is not None:
            best_pot = max(alone, key=alone.get)
            top += [f"  At each one's safe size, planning with half the edge: combo {safe_month(ladder_dash['COMBO BOOK'])} %/month"
                    f" vs the best pot alone ({best_pot}) {alone[best_pot]} %/month."
                    " If the combo is not higher, mixing is not paying and the best pot alone is the simpler choice."]
        top += ["  Pots are kept as separate books, each sized to the same risk, then the whole book is sized."
                " Mixing unrelated pots this way lowers the drop for the same return, which is what lets size go up.",
                "  The 5x minimum does not fit a book like this: it holds about 0.1x to 1.5x in total."
                " A 5x floor would force several times the planned risk. Your call.",
                "  Sizes assume costs and funding grow in line with size. Past about 10x total, liquidation"
                " and funding (about 70 %/yr for a 5x long when funding is high) bite harder than this shows.",
                "  All pots trade crypto, and in a crash crypto tends to fall together (RESEARCH_1_9.md row 325),"
                " so the real worst drop can be deeper than the ladder shows. One step below the marked size leaves room for that."]
        lines[top_at:top_at] = top
    with open(os.path.join(RES, "ladder_1_9_synthetic.json" if synthetic else "ladder_1_9.json"), "w") as f:
        json.dump(ladder_dash, f, indent=1, default=str)     # shown on the dashboard's 1.9 tab
    if mc_lines:
        lines += ["", "MONTE CARLO: 20-day blocks of real out-of-sample days, glued into 10,000 one-year paths."
                  " Sizes are yearly volatility; leverage follows from it."] + mc_lines
    with open(os.path.join(RES, "montecarlo_1_9_synthetic.json" if synthetic else "montecarlo_1_9.json"), "w") as f:
        json.dump(mc_dash, f, indent=1, default=str)
    lines += ["", f"Took {(time.time() - t0) / 60:.0f} min. Report: results/research_1_9"
              + ("_synthetic" if synthetic else "") + ".md"]
    say("\n".join(lines))

    # one small file with what verdict_1_9.py needs to apply the 4b rules
    summary = {"synthetic": synthetic, "luck_bar": [bar_lo, bar_hi], "pbo": p_all.get("pbo"),
               "tsmom_days": tsmom_days, "index_days": index_days,
               "tests": {r["name"]: {"pass": bool(r["pass"]), "failed": r["failed"],
                                    "sharpe": r["oos"]["sharpe"], "holdout": r["holdout"]["sharpe"],
                                    "dsr": r.get("dsr")} for r in rows}}
    with open(os.path.join(RES, "summary_1_9_synthetic.json" if synthetic else "summary_1_9.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)

    picks = build_picks(rows, done, synthetic, p_all, [bar_lo, bar_hi])
    picks["coins"] = list(D["ret"].columns)          # the paper test trades the same coins as the research
    if not synthetic:
        with open(os.path.join(RES, "picks_1_9.json"), "w") as f:
            json.dump(picks, f, indent=1, default=str)
    with open(os.path.join(RES, "research_1_9_synthetic.md" if synthetic else "research_1_9.md"), "w") as f:
        f.write("# Doom Bot 1.9 research\n\n```\n" + "\n".join(lines) + "\n```\n\n## Settings\n\n")
        for r in rows:
            f.write(f"- **{r['name']}** ({r['source']}): {r['live_pick']}\n")


if __name__ == "__main__":
    main()
