"""
research_1_8.py  -  Doom Bot 1.8 research: new kinds of edge across many coins.

Run on your laptop:
    python research_1_8.py              (downloads ~20 coins the first time, then tests)
    python research_1_8.py --fresh      (forget saved progress and test everything again)
    python research_1_8.py --synthetic  (fake data only, to check the script works)

If it stops (laptop sleeps, Ctrl+C), run the same command again: downloads and
finished strategy families are kept and it carries on where it stopped.

What it prints: one ranked table. What it saves:
    results/research_1_8.md          the report
    results/picks_1_8.json           the frozen settings of every family that passed
    results/research_1_8_progress.json  saved progress (delete it, or use --fresh, to redo)

The rules (so a result means something):
  * The last 12 months are a HOLDOUT. Picking settings never looks at them.
    The holdout column is the one number nobody could tune.
  * Picking is walk-forward: best setting on 365 days, traded on the next 90.
  * Costs: spread + slippage per coin size (big coins cheaper), and the whole
    test again at 2x costs.
  * Every setting tried counts toward the luck bar (846 before 1.8).
"""
import json
import os
import sys
import time

import pandas as pd

import config
import panel
import montecarlo as MC
import portfolio_lab as L
from sizing_research import luck_bar

RES = config.RESULTS_DIR
PROGRESS = os.path.join(RES, "research_1_8_progress.json")
PNL_DIR = os.path.join(RES, "research_1_8_pnl")
TRIED_BEFORE = 846
OI_COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]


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


def get_data(synthetic):
    """Daily panel of ~20 coins and an hourly panel of BTC/ETH/SOL with open interest."""
    if synthetic:
        say("Using FAKE data (planted carry, nothing else) - only to check the script runs.")
        D = panel.synthetic_daily(n_coins=14, years=5, seed=7, carry=1.0)
        h = panel.synthetic_hourly(n_coins=8, years=5, seed=8)
        return D, L.hourly_panel(h)

    coins = list(panel.COINS)
    listed = panel.lighter_coins(say)
    if listed:
        keep = [c for c in coins if c in listed]
        say(f"Lighter lists {len(keep)} of the {len(coins)} coins; testing only those.")
        coins = keep or coins
    else:
        say("Couldn't read Lighter's market list; testing all 20 coins.")
    say("Downloading / updating price + funding history (skips what you already have)...")
    panel.download_all(coins, say)
    import data
    for c in OI_COINS:
        if c in coins:
            say(f"Open interest for {c} (daily files, first time is slow)...")
            try:
                data.download_metrics(c, start="2021-12-01", say=say)
            except Exception as e:                       # flush family is skipped if this fails
                say(f"  open interest download failed for {c}: {e}")
    D = panel.load_daily(coins)
    h = panel.load_hourly(coins, with_oi=True)          # open interest only exists for BTC/ETH/SOL
    return D, L.hourly_panel(h)


def pct_month_at(pnl, k):
    """%/month if the same book ran at k times the size (k=2 -> 40 % volatility)."""
    s = L.stats(pnl * k)
    return s["per_month"], s["max_dd"]


