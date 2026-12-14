"""
research_2_0.py  -  Doom Bot 2.0 research: the pre-registered tests in RESEARCH_2_0.md.

You normally never run this yourself: app.py runs it every night (only tests
that haven't run yet) and from scratch once a week, through nightly.py.
To run it by hand:
    python research_2_0.py              (new days are downloaded first)
    python research_2_0.py --fresh      (forget saved progress, test everything again)
    python research_2_0.py --synthetic  (fake data only, to check the script works)

What is tested (one fixed setting each, written down BEFORE any real run,
see RESEARCH_2_0.md section 4):
  H1 max_effect               coins with the biggest single up-day in 28 days vs the smallest
  H2 similar_days_book        your "1000 possibilities" idea, traded: long if P(up) >= 55 %
  H3 panic_long               buy a coin after very negative funding in a very volatile week
  H4 strength_gated_breakout  max_breakout, but only while 5+ of the 6 trend checks say up
  H5 dvol_gate                BTC/ETH trend, only while option fear (DVOL) is below normal
  H6 dispersion_xs_mom        28-day coin-vs-coin momentum, only when coins are moving apart
  H7 btc_regime_alts          alts when they lead and BTC is above its 200-day average,
                              else BTC, else cash
  H8 combo                    every pass + the two 1.9 paper books, equal risk
  H9 funding_harvest          (second batch, 4c) short perp + hold the coin, collect funding;
                              no direction bet, fixed 1x size, kept out of H8
  H10 residual_momentum       (second batch, 4c) coin-vs-coin momentum after removing BTC's part

Rules (the same as 1.9):
  * The last 12 months are a HOLDOUT that no choice ever looks at.
  * Walk-forward before it; costs per coin, and everything again at 2x costs.
  * Luck bar counts every setting ever tried: 939 before 2.0, 949 after.
  * Deflated Sharpe and PBO, like 1.9.

Saves: results/research_2_0.md and results/research_2_0_summary.json (the dashboard reads it).
Nothing here sends an order or uses a key. The only download besides the coin
history is Deribit's free, public DVOL history (no account, no key).
"""
import json
import math
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

import config
import overfit
import portfolio_lab as L
import signals
from sizing_research import luck_bar

RES = config.RESULTS_DIR
PROGRESS = os.path.join(RES, "research_2_0_progress.json")
PNL_DIR = os.path.join(RES, "research_2_0_pnl")
OLD_PNL_DIR = os.path.join(RES, "research_1_9_pnl")      # the 1.9 paper books, for correlation and H8
TRIED_BEFORE = 939
SETTINGS_2_0 = 10                                         # H1 to H7, the H8 combo, H9 and H10
LUCK_DSR = 0.95
MAX_CORR = 0.7                                            # more than this = the same trade as a 1.9 book
PAPER_BOOKS_1_9 = {"max_breakout@10%": "max_breakout (1.9 paper)", "tsmom_28_5": "tsmom_28_5 (1.9 paper)"}
DROP_ONLY = ["worst drop under 30 %"]

TITLES = {
    "max_effect": "Lottery coins: biggest one-day jump in 28 days",
    "similar_days_book": "1000 similar days, traded",
    "panic_long": "Panic buy: very negative funding in a wild week",
    "strength_gated_breakout": "New-high buyer, only when 5 of 6 checks agree",
    "dvol_gate": "BTC/ETH trend, only while option fear is low",
    "dispersion_xs_mom": "Coin-vs-coin momentum, only when coins spread out",
    "btc_regime_alts": "Alts when they lead, else BTC, else cash",
    "funding_harvest": "Collect funding, price risk hedged (steady pot)",
    "residual_momentum": "Coin-vs-coin momentum after removing BTC's part",
}
HEDGED = {"funding_harvest"}                              # price-hedged: fixed 1x size, kept out of H8
HEDGE_USE = 1 / 1.2      # $1 of account holds $0.83 of each leg: the coin bought uses cash, the short 5x margin
TESTS = list(TITLES)


