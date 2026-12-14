"""
portfolio.py  -  Doom Bot 1.1: the same trend rules on several coins at once.

Why: on BTC alone the best rules reached a Sharpe of about 0.7, under the 0.8
bar. The best-evidenced way to raise it is not more tuning on BTC (we have
already tried about 164 settings there) but spreading the same trend
following over markets that don't move together. When one coin chops
sideways, another may be trending.

The plan, fixed BEFORE seeing any result:
  * Strategy: doom_mix with the news filter always on ("doom_mix_news").
  * Coins: BTC, ETH, SOL, plus gold if Binance's free archive has enough of it.
    A market is used only if its history starts before 2021-01-01, so every
    market covers the 2022 crash.
  * Each market trades its own equal slice of the account, risking 1 % of its
    slice per trade, leverage capped at 5x. Because the 1 % risk is measured
    from each market's own stop distance, every market carries about the same
    risk per trade ("risk parity"). The slices are reset to equal at the start
    of every 90-day test window.
  * Judged by the SAME gate as everything else, against an equal-weight basket
    of the same coins simply bought and held (spot, no funding).

Nothing here places orders or uses API keys. It only reads public price history.
"""
import os

import numpy as np
import pandas as pd

import config
import data
from backtester import stats
from run_backtest import verdict
from walkforward import walk_forward, benchmark, windows

STRATEGY = "doom_mix_news"
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
GOLD = ["XAUUSDT", "PAXGUSDT"]           # first one with enough history is used
SLEEVE_SIZING = {"sizing": "risk", "risk_pct": 1.0, "max_leverage": 5.0}
MUST_START_BEFORE = pd.Timestamp("2021-01-01", tz="UTC")

# Every strategy setting and research variant tried before Doom Bot 1.1
# (160 rule settings in run_all.py + 4 research variants in 1.0.1).
TRIED_BEFORE_1_1 = 164


def load_markets(download=True, say=print):
    """{symbol: candles} for every market with enough history, and why others were skipped."""
    markets, skipped = {}, {}
    for sym in COINS + GOLD:
        if sym in GOLD and any(g in markets for g in GOLD):
            continue                                 # one gold market is enough
        try:
            path = data.binance_path(sym)
            if download:
                try:
                    path = data.download_binance(sym)
                except Exception as e:
                    if not os.path.exists(path):
                        raise RuntimeError(f"could not download it ({e})")
            df = data.load(path)
        except Exception as e:
            skipped[sym] = str(e)[:120]
            continue
        if df["time"].iloc[0] >= MUST_START_BEFORE:
            skipped[sym] = f"history only starts {df['time'].iloc[0].date()} (need before 2021)"
            continue
        markets[sym] = df
    for sym, why in skipped.items():
        say(f"  skipped {sym}: {why}")
    return markets, skipped


def align(markets):
    """
    Cut every market so its 90-day test windows line up with BTC's.
    Each market starts at the first BTC window boundary on or after its own first candle.
    """
    anchor = min(df["time"].iloc[0] for df in markets.values())
    step = pd.Timedelta(days=config.TEST_DAYS)
    out = {}
    for sym, df in markets.items():
        k = int(np.ceil((df["time"].iloc[0] - anchor) / step))
        start = anchor + k * step
        out[sym] = df[df["time"] >= start].reset_index(drop=True)
    return out


def window_bounds(markets):
    """(start, end) times of every test window, from the market with the longest history."""
    longest = max(markets.values(), key=len)
    t = longest["time"]
    return [(t.iloc[b], t.iloc[min(c, len(t) - 1)]) for _, b, c in windows(longest)]


def combine(curves, bounds):
    """
    Equal slices, reset at each window start. curves: {symbol: equity Series by time}.
    Returns (portfolio equity Series starting at START_EQUITY, list of window returns in %).
    """
    equity, parts, window_returns = config.START_EQUITY, [], []
    for t0, t1 in bounds:
        rel = []
        for c in curves.values():
            seg = c[(c.index >= t0) & (c.index < t1)]
            if seg.empty:
                continue                              # market not trading yet in this window
            before = c[c.index < t0]
            base = before.iloc[-1] if len(before) else seg.iloc[0]
            if base <= 0:
                continue
            rel.append(seg / base)
        if not rel:
            continue
        idx = sorted(set().union(*[r.index for r in rel]))
        grid = pd.concat([r.reindex(idx).ffill().bfill() for r in rel], axis=1).mean(axis=1)
        parts.append(equity * grid)
        window_returns.append(round((grid.iloc[-1] - 1) * 100, 2))
        equity = equity * grid.iloc[-1]
    curve = pd.concat(parts)
    return curve[~curve.index.duplicated()], window_returns