def run_family(name, D, H, holdout_start):
    func, grid, freq, src = L.FAMILIES[name]
    P, per_year = (D, L.DAY) if freq == "daily" else (H, L.HOUR)
    res = L.evaluate(name, P, per_year, holdout_start, say)
    if res is None:
        return None
    ok, failed = L.gate(res)
    # last check: the 12 months nobody tuned on must be profitable too (one look only, no retuning after it)
    if res["holdout"]["sharpe"] <= 0:
        ok, failed = False, failed + ["last 12 months (holdout) lost"]
    daily_oos = res["oos_pnl"] if per_year == L.DAY else (1 + res["oos_pnl"]).groupby(res["oos_pnl"].index.floor("1D")).prod() - 1
    daily_hold = res["holdout_pnl"] if per_year == L.DAY else (1 + res["holdout_pnl"]).groupby(res["holdout_pnl"].index.floor("1D")).prod() - 1
    os.makedirs(PNL_DIR, exist_ok=True)
    pd.DataFrame({"pnl": daily_oos}).to_csv(os.path.join(PNL_DIR, f"{name}_oos.csv"))
    pd.DataFrame({"pnl": daily_hold}).to_csv(os.path.join(PNL_DIR, f"{name}_holdout.csv"))
    pm40, dd40 = pct_month_at(daily_oos, 2)
    return {"name": name, "source": src, "freq": freq, "settings": res["settings"],
            "oos": res["oos"], "oos_2x": res["oos_2x"], "windows_up": res["windows_up"],
            "windows": res["windows"], "holdout": res["holdout"], "pass": ok, "failed": failed,
            "pm_40": pm40, "dd_40": dd40, "wiped": res["wiped"],
            "holdout_pick": res["holdout_pick"], "live_pick": res["live_pick"]}


def read_pnl(name, part, old=False):
    p = os.path.join(PNL_DIR, f"old_{name}.csv" if old else f"{name}_{part}.csv")
    s = pd.read_csv(p, index_col=0, parse_dates=True)["pnl"]
    return s


def ensemble(passed):
    """Equal-risk mix of the families that passed (needs at least 2)."""
    if len(passed) < 2:
        return None

    class R:                                              # blend() wants dicts with pnl series
        pass
    rs = [{"oos_pnl": read_pnl(n, "oos"), "holdout_pnl": read_pnl(n, "holdout")} for n in passed]
    o, h, opnl, _ = L.blend(rs)
    pm40, dd40 = pct_month_at(opnl, 2)
    return {"members": passed, "oos": o, "holdout": h, "pm_40": pm40, "dd_40": dd40, "pnl": opnl}


def old_champions(say):
    """Daily results of the two 1.6 passes (mix_funding, smc_trendline) at 1 % risk per trade,
    so the Monte Carlo can size them at 1/2/3 %. Saved, so it runs once."""
    out = {}
    from strategies import STRATEGIES
    import portfolio
    import smc
    from walkforward import walk_forward
    entries = {"mix_funding": smc.CONFLUENCE["mix_funding"], "smc_trendline": smc.IDEAS["smc_trendline"]}
    need = [n for n in entries if not os.path.exists(os.path.join(PNL_DIR, f"old_{n}.csv"))]
    if need:
        markets, _ = portfolio.load_markets(say=say)
        mk = portfolio.align({k: v for k, v in markets.items() if k in portfolio.COINS})
        bounds = portfolio.window_bounds(mk)
        for n in need:
            say(f"  re-running {n} at 1 % risk for the Monte Carlo...")
            STRATEGIES[n] = entries[n]
            wf = {k: walk_forward(v, n, sizing="risk", risk_pct=1.0, max_leverage=30.0) for k, v in mk.items()}
            eq, _ = portfolio.combine({k: w["equity"] for k, w in wf.items()}, bounds)
            daily = eq.resample("1D").last().dropna().pct_change().dropna()
            pd.DataFrame({"pnl": daily}).to_csv(os.path.join(PNL_DIR, f"old_{n}.csv"))
    for n in entries:
        out[n] = read_pnl(n, None, old=True)
    return out


def monte_carlo(rows, ens_pnl, say):
    """10,000 fake years for every family that passed, the mix, and the 1.6 champions."""
    lines, dash = [], {}
    for r in rows:
        if r["pass"]:
            t, best = MC.table(read_pnl(r["name"], "oos"))
            lines += MC.lines(r["name"], t, best) + [""]
            dash[r["name"]] = {"rows": t, "suggested": best, "unit": "vol"}
    if ens_pnl is not None:
        t, best = MC.table(ens_pnl)
        lines += MC.lines("MIX", t, best) + [""]
        dash["MIX"] = {"rows": t, "suggested": best, "unit": "vol"}
    return lines, dash


