"""
research.py  -  tests pre-registered ideas against the champion books (fake money, history only).

    python research.py            refresh research prices once a day, test every idea not tested yet
    python research.py --retest   test every idea again (only by hand, never on a schedule)

What it does
  1. Prices: daily candles from Hyperliquid since 2023 (longer than the paper books' one year),
     cached in data/research/. Funding comes from the Lighter cache in data/daily/; for older
     days with no Lighter funding it assumes longs pay 10 % a year (a cautious guess).
  2. Each idea in strategies/research_queue.json that has no result yet is run next to the
     champion book it challenges, on the same days, with the same costs and leverage caps.
  3. An idea becomes a paper challenger (a new fake-money book from tomorrow) only if it beats
     the champion on the older days AND on the last 365 days, with p < 0.05 on the daily
     differences, still makes money at double costs, and its worst drop is no deeper than 1.5x
     the champion's. That bar is soft on purpose: only forward days can promote it
     (weekly_review.py, much stricter). At most 6 challengers run at once.
  4. A weekend check measures whether Saturdays and Sundays really move less.

Files (results/research/): log.csv (append-only), latest.md, weekend_check.md.
An idea is tested once. Testing the same idea again and again until it passes would be luck
hunting, so a new version of an idea gets a new name instead.
"""
import argparse
import csv
import glob
import json
import math
import os
import sys
import time

import numpy as np
import pandas as pd

from doom import books, engine, ideas, prices  # noqa: F401  (ideas registers its families)

ROOT = os.path.dirname(os.path.abspath(__file__))
RDATA = os.path.join(ROOT, "data", "research")
DDATA = os.path.join(ROOT, "data", "daily")
OUT = os.path.join(ROOT, "results", "research")
QUEUE = os.path.join(ROOT, "strategies", "research_queue.json")
CHAL = os.path.join(ROOT, "strategies", "challengers")
HISTORY_START = "2023-01-01"
ASSUMED_FUNDING_DAY = 0.10 / 365          # longs pay 10 %/year where real funding is unknown
WARMUP_DAYS = 220                         # every rule (200-day average) has warmed up by then
RECENT_DAYS = 365
TARGET_VOL = 0.10
MAX_CHALLENGERS = 6
ALPHA = 0.05
LOG_FIELDS = ["tested_utc", "data_through", "idea", "challenges", "family", "settings",
              "sharpe", "sharpe_old", "sharpe_recent", "champ_sharpe", "champ_old", "champ_recent",
              "total_pct", "champ_total_pct", "max_dd_pct", "champ_max_dd_pct", "p_value",
              "sharpe_cost2x", "sharpe_late1d", "avg_leverage", "days", "verdict", "why"]


# ---------------------------------------------------------------
# prices
# ---------------------------------------------------------------
def refresh(coins, today, say=print):
    """Hyperliquid daily candles since HISTORY_START. Only downloads when a day is missing."""
    yesterday = today - pd.Timedelta(days=1)
    stale = [c for c in coins if not len(prices.load_cache(RDATA, c))
             or prices.load_cache(RDATA, c).index[-1] < yesterday]
    if not stale:
        return {"source": "Hyperliquid (cached)", "updated": 0}
    src = prices.Hyperliquid(say)
    markets = src.markets()
    end_ms = int(today.timestamp() * 1000) - 1
    done = 0
    for coin in stale:
        if coin not in markets:
            continue
        cache = prices.load_cache(RDATA, coin)
        start = (cache.index[-1] - pd.Timedelta(days=3)) if len(cache) else pd.Timestamp(HISTORY_START, tz="UTC")
        try:
            cand = src.candles(coin, markets[coin], int(start.timestamp() * 1000), end_ms)
        except Exception as e:                              # one coin failing is not fatal
            say(f"research prices: {coin} failed: {e}")
            continue
        new = prices._to_daily(cand, [], today)
        if len(new):
            new["source"] = "Hyperliquid"
            merged = pd.concat([cache.loc[~cache.index.isin(new.index)], new]).sort_index()
            prices.save_cache(RDATA, coin, merged[prices.COLS])
            done += 1
        time.sleep(0.3)
    return {"source": "Hyperliquid", "updated": done}