def _row(name, s, double_ret=None, windows_up=None, verdict_=None):
    return {"variant": name, "verdict": verdict_, "net_return_pct": s["net_return_pct"],
            "max_drawdown_pct": s["max_drawdown_pct"], "sharpe": s["sharpe"],
            "double_cost_return_pct": double_ret, "windows_profitable": windows_up, "eth": None}


def month_stats(equity, label):
    """Calendar-month returns of an equity curve: best, worst, median, how often up."""
    try:
        ends = equity.resample("ME").last()
    except ValueError:                         # older pandas calls it "M"
        ends = equity.resample("M").last()
    prev = pd.concat([pd.Series([equity.iloc[0]]), ends.iloc[:-1]]).values
    r = (ends.values / prev - 1) * 100
    r = r[np.isfinite(r)]
    if not len(r):
        return None
    return {"setup": label, "months": int(len(r)), "best_pct": round(float(r.max()), 1),
            "worst_pct": round(float(r.min()), 1), "median_pct": round(float(np.median(r)), 1),
            "profitable_pct": round(float((r > 0).mean() * 100), 0),
            "months_100_plus": int((r >= 100).sum())}


def month_lines(rows):
    """The same table as markdown (research.md and the monthly report)."""
    if not rows:
        return []
    out = ["| setup | months | best month % | worst month % | median month % | months up | months +100% or more |",
           "|---|---|---|---|---|---|---|"]
    out += [f"| {m['setup']} | {m['months']} | {m['best_pct']} | {m['worst_pct']} | {m['median_pct']} | "
            f"{int(m['profitable_pct'])}% | {m['months_100_plus']} |" for m in rows]
    return out


def print_months(rows, say=print):
    say(f"\nMonth by month (calendar months of the test periods):")
    say(f"{'setup':40}{'months':>7}{'best%':>8}{'worst%':>8}{'median%':>9}{'up months':>10}{'+100% months':>13}")
    for m in rows:
        say(f"{m['setup']:40}{m['months']:>7}{m['best_pct']:>8}{m['worst_pct']:>8}"
            f"{m['median_pct']:>9}{str(int(m['profitable_pct'])) + '%':>10}{m['months_100_plus']:>13}")