def table(rows):
    head = f"{'family':<13}{'Sharpe':>7}{'2x cost':>8}{'90d up':>8}{'worst':>7}{'%/mo@20%':>9}{'%/mo@40%':>9}{'lev':>5}{'HOLDOUT':>9}{'hold %':>8}  verdict"
    out = [head, "-" * len(head)]
    for r in rows:
        o = r["oos"]
        out.append(f"{r['name']:<13}{o['sharpe']:>7}{r['oos_2x']['sharpe']:>8}"
                   f"{str(r['windows_up']) + '/' + str(r['windows']):>8}{o['max_dd']:>7}"
                   f"{o['per_month']:>9}{r['pm_40']:>9}{(o['avg_gross'] or 0):>5}"
                   f"{r['holdout']['sharpe']:>9}{r['holdout']['total']:>8}  "
                   + ("EDGE" if r["pass"] else "no edge: " + ", ".join(r["failed"])))
    return "\n".join(out)


def main():
    synthetic = "--synthetic" in sys.argv
    os.makedirs(RES, exist_ok=True)
    global PROGRESS, PNL_DIR
    if synthetic:                                         # never mix fake results with real ones
        PROGRESS = os.path.join(RES, "research_1_8_progress_synthetic.json")
        PNL_DIR = os.path.join(RES, "research_1_8_pnl_synthetic")
    done = load_progress("--fresh" in sys.argv)
    t0 = time.time()
    D, H = get_data(synthetic)
    end = D["ret"].index[-1].floor("1D")
    holdout_start = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    years = (holdout_start - D["ret"].index[0]).days / 365
    say(f"\nData: {D['ret'].shape[1]} coins, {D['ret'].index[0]:%Y-%m-%d} to {end:%Y-%m-%d}."
        f" Holdout (never used for picking): {holdout_start:%Y-%m-%d} onward.\n")

    for name in L.FAMILIES:
        if name in done:
            say(f"{name}: already done, skipping (use --fresh to redo)")
            continue
        say(f"{name}: testing {len(L.FAMILIES[name][1])} settings...")
        t = time.time()
        try:
            r = run_family(name, D, H, holdout_start)
        except Exception as e:
            say(f"  {name} failed: {e}")
            r = None
        done[name] = r or {"name": name, "skipped": True}
        save_progress(done)
        say(f"  done in {time.time() - t:.0f}s")

    rows = [r for r in done.values() if r and not r.get("skipped")]
    rows.sort(key=lambda r: (r["pass"], r["oos"]["sharpe"]), reverse=True)
    tried = TRIED_BEFORE + sum(r["settings"] for r in rows)
    bar_lo, bar_hi = luck_bar(len(L.FAMILIES), years), luck_bar(tried, years)
    passed = [r["name"] for r in rows if r["pass"]]
    ens = ensemble(passed)

    text = table(rows)
    lines = ["", "DOOM BOT 1.8 RESEARCH (walk-forward before the holdout; holdout = last 12 months, untouched)", "",
             text, "",
             "Sharpe/2x cost/90d up/worst/%/mo: out-of-sample, before the holdout, at a 20 % yearly volatility target.",
             "%/mo@40%: same book at twice the size. lev: average total leverage used at 20 %.",
             f"Luck bar: {bar_lo} ({len(L.FAMILIES)} families) to {bar_hi} ({tried} settings tried in all versions).",
             "A result is only believable if its Sharpe beats the luck bar AND its HOLDOUT Sharpe is positive."]
    if ens:
        lines += ["", f"MIX of {', '.join(ens['members'])} (equal risk): Sharpe {ens['oos']['sharpe']},"
                  f" worst {ens['oos']['max_dd']} %, {ens['oos']['per_month']} %/mo at 20 %,"
                  f" {ens['pm_40']} %/mo at 40 % (worst {ens['dd_40']} %);"
                  f" HOLDOUT Sharpe {ens['holdout']['sharpe']}, {ens['holdout']['total']} %."]
    elif len(passed) == 1:
        lines += ["", f"Only {passed[0]} passed, so there is no mix."]
    else:
        lines += ["", "Nothing passed. That is a real answer: these edges are not there (after costs) in your data."]
    old = {}
    if not synthetic:
        try:
            old = old_champions(say)
        except Exception as e:
            lines += ["", f"(1.6 champions skipped: {type(e).__name__}: {e})"]
    # how alike are the winners? (low correlation = mixing them really lowers risk)
    members = {n: read_pnl(n, "oos") for n in passed}
    members.update({f"{n} (1.6)": p.loc[:holdout_start - pd.Timedelta(days=1)] for n, p in old.items()})
    if len(members) >= 2:
        C = pd.concat(members, axis=1).dropna().corr().round(2)
        lines += ["", "CORRELATION of daily results (1 = move together, 0 = unrelated):", C.to_string()]
    big = None
    if old and passed:
        rs = [{"oos_pnl": read_pnl(n, "oos"), "holdout_pnl": read_pnl(n, "holdout")} for n in passed]
        rs += [{"oos_pnl": p.loc[:holdout_start - pd.Timedelta(days=1)], "holdout_pnl": p.loc[holdout_start:]}
               for p in old.values()]
        o, h, opnl, _ = L.blend(rs)
        big = opnl
        lines += ["", f"BIG MIX (1.8 winners + mix_funding + smc_trendline, equal risk): Sharpe {o['sharpe']},"
                  f" worst {o['max_dd']} %, {o['per_month']} %/mo at 20 %; HOLDOUT Sharpe {h['sharpe']}, {h['total']} %."]
    say("\nMonte Carlo (10,000 fake years each)...")
    mc_lines, mc_dash = monte_carlo(rows, ens["pnl"] if ens else None, say)
    if big is not None:
        t, best = MC.table(big)
        mc_lines += MC.lines("BIG MIX", t, best) + [""]
        mc_dash["BIG MIX"] = {"rows": t, "suggested": best, "unit": "vol"}
    for n, pnl in old.items():
        t, best = MC.risk_table(pnl)
        mc_lines += MC.lines(f"{n} (1.6, risk per trade)", t, best, unit="risk") + [""]
        mc_dash[n] = {"rows": t, "suggested": best, "unit": "risk"}
    if not mc_lines:
        mc_lines = ["Nothing passed, so there is nothing to size."]
    lines += ["", "MONTE CARLO: 20-day blocks of real out-of-sample days, glued into 10,000 one-year paths."] + mc_lines
    with open(os.path.join(RES, "montecarlo_1_8_synthetic.json" if synthetic else "montecarlo_1_8.json"), "w") as f:
        json.dump(mc_dash, f, indent=1, default=str)
    lines += ["", f"Took {(time.time() - t0) / 60:.0f} min. Report: results/research_1_8.md"]
    say("\n".join(lines))

    picks = {"made": pd.Timestamp.now(tz="UTC").isoformat(), "synthetic": synthetic,
             "families": {r["name"]: {"settings": r["live_pick"], "freq": r["freq"],
                                      "oos_sharpe": r["oos"]["sharpe"], "holdout_sharpe": r["holdout"]["sharpe"]}
                          for r in rows if r["pass"]}}
    if not synthetic:
        with open(os.path.join(RES, "picks_1_8.json"), "w") as f:
            json.dump(picks, f, indent=1, default=str)
    with open(os.path.join(RES, "research_1_8_synthetic.md" if synthetic else "research_1_8.md"), "w") as f:
        f.write("# Doom Bot 1.8 research\n\n```\n" + "\n".join(lines) + "\n```\n\n## Settings picked\n\n")
        for r in rows:
            f.write(f"- **{r['name']}** ({r['source']}): holdout used {r['holdout_pick']}, live paper test uses {r['live_pick']}\n")


if __name__ == "__main__":
    main()