FUNDING_IN_PNL = os.environ.get("DOOM_FUNDING_IN_PNL", "real")   # "real" (since Dec 22) or "guess" (before)


def research_panel(coins):
    """Panel from data/research, with Lighter funding where known and the cautious guess elsewhere."""
    have = [c for c in coins if len(prices.load_cache(RDATA, c))]
    if not have:
        raise RuntimeError("no research prices cached")
    P = prices.panel(have, RDATA)
    known = pd.DataFrame({c: prices.load_cache(DDATA, c)["funding"].astype(float)
                          for c in have if len(prices.load_cache(DDATA, c))})
    known = known.reindex(index=P["close"].index, columns=P["close"].columns)
    # real Hyperliquid funding (side store, NaN where unknown)
    import funding_history
    real = funding_history.real_funding(list(P["close"].columns), P["close"].index)
    # costs (since Dec 22 2026): Lighter's own funding where known, else Hyperliquid's real
    # funding, else the cautious guess. Before Dec 22 only Lighter's or the guess were used.
    f = known.combine_first(real) if FUNDING_IN_PNL == "real" else known
    f = f.where(f.notna(), ASSUMED_FUNDING_DAY).where(P["close"].notna(), 0.0)
    P["funding"] = f
    P["funding_known"] = known.notna() | (real.notna() if FUNDING_IN_PNL == "real" else False)
    P["funding_real"] = real
    return P


# ---------------------------------------------------------------
# scoring
# ---------------------------------------------------------------
def sharpe(x):
    x = x.dropna()
    if len(x) < 30 or x.std() == 0:
        return float("nan")
    return float(x.mean() / x.std() * math.sqrt(engine.DAY))


def drop_pct(x):
    eq = (1 + x).cumprod()
    return float((eq / eq.cummax() - 1).min()) * 100


def p_one_sided(diff):
    n, sd = len(diff), diff.std()
    if n < 30 or sd == 0 or math.isnan(sd):
        return 1.0
    return 0.5 * math.erfc((diff.mean() / (sd / math.sqrt(n))) / math.sqrt(2))


def book_pnl(P, family, settings, cost_mult=1.0, late=0):
    w = engine.FAMILIES[family](P, **(settings or {}))
    if late:
        w = w.shift(late).fillna(0.0)
    r = engine.run(w, P, engine.DAY, TARGET_VOL, cost_mult=cost_mult)
    return r


def score(P, idea, champ):
    start = P["close"].index[0] + pd.Timedelta(days=WARMUP_DAYS)
    split = P["close"].index[-1] - pd.Timedelta(days=RECENT_DAYS)
    a = book_pnl(P, idea["family"], idea["settings"])
    k = book_pnl(P, champ["family"], champ["settings"])
    pa, pk = a["pnl"].loc[start:], k["pnl"].loc[start:]
    old, rec = pa.index <= split, pa.index > split
    row = {
        "sharpe": sharpe(pa), "sharpe_old": sharpe(pa[old]), "sharpe_recent": sharpe(pa[rec]),
        "champ_sharpe": sharpe(pk), "champ_old": sharpe(pk[old]), "champ_recent": sharpe(pk[rec]),
        "total_pct": float((1 + pa).prod() - 1) * 100, "champ_total_pct": float((1 + pk).prod() - 1) * 100,
        "max_dd_pct": drop_pct(pa), "champ_max_dd_pct": drop_pct(pk),
        "p_value": p_one_sided(pa - pk),
        "sharpe_cost2x": sharpe(book_pnl(P, idea["family"], idea["settings"], cost_mult=2.0)["pnl"].loc[start:]),
        "sharpe_late1d": sharpe(book_pnl(P, idea["family"], idea["settings"], late=1)["pnl"].loc[start:]),
        "avg_leverage": float(a["gross"].loc[start:].mean()), "days": int(len(pa)),
    }
    checks = [
        (a["wiped"], "the account was wiped out"),
        (not row["sharpe"] > row["champ_sharpe"], "lower Sharpe than the champion"),
        (not row["sharpe_old"] > row["champ_old"], "worse than the champion on the older days"),
        (not row["sharpe_recent"] > row["champ_recent"], "worse than the champion in the last 365 days"),
        (not row["p_value"] < ALPHA, f"the gap could be luck (p = {row['p_value']:.2f})"),
        (not row["sharpe_cost2x"] > 0, "loses money at double costs"),
        (row["max_dd_pct"] < 1.5 * min(row["champ_max_dd_pct"], -1e-9), "drops much deeper than the champion"),
    ]
    fails = [why for bad, why in checks if bad]
    row["verdict"] = "NEW CHALLENGER" if not fails else "NO EDGE"
    row["why"] = "; ".join(fails) if fails else "beat the champion on old and recent days, not luck at p < 0.05"
    return row