def run(markets=None, quiet=False):
    """Walk-forward every market, combine them, and judge the portfolio with the gate."""
    say = (lambda *a: None) if quiet else print
    if markets is None:
        markets, skipped = load_markets(say=say)
    else:
        skipped = {}
    if len(markets) < 2:
        msg = (f"Portfolio not tested: only {len(markets)} market had enough history "
               f"(need 2 or more). Paper mode stays UNPROVEN, fake money only.")
        say(msg)
        return {"markets": list(markets), "skipped": skipped, "variants": [], "verdict": "NOT RUN",
                "checks": {}, "portfolio": None, "basket": None, "avg_correlation": None,
                "windows": [], "tried_total": TRIED_BEFORE_1_1, "message": msg}
    markets = align(markets)
    bounds = window_bounds(markets)
    say(f"Markets: {', '.join(markets)}   strategy: {STRATEGY}   "
        f"each slice risks {SLEEVE_SIZING['risk_pct']:g} % per trade, cap {SLEEVE_SIZING['max_leverage']:g}x\n")

    sleeves, rows = {}, []
    say(f"{'market':22}{'return%':>9}{'maxDD%':>8}{'Sharpe':>8}{'2x cost%':>9}{'windows+':>9}"
        f"{'spot Sharpe':>13}")
    for sym, df in markets.items():
        wf = walk_forward(df, STRATEGY, **SLEEVE_SIZING)
        dbl = walk_forward(df, STRATEGY, cost_multiplier=2.0, chosen=wf["picks"], **SLEEVE_SIZING)
        spot = benchmark(df.assign(funding_rate=0.0))
        up = sum(w["test_return_pct"] > 0 for w in wf["windows"])
        sleeves[sym] = {"wf": wf, "double": dbl, "spot": spot}
        s = wf["stats"]
        wins = f"{up}/{len(wf['windows'])}"
        say(f"{sym:22}{s['net_return_pct']:>9}{s['max_drawdown_pct']:>8}{s['sharpe']:>8}"
            f"{dbl['stats']['net_return_pct']:>9}{wins:>9}{spot['stats']['sharpe']:>13}")
        rows.append(_row(sym, s, dbl["stats"]["net_return_pct"], wins, "part of portfolio"))

    # the portfolio, at normal and double costs, and the buy-and-hold basket
    eq, win_ret = combine({k: v["wf"]["equity"] for k, v in sleeves.items()}, bounds)
    eq2, _ = combine({k: v["double"]["equity"] for k, v in sleeves.items()}, bounds)
    basket, _ = combine({k: v["spot"]["equity"] for k, v in sleeves.items()}, bounds)
    trades = pd.concat([v["wf"]["trades"] for v in sleeves.values()], ignore_index=True)
    p = stats(eq, trades, config.TIMEFRAME)
    p2 = stats(eq2, trades, config.TIMEFRAME)
    b = stats(basket, trades.iloc[0:0], config.TIMEFRAME)
    label, checks = verdict(p, p2, [{"test_return_pct": r} for r in win_ret], b["sharpe"])
    up = sum(r > 0 for r in win_ret)

    daily = pd.concat({k: v["wf"]["equity"].resample("1D").last().pct_change()
                       for k, v in sleeves.items()}, axis=1).dropna()
    corr = daily.corr().values
    avg_corr = float(corr[np.triu_indices_from(corr, 1)].mean()) if len(sleeves) > 1 else 1.0

    failed = [k for k, ok in checks.items() if not ok]
    pwins = f"{up}/{len(win_ret)}"
    say(f"\n{'PORTFOLIO':22}{p['net_return_pct']:>9}{p['max_drawdown_pct']:>8}{p['sharpe']:>8}"
        f"{p2['net_return_pct']:>9}{pwins:>9}  -> {label}"
        + (f" (failed: {', '.join(failed)})" if failed else ""))
    say(f"{'spot basket (benchmark)':22}{b['net_return_pct']:>9}{b['max_drawdown_pct']:>8}{b['sharpe']:>8}")
    say(f"Average day-to-day correlation between the markets' results: {avg_corr:.2f} "
        f"(lower = more benefit from spreading)")
    tried = TRIED_BEFORE_1_1 + 1
    say(f"Configurations tried in total, all versions: {tried} "
        f"({TRIED_BEFORE_1_1} before 1.1, plus this one portfolio, fixed in advance)")

    # month-by-month view of the best sized setups
    monthly = []
    if "BTCUSDT" in sleeves:
        btc2 = walk_forward(markets["BTCUSDT"], "doom_mix", sizing="risk", risk_pct=2.0, max_leverage=5.0)
        monthly.append(month_stats(btc2["equity"], "doom_mix BTC, risk 2%, cap 5x"))
    monthly.append(month_stats(eq, f"3-coin portfolio, risk 1%, cap 5x"))
    monthly.append(month_stats(basket, "hold the coins (spot basket)"))
    monthly = [m for m in monthly if m]
    print_months(monthly, say)

    rows.append(_row("PORTFOLIO", p, p2["net_return_pct"], pwins, label))
    rows.append(_row("spot basket (benchmark)", b, None, None, "benchmark"))
    if label == "EDGE":
        msg = (f"PORTFOLIO PASSED every check ({', '.join(sleeves)}), after {tried} configurations "
               f"tried in total, so treat it as a strong lead, not proof. Next version: paper "
               f"trade all the markets together. Until then paper mode stays UNPROVEN.")
    else:
        msg = (f"Portfolio did not pass (failed: {', '.join(failed)}). {tried} configurations "
               f"tried in total. Paper mode stays UNPROVEN, fake money only.")
    say("\n" + msg)
    return {"markets": list(sleeves), "skipped": skipped, "variants": rows, "verdict": label,
            "checks": checks, "portfolio": p, "basket": b, "avg_correlation": round(avg_corr, 2),
            "windows": win_ret, "tried_total": tried, "message": msg, "monthly": monthly}