def say(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------
# DVOL (Deribit's implied-volatility index): free, public, daily
# ---------------------------------------------------------------
DERIBIT = "https://www.deribit.com/api/v2/public/get_volatility_index_data"


def dvol_path(cur):
    return os.path.join(config.DATA_DIR, f"dvol_{cur}.csv")


def download_dvol(cur, say=say):
    """Daily DVOL closes for BTC or ETH since it started (March 2021).
    Keeps a file in data/ and only asks for the newest days next time."""
    os.makedirs(config.DATA_DIR, exist_ok=True)
    path = dvol_path(cur)
    old = pd.read_csv(path, index_col=0, parse_dates=True)["dvol"] if os.path.exists(path) else pd.Series(dtype=float)
    start = int(pd.Timestamp("2021-03-01", tz="UTC").timestamp() * 1000)
    if len(old):
        start = int((old.index.max().tz_localize(None) - pd.Timedelta(days=3)).timestamp() * 1000)
    end = int(time.time() * 1000)
    rows = []
    for _ in range(30):                                   # pages of up to ~1000 rows, newest first
        url = (f"{DERIBIT}?currency={cur}&start_timestamp={start}&end_timestamp={end}&resolution=1D")
        req = urllib.request.Request(url, headers={"User-Agent": "doom-bot"})
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.loads(r.read().decode())["result"]
        data = res.get("data") or []
        rows += data
        cont = res.get("continuation")
        if not data or not cont or cont >= end:
            break
        end = cont
    if not rows and not len(old):
        raise RuntimeError("Deribit sent no DVOL rows")
    new = pd.Series({pd.to_datetime(t, unit="ms"): float(c) for t, _o, _h, _l, c in rows}, dtype=float)
    s = pd.concat([old, new])
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s.index.name = "day"
    s.rename("dvol").to_frame().to_csv(path)
    say(f"  DVOL {cur}: {len(s)} days, {s.index.min():%Y-%m-%d} to {s.index.max():%Y-%m-%d}")
    return s


def attach_dvol(D, synthetic, say=say, download=True):
    """Adds D['dvol'] (columns BTCUSDT/ETHUSDT, same days as the prices). Returns True if it worked.
    download=False uses only the file saved by the last download (the paper test does that)."""
    idx = D["close"].index
    cols = {}
    if synthetic:                                         # fake: realised volatility plus noise
        rng = np.random.default_rng(3)
        for c in ("BTCUSDT", "ETHUSDT"):
            if c in D["ret"]:
                rv = D["ret"][c].rolling(30, min_periods=20).std() * math.sqrt(365) * 100
                cols[c] = rv * np.exp(rng.normal(0, 0.15, len(rv)))
                cols[c].iloc[:420] = np.nan               # DVOL starts later than prices, like the real data
    else:
        for cur, c in (("BTC", "BTCUSDT"), ("ETH", "ETHUSDT")):
            if c not in D["close"]:
                continue
            try:
                if not download:
                    raise RuntimeError("download not asked for")
                s = download_dvol(cur, say)
            except Exception as e:
                if download:
                    say(f"  DVOL download failed for {cur} ({type(e).__name__}: {e}).")
                path = dvol_path(cur)
                if not os.path.exists(path):
                    continue
                if download:
                    say("  Using the DVOL file already saved.")
                s = pd.read_csv(path, index_col=0, parse_dates=True)["dvol"]
            s.index = pd.DatetimeIndex(s.index).normalize()
            if s.index.tz is None and idx.tz is not None:
                s.index = s.index.tz_localize(idx.tz)
            cols[c] = s.reindex(idx)
    if not cols:
        return False
    D["dvol"] = pd.DataFrame(cols, index=idx)
    return True


# ---------------------------------------------------------------
# The seven strategies (settings fixed in RESEARCH_2_0.md section 4)
# Each returns target weights: rows = days, columns = coins. Weights decided
# at a day's close are held during the NEXT day (portfolio_lab.run does that).
# ---------------------------------------------------------------
def _inv_vol(P, days=30):
    return 1 / P["ret"].rolling(days, min_periods=20).std()


def _share_book(sig, P, ok):
    """Coins with sig > 0 share the book by 1/volatility; the book is bigger when more
    coins qualify (the same sizing as max_breakout)."""
    inv = _inv_vol(P).where(ok)
    raw = (sig.clip(lower=0) * inv)
    w = raw.div(raw.sum(axis=1).replace(0, np.nan), axis=0)
    n = ok.sum(axis=1).replace(0, np.nan)
    return w.mul(sig.clip(lower=0).where(ok).sum(axis=1) / n, axis=0).fillna(0.0)


def max_effect(P):
    """H1. MAX = largest single-day return in the previous 28 days. Weekly: long the top
    third by MAX, short the bottom third, equal weight, half the book each side."""
    score = P["ret"].rolling(28, min_periods=28).max()
    return L._every(L._rank_book(score, L._listed(P, 28), 1 / 3), 7)


_SIMILAR_CACHE = {}


def similar_days_forecasts(P, every=3, warmup_days=730, say=say):
    """P(up) for every coin on every 3rd day, each made with only earlier outcomes."""
    key = (id(P), every)
    if key in _SIMILAR_CACHE:
        return _SIMILAR_CACHE[key]
    X = signals.features(P)
    days = sorted(X["day"].unique())
    first = P["close"].index[0] + pd.Timedelta(days=warmup_days)
    test_days = [d for d in days if d >= first][::every]
    out = pd.DataFrame(np.nan, index=P["close"].index, columns=P["close"].columns)
    for j, day in enumerate(test_days):
        past = X[(X["day"] <= day - pd.Timedelta(days=signals.HORIZON)) & X["fwd"].notna()]
        now = X[X["day"] == day]
        if len(now) == 0:
            continue
        fc = signals.forecast_rows(past, now, signals.K)
        if fc is None:
            continue
        for coin, p in zip(now["coin"], fc["p_up"]):
            out.at[day, coin] = p
        if j and j % 150 == 0:
            say(f"    similar days: {j} of {len(test_days)} forecast days done")
    _SIMILAR_CACHE[key] = out
    return out


def similar_days_book(P):
    """H2. Long P(up) >= 55 %, short P(up) <= 45 %, sized by 1/volatility, held 3 days."""
    p = similar_days_forecasts(P)
    made = p.notna().any(axis=1)
    sig = (p >= 0.55).astype(float) - (p <= 0.45).astype(float)
    inv = _inv_vol(P).where(p.notna())
    raw = sig * inv
    w = raw.div(inv.sum(axis=1).replace(0, np.nan), axis=0)
    w.loc[~made] = np.nan                                   # only forecast days set the book
    return w.ffill(limit=2).fillna(0.0)                     # held 3 days, then the next forecast


def panic_long(P):
    """H3. Long for the next day when funding z-score < -1 and 21-day volatility is at or
    above its own 75th percentile of the last 365 days. Long only."""
    f = P["funding"]
    z = (f - f.rolling(90, min_periods=60).mean()) / f.rolling(90, min_periods=60).std()
    vol = P["ret"].rolling(21, min_periods=15).std()
    high = vol >= vol.rolling(365, min_periods=180).quantile(0.75)
    sig = ((z < -1) & high).astype(float)
    return _share_book(sig, P, L._listed(P, 90))


def strength_gated_breakout(P):
    """H4. max_breakout (20-day, 'max') held only while 5+ of the 6 trend checks say up."""
    w = L.max_breakout(P, 20, "max")
    strong = signals.trend_score(P["close"]) >= 5 / 6 - 1e-9
    return w.where(strong, 0.0).fillna(0.0)


def dvol_gate(P):
    """H5. BTC and ETH: long when the 28-day return is positive AND DVOL is below its own
    median of the previous 365 days. Otherwise cash. Sized by 1/volatility."""
    if "dvol" not in P or P["dvol"].dropna(how="all").empty:
        return None
    coins = [c for c in ("BTCUSDT", "ETHUSDT") if c in P["dvol"]]
    close = P["close"][coins]
    dv = P["dvol"][coins]
    calm = dv < dv.rolling(365, min_periods=180).median().shift(1)
    up = close / close.shift(28) - 1 > 0
    sig = (up & calm).astype(float)
    inv = _inv_vol({"ret": P["ret"][coins]})
    raw = sig * inv
    w = raw.div(inv.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return w.reindex(columns=P["close"].columns, fill_value=0.0)


def dispersion_xs_mom(P):
    """H6. 28-day cross-coin momentum (top/bottom third, weekly), only on days when the
    spread of 28-day returns across coins is above its own median of the previous 365 days."""
    r28 = P["close"] / P["close"].shift(28) - 1
    w = L.xs_momentum(P, 28, 1 / 3, 7)
    disp = r28.where(L._listed(P, 28)).std(axis=1)
    on = disp > disp.rolling(365, min_periods=180).median().shift(1)
    return w.mul(on.astype(float), axis=0).fillna(0.0)


def btc_regime_alts(P):
    """H7. Weekly: BTC above its 200-day average and the median alt beat BTC over 28 days ->
    all alts, equal weight; BTC above its 200-day average only -> BTC; else cash. Long only."""
    close = P["close"]
    btc = "BTCUSDT" if "BTCUSDT" in close else close.columns[0]
    alts = [c for c in close.columns if c != btc]
    above = close[btc] > close[btc].rolling(200, min_periods=200).mean()
    r28 = close / close.shift(28) - 1
    ok = L._listed(P, 28)
    alt_med = r28[alts].where(ok[alts]).median(axis=1)
    alts_lead = alt_med > r28[btc]
    w = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    n_alts = ok[alts].sum(axis=1).replace(0, np.nan)
    alt_w = ok[alts].astype(float).div(n_alts, axis=0).fillna(0.0)
    use_alts = (above & alts_lead).values
    w.loc[use_alts, alts] = alt_w.loc[use_alts].values
    w.loc[(above & ~alts_lead).values, btc] = 1.0
    return L._every(w, 7)


def funding_harvest(P):
    """H9. Hold a short perp plus the same amount of the coin itself on every coin whose
    30-day average funding is above 5 % a year and whose 3-day average is above zero.
    Equal money per coin held, the whole book in use. Returns the PERP weights (negative =
    short); hedged_panel() turns them into the hedged result. Funding here is per day."""
    f = P["funding"]
    year_rate = f.rolling(30, min_periods=30).mean() * 365
    recent = f.rolling(3, min_periods=3).mean()
    hold = (year_rate > 0.05) & (recent > 0) & L._listed(P, 30)
    n = hold.sum(axis=1).replace(0, np.nan)
    return -hold.astype(float).div(n, axis=0).fillna(0.0) * HEDGE_USE


def hedged_panel(P):
    """The panel a hedged book sees: price moves cancel (short perp + the coin held), so the
    daily 'return' is zero and only funding is left. Costs count twice (two legs).
    No liquidation check: the coin held covers the short's losses (exchange and basis risk
    are NOT modelled, see RESEARCH_2_0.md 4c)."""
    zero = P["ret"].where(P["ret"].isna(), 0.0)
    return {"close": P["close"], "ret": zero, "funding": P["funding"], "cost_scale": 2.0}


def residual_momentum(P):
    """H10. Beta to BTC over 90 days; residual = coin return - beta x BTC return;
    score = 28-day sum of residuals / their 28-day standard deviation.
    Weekly: long the top third, short the bottom third."""
    r = P["ret"]
    btc = "BTCUSDT" if "BTCUSDT" in r else r.columns[0]
    b = r[btc]
    beta = r.rolling(90, min_periods=90).cov(b).div(b.rolling(90, min_periods=90).var(), axis=0)
    resid = r - beta.mul(b, axis=0)
    score = resid.rolling(28, min_periods=28).sum() / resid.rolling(28, min_periods=28).std()
    ok = L._listed(P, 90) & beta.notna()
    ok[btc] = False                                       # BTC's own residual is zero by definition
    return L._every(L._rank_book(score, ok, 1 / 3), 7)


FUNCS = {"max_effect": max_effect, "similar_days_book": similar_days_book, "panic_long": panic_long,
         "strength_gated_breakout": strength_gated_breakout, "dvol_gate": dvol_gate,
         "dispersion_xs_mom": dispersion_xs_mom, "btc_regime_alts": btc_regime_alts,
         "funding_harvest": funding_harvest, "residual_momentum": residual_momentum}
SOURCES = {"max_effect": "Li et al. 2021", "similar_days_book": "your 1000-possibilities idea",
           "panic_long": "askrubyai funding crowding", "strength_gated_breakout": "our bar + Clenow/Carver",
           "dvol_gate": "Deribit DVOL", "dispersion_xs_mom": "AUT/ACFR + dispersion",
           "btc_regime_alts": "rotation research + BTC 200-day",
           "funding_harvest": "He, Manela, Ross, von Wachter (perp funding)",
           "residual_momentum": "Blitz, Huij, Martens 2011 (residual momentum)"}
for _n, _f in FUNCS.items():                              # register so portfolio_lab.evaluate can run them
    L.ALL_FAMILIES[_n] = (_f, [{}], "daily", SOURCES[_n])


# ---------------------------------------------------------------
# One test, progress, report
# ---------------------------------------------------------------
def load_progress(fresh):
    if fresh or not os.path.exists(PROGRESS):
        return {}
    with open(PROGRESS, encoding="utf-8") as f:
        return json.load(f)


def save_progress(done):
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(done, f, indent=1, default=str)


def run_test(name, D, holdout_start):
    if name in HEDGED:                                    # fixed 1x, price moves cancel
        res = L.evaluate(name, hedged_panel(D), L.DAY, holdout_start, say, target_vol=None)
    else:
        res = L.evaluate(name, D, L.DAY, holdout_start, say, target_vol=L.TARGET_VOL)
    if res is None:
        return None
    ok, failed = L.gate(res)
    if res["holdout"]["sharpe"] <= 0:
        ok, failed = False, failed + ["last 12 months (holdout) lost"]
    os.makedirs(PNL_DIR, exist_ok=True)
    pd.DataFrame({"pnl": res["oos_pnl"]}).to_csv(os.path.join(PNL_DIR, f"{name}_oos.csv"))
    pd.DataFrame({"pnl": res["holdout_pnl"]}).to_csv(os.path.join(PNL_DIR, f"{name}_holdout.csv"))
    return {"name": name, "title": TITLES[name], "source": SOURCES[name], "oos": res["oos"],
            "oos_2x": res["oos_2x"], "windows_up": res["windows_up"], "windows": res["windows"],
            "holdout": res["holdout"], "pass": ok, "failed": failed, "wiped": res["wiped"]}


def read_pnl(name, part, folder=None):
    p = os.path.join(folder or PNL_DIR, f"{name}_{part}.csv")
    return pd.read_csv(p, index_col=0, parse_dates=True)["pnl"]


def old_books(holdout_start):
    """The 1.9 paper books' daily results (before + inside the holdout), if 1.9 ran."""
    out = {}
    for n, label in PAPER_BOOKS_1_9.items():
        try:
            out[label] = pd.concat([read_pnl(n, "oos", OLD_PNL_DIR), read_pnl(n, "holdout", OLD_PNL_DIR)])
        except (OSError, KeyError, ValueError):
            pass
    return out


def equal_risk(series, holdout_start):
    """Each member at 20 % volatility (past days only), averaged, then the mix at 20 % again."""
    scaled = []
    for s in series:
        s = s.sort_index()
        v = s.ewm(span=60, min_periods=30).std().shift(1) * math.sqrt(L.DAY)
        scaled.append((s * (L.TARGET_VOL / v).clip(upper=5)).dropna())
    mix = pd.concat(scaled, axis=1).fillna(0.0).mean(axis=1)
    v = mix.ewm(span=60, min_periods=30).std().shift(1) * math.sqrt(L.DAY)
    mix = (mix * (L.TARGET_VOL / v).clip(upper=3)).dropna()
    return mix.loc[mix.index < holdout_start], mix.loc[mix.index >= holdout_start]


def verdict(r, luck_hi, max_corr):
    """The rules in RESEARCH_2_0.md section 4b. Returns (status, reasons)."""
    if r.get("skipped"):
        return "skipped (no data)", []
    holdout_ok = r["holdout"]["sharpe"] > 0
    if not r["pass"]:
        if r["failed"] == DROP_ONLY and holdout_ok:
            return "paper at half size (failed only the drop check)", []
        return "no edge", r["failed"]
    reasons = []
    if luck_hi is not None and r["oos"]["sharpe"] <= luck_hi:
        reasons.append(f"Sharpe {r['oos']['sharpe']} not above the luck bar {luck_hi}")
    if r.get("dsr") is None or r["dsr"] < LUCK_DSR:
        reasons.append(f"Deflated Sharpe {r.get('dsr')} under {LUCK_DSR}")
    if max_corr is not None and max_corr > MAX_CORR:
        reasons.append(f"moves with a 1.9 paper book (correlation {max_corr})")
    if r.get("name") in HEDGED:                           # 4c: the backtest has no basis or exchange risk
        reasons.append("price-hedged: the backtest leaves out basis and exchange risk, so half size at most")
    if reasons:
        return "paper at half size", reasons
    return "CANDIDATE: paper test 3 months, then real money only on your yes", []


def table(rows):
    head = (f"{'test':<26}{'Sharpe':>7}{'2x cost':>8}{'90d up':>8}{'worst':>7}"
            f"{'HOLDOUT':>9}{'hold %':>8}{'DSR':>6}{'corr':>6}  verdict")
    out = [head, "-" * len(head)]
    for r in rows:
        if r.get("skipped"):
            out.append(f"{r['name']:<26}  skipped (no data or error)")
            continue
        o = r["oos"]
        out.append(f"{r['name']:<26}{o['sharpe']:>7}{r['oos_2x']['sharpe']:>8}"
                   f"{str(r['windows_up']) + '/' + str(r['windows']):>8}{o['max_dd']:>7}"
                   f"{r['holdout']['sharpe']:>9}{r['holdout']['total']:>8}"
                   f"{(r.get('dsr') if r.get('dsr') is not None else '-'):>6}"
                   f"{(r.get('max_corr') if r.get('max_corr') is not None else '-'):>6}  {r['status']}"
                   + (": " + "; ".join(r["reasons"]) if r.get("reasons") else ""))
    return "\n".join(out)


def main():
    synthetic = "--synthetic" in sys.argv
    os.makedirs(RES, exist_ok=True)
    global PROGRESS, PNL_DIR, OLD_PNL_DIR
    if synthetic:                                         # never mix fake results with real ones
        PROGRESS = os.path.join(RES, "research_2_0_progress_synthetic.json")
        PNL_DIR = os.path.join(RES, "research_2_0_pnl_synthetic")
        OLD_PNL_DIR = os.path.join(RES, "research_1_9_pnl_synthetic")
    done = load_progress("--fresh" in sys.argv)
    t0 = time.time()
    import research_1_9                                   # same coins and data as 1.9
    D = research_1_9.get_data(synthetic)
    say("DVOL history (Deribit, free and public)...")
    have_dvol = attach_dvol(D, synthetic)
    if not have_dvol:
        say("  No DVOL data: H5 dvol_gate is reported as skipped (it still counts toward the luck total).")
    end = D["ret"].index[-1].floor("1D")
    holdout_start = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    years = (holdout_start - D["ret"].index[0]).days / 365
    say(f"\nData: {D['ret'].shape[1]} coins, {D['ret'].index[0]:%Y-%m-%d} to {end:%Y-%m-%d}."
        f" Holdout (never used for picking): {holdout_start:%Y-%m-%d} onward.\n")

    for name in TESTS:
        if name in done and not (done[name].get("skipped") and name == "dvol_gate" and have_dvol):
            say(f"{name}: already done, skipping (use --fresh to redo)")
            continue
        say(f"{name}: testing...")
        t = time.time()
        try:
            r = run_test(name, D, holdout_start)
        except Exception as e:
            say(f"  {name} failed: {type(e).__name__}: {e}")
            r = None
        done[name] = r or {"name": name, "title": TITLES[name], "skipped": True}
        save_progress(done)
        say(f"  done in {time.time() - t:.0f}s")

    tried = TRIED_BEFORE + SETTINGS_2_0
    bar_lo, bar_hi = luck_bar(SETTINGS_2_0, years), luck_bar(tried, years)
    rows = [done[n] for n in TESTS if n in done]
    real = [r for r in rows if not r.get("skipped")]

    # overfitting checks
    X = pd.DataFrame({r["name"]: read_pnl(r["name"], "oos") for r in real})
    p20 = overfit.pbo(X.dropna(how="all").fillna(0.0)) if X.shape[1] >= 2 else {}
    for r in real:
        p = read_pnl(r["name"], "oos")
        r["dsr"] = overfit.deflated_sharpe(p, tried, 1.0 / max(len(p), 2))

    # does it add anything to the 1.9 paper books?
    books = old_books(holdout_start)
    for r in real:
        mine = read_pnl(r["name"], "oos")
        cs = [round(float(pd.concat([mine, b], axis=1).dropna().corr().iloc[0, 1]), 2)
              for b in books.values() if len(pd.concat([mine, b], axis=1).dropna()) > 60]
        cs = [c for c in cs if not math.isnan(c)]
        r["max_corr"] = max(cs) if cs else None
    for r in rows:
        r["status"], r["reasons"] = verdict(r, bar_hi, r.get("max_corr"))
    save_progress(done)

    lines = ["", "DOOM BOT 2.0 RESEARCH (pre-registered in RESEARCH_2_0.md; walk-forward before the holdout;"
             " holdout = last 12 months, untouched)", "", table(rows), "",
             "Sharpe/2x cost/90d up/worst: out-of-sample before the holdout, book at 20 % yearly volatility"
             " (funding_harvest: fixed size, all money in hedged pairs).",
             f"Luck bar: {bar_lo} ({SETTINGS_2_0} settings in 2.0) to {bar_hi} ({tried} settings tried in all versions).",
             f"DSR = Deflated Sharpe (0.95+ is strong). corr = highest correlation with a 1.9 paper book"
             f" (above {MAX_CORR} = the same trade). PBO over the 2.0 tests: {p20.get('pbo')}."]

    # H8 combo: passes + 1.9 paper books
    members = {r["name"]: pd.concat([read_pnl(r["name"], "oos"), read_pnl(r["name"], "holdout")])
               for r in real if r["status"] != "no edge" and r["name"] not in HEDGED}
    combo = None
    if members:
        allm = dict(members)
        allm.update(books)
        o, h = equal_risk(list(allm.values()), holdout_start)
        so, sh = L.stats(o), L.stats(h)
        combo = {"members": list(allm), "sharpe": so["sharpe"], "max_dd": so["max_dd"],
                 "per_month": so["per_month"], "holdout_sharpe": sh["sharpe"], "holdout_pct": sh["total"]}
        lines += ["", f"H8 COMBO ({', '.join(allm)}; equal risk, 20 % volatility): Sharpe {so['sharpe']},"
                  f" worst {so['max_dd']} %, {so['per_month']} %/mo; HOLDOUT Sharpe {sh['sharpe']},"
                  f" {sh['total']} % (worst {sh['max_dd']} %)."]
    else:
        lines += ["", "H8 combo not built: no 2.0 test passed. That is a real answer, not a reason to try"
                  " more variants (RESEARCH_2_0.md 4b)."]
    lines += ["", f"Took {(time.time() - t0) / 60:.1f} min."]
    say("\n".join(lines))

    good = [r for r in rows if r.get("status", "").startswith(("CANDIDATE", "paper"))]
    plain = (f"{len(good)} of {len(rows)} new ideas earned a paper test: "
             + "; ".join(r["title"] for r in good) + "." if good else
             f"None of the {len(real)} new ideas tested so far beat the bar. That is the normal outcome;"
             " nothing changes in the paper tests.")
    summary = {"synthetic": synthetic, "updated": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"),
               "data_to": f"{end:%Y-%m-%d}", "luck_bar": [bar_lo, bar_hi], "tried": tried,
               "pbo": p20.get("pbo"), "plain": plain, "combo": combo,
               "rows": [{"name": r["name"], "title": r.get("title", r["name"]), "status": r["status"],
                         "reasons": r.get("reasons", []),
                         "sharpe": None if r.get("skipped") else r["oos"]["sharpe"],
                         "holdout_sharpe": None if r.get("skipped") else r["holdout"]["sharpe"],
                         "holdout_pct": None if r.get("skipped") else r["holdout"]["total"],
                         "dsr": r.get("dsr"), "max_corr": r.get("max_corr")} for r in rows]}
    tag = "_synthetic" if synthetic else ""
    with open(os.path.join(RES, f"research_2_0_summary{tag}.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, default=str)
    with open(os.path.join(RES, f"research_2_0{tag}.md"), "w", encoding="utf-8") as f:
        f.write("# Doom Bot 2.0 research\n\n```\n" + "\n".join(lines) + "\n```\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