# ---------------------------------------------------------------
# files
# ---------------------------------------------------------------
def read_log():
    p = os.path.join(OUT, "log.csv")
    if not os.path.exists(p):
        return pd.DataFrame(columns=LOG_FIELDS)
    return pd.read_csv(p, dtype=str)


def append_log(rows):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, "log.csv")
    new = not os.path.exists(p)
    with open(p, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})


def active_challengers():
    out = []
    for p in glob.glob(os.path.join(CHAL, "*.json")):
        c = books.read_json(p)
        if c and not c.get("retired"):
            out.append(c["name"])
    return out


def register(idea, row, today):
    start = (today + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    spec = {"name": idea["name"], "registered": today.strftime("%Y-%m-%d"), "start": start,
            "challenges": idea["challenges"], "family": idea["family"], "settings": idea["settings"],
            "target_vol": TARGET_VOL, "start_cash": 1000, "hypothesis": idea["hypothesis"],
            "research": {k: row[k] for k in ("sharpe", "sharpe_recent", "champ_sharpe", "p_value", "max_dd_pct")},
            "oos_sharpe": None}
    books.write_json(os.path.join(CHAL, f"{idea['name']}.json"), spec)


def weekend_check(P, champ_specs):
    """Do Saturday and Sunday really move less? Average size of a coin's daily move, by day."""
    r = P["ret"].abs()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    lines = ["# Weekend check", "",
             "Question (the user's view): do Saturday and Sunday move sideways?", "",
             "Average size of one coin's daily move (up or down), all coins, by UTC day:", "",
             f"| Day | Since {r.index[0]:%Y-%m-%d} | Last 365 days |", "|---|---|---|"]
    recent = r.index > r.index[-1] - pd.Timedelta(days=365)
    by_all = r.groupby(r.index.dayofweek).apply(lambda x: np.nanmean(x.values))
    by_rec = r[recent].groupby(r[recent].index.dayofweek).apply(lambda x: np.nanmean(x.values))
    for d in range(7):
        lines.append(f"| {names[d]} | {by_all.get(d, float('nan')) * 100:.2f} % | {by_rec.get(d, float('nan')) * 100:.2f} % |")
    wk = float(np.mean([by_all[d] for d in range(5)]))
    we = float(np.mean([by_all[d] for d in (5, 6)]))
    lines += ["", f"Weekend days move {we / wk * 100:.0f} % as much as weekdays (all data).", ""]
    lines += ["Champion books' average profit per day, by the day a position was held:", "",
              "| Book | Mon-Fri avg | Sat-Sun avg |", "|---|---|---|"]
    start = P["close"].index[0] + pd.Timedelta(days=WARMUP_DAYS)
    for name, c in champ_specs.items():
        pnl = book_pnl(P, c["family"], c["settings"])["pnl"].loc[start:]
        d = pnl.index.dayofweek
        lines.append(f"| {name} | {pnl[d < 5].mean() * 100:+.3f} % | {pnl[d >= 5].mean() * 100:+.3f} % |")
    lines += ["", "The tests mb_weekday_* and ts_weekday_* in latest.md answer whether skipping weekends "
              "would have made more or less money."]
    return "\n".join(lines) + "\n", we / wk


def write_latest(log, P, src, weekend_ratio, today):
    last = log.sort_values("tested_utc").groupby("idea").tail(1)
    n_tested = len(last)
    lines = ["# Research (history tests, fake money)", "",
             f"Updated {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. Prices: {src}, "
             f"{P['close'].index[0]:%Y-%m-%d} to {P['close'].index[-1]:%Y-%m-%d}, {P['close'].shape[1]} coins. "
             f"Ideas tested: {n_tested}. Strict luck bar for {n_tested} ideas: p < {ALPHA / max(n_tested, 1):.4f}.", ""]
    known = float(P["funding_known"].values.mean()) * 100
    lines += [f"Funding: real Lighter funding on {known:.0f} % of coin-days; the rest assume longs pay 10 %/year.", ""]
    lines += ["| Idea | vs | Sharpe | Champion | Last 365 d | Champion 365 d | Worst drop | p | Verdict |",
              "|---|---|---|---|---|---|---|---|---|"]
    for _, r in last.sort_values("sharpe", ascending=False, key=lambda s: pd.to_numeric(s, errors="coerce")).iterrows():
        def f(x, pct=False):
            try:
                v = float(x)
                return f"{v:.1f} %" if pct else f"{v:.2f}"
            except Exception:
                return "-"
        lines.append(f"| {r['idea']} | {r['challenges']} | {f(r['sharpe'])} | {f(r['champ_sharpe'])} | "
                     f"{f(r['sharpe_recent'])} | {f(r['champ_recent'])} | {f(r['max_dd_pct'], True)} | "
                     f"{f(r['p_value'])} | {r['verdict']} |")
    lines += ["", f"Weekend days move {weekend_ratio * 100:.0f} % as much as weekdays (weekend_check.md).",
              "", "A NEW CHALLENGER only starts a fake-money paper book. Promotion needs 28+ forward days "
              "and the strict check in weekly_review.md."]
    with open(os.path.join(OUT, "latest.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retest", action="store_true")
    a = ap.parse_args()
    if os.environ.get("SELFTESTS", "passed") != "passed":
        print("self-tests failed: research not run")
        return 1
    os.makedirs(OUT, exist_ok=True)
    today = pd.Timestamp.now(tz="UTC").floor("1D")
    queue = books.read_json(QUEUE, {"ideas": []})["ideas"]
    champ = books.read_json(os.path.join(ROOT, "strategies", "champion.json"))["books"]
    coins = engine.COINS
    try:
        rep = refresh(coins, today)
        src = rep["source"]
    except Exception as e:
        print(f"research prices: Hyperliquid failed ({e}); using cached research prices")
        src = "Hyperliquid (cached, refresh failed)"
        rep = {"updated": 0}
    P = research_panel(coins)
    log = read_log()
    tested = set(log["idea"]) if len(log) else set()
    todo = [i for i in queue if a.retest or i["name"] not in tested]
    if not todo and not rep.get("updated"):
        print("nothing new: every idea is tested and prices are up to date")
        return 0
    rows, active = [], active_challengers()
    for idea in todo:
        c = champ[idea["challenges"]]
        t0 = time.time()
        row = score(P, idea, c)
        if row["verdict"] == "NEW CHALLENGER":
            if idea["name"] in active:
                row["why"] += " (already a challenger)"
            elif len(active) >= MAX_CHALLENGERS:
                row["verdict"] = "WAITING (6 challengers already running)"
            elif not a.retest:
                register(idea, row, today)
                active.append(idea["name"])
        row.update({"tested_utc": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M"),
                    "data_through": P["close"].index[-1].strftime("%Y-%m-%d"), "idea": idea["name"],
                    "challenges": idea["challenges"], "family": idea["family"],
                    "settings": json.dumps(idea["settings"], separators=(",", ":"))})
        rows.append(row)
        print(f"{idea['name']:>18}: Sharpe {row['sharpe']:.2f} vs {row['champ_sharpe']:.2f}, "
              f"p {row['p_value']:.3f}, {row['verdict']} ({time.time() - t0:.1f} s)")
    if rows:
        append_log(rows)
    wk_md, ratio = weekend_check(P, champ)
    with open(os.path.join(OUT, "weekend_check.md"), "w", encoding="utf-8") as fh:
        fh.write(wk_md)
    write_latest(read_log(), P, src, ratio, today)
    print(open(os.path.join(OUT, "latest.md"), encoding="utf-8").read())
    return 0


if __name__ == "__main__":
    sys.exit(main())
