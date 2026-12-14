"""
montecarlo.py  -  Doom Bot 1.8: "how bad could a year get?"

A backtest is ONE path through history. Monte Carlo reshuffles that history
10,000 times to see the spread of years the same strategy could have had.

How: take the strategy's daily results (out-of-sample only), cut them into
20-day blocks (so losing streaks stay together, as they do in real markets),
and glue random blocks into 10,000 fake years. Then count:
    median year, the 5 % worst year,
    chance of a 20 %, 30 % or 50 % drop from a high point,
    chance of ruin (account down 90 %, or one day that would liquidate it).

Size: the strategies in 1.8 hold many coins at once, so their size is a
yearly volatility target, not "risk per trade". The table shows several sizes;
the old "1/2/3 % risk per trade" rows exist for the 1.6/1.7 single-coin tests.
The suggestion is the largest size that keeps the chance of a 30 % drop under 5 %.

1.9 adds a "haircut": a backtest's average day is an estimate and usually
too high (published edges lose about half out of sample). With haircut=0.5
every day's result is lowered by half of the average day before reshuffling,
so the paths show a strategy only half as good as it looked. In 1.9 the
suggested size comes from these halved paths, not from the backtest as it is.
"""
import numpy as np
import pandas as pd

PATHS = 10_000
DAYS = 365
BLOCK = 20
SIZES = (0.10, 0.20, 0.30, 0.40, 0.60, 0.80)       # yearly volatility targets


def bootstrap(pnl, paths=PATHS, days=DAYS, block=BLOCK, seed=0):
    """paths x days of daily returns made of random 20-day blocks of the real ones."""
    x = np.asarray(pd.Series(pnl).dropna(), dtype=float)
    if len(x) < block * 3:
        raise ValueError("not enough days for a Monte Carlo")
    rng = np.random.default_rng(seed)
    n_blocks = -(-days // block)
    starts = rng.integers(0, len(x) - block + 1, size=(paths, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(paths, -1)[:, :days]
    return x[idx]


def simulate(pnl, scale=1.0, **kw):
    """Fake years at `scale` times the tested size (tested at 20 % volatility: scale 2 = 40 %)."""
    r = np.clip(bootstrap(pnl, **kw) * scale, -1.0, None)
    eq = np.cumprod(1 + r, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.ones((len(eq), 1)), eq], axis=1), axis=1)[:, 1:]
    worst_dd = (eq / peak - 1).min(axis=1)
    ruined = (eq.min(axis=1) <= 0.10) | (r.min(axis=1) <= -0.90)
    final = np.where(ruined, np.minimum(eq[:, -1], 0.10), eq[:, -1]) - 1
    return {"median_pct": round(float(np.median(final)) * 100, 1),
            "worst5_pct": round(float(np.percentile(final, 5)) * 100, 1),
            "best5_pct": round(float(np.percentile(final, 95)) * 100, 1),
            "p_dd20": round(float((worst_dd <= -0.20).mean()) * 100, 1),
            "p_dd30": round(float((worst_dd <= -0.30).mean()) * 100, 1),
            "p_dd50": round(float((worst_dd <= -0.50).mean()) * 100, 1),
            "p_ruin": round(float(ruined.mean()) * 100, 2),
            "p_loss": round(float((final < 0).mean()) * 100, 1),
            # 1.9 profit ladder: the drop and the monthly return the user actually feels
            "dd_median_pct": round(float(np.median(worst_dd)) * 100, 1),          # typical worst drop in a year
            "dd_worst5_pct": round(float(np.percentile(worst_dd, 5)) * 100, 1),   # worst drop in a bad (1 in 20) year
            "per_month_pct": round(((1 + float(np.median(final))) ** (1 / 12) - 1) * 100, 2)}


def table(pnl, tested_vol=0.20, sizes=SIZES, haircut=0.0, **kw):
    """One row per size. Returns (rows, suggested size or None).
    haircut > 0: also run paths with the average day cut by that share, and suggest from those."""
    pnl = pd.Series(pnl).dropna()
    cut = pnl - haircut * max(float(pnl.mean()), 0.0) if haircut else None   # never 'cut' a losing average upward
    rows, best, failed = [], None, False
    for v in sizes:
        s = simulate(pnl, v / tested_vol, **kw)
        s["size"] = f"{int(v * 100)} % vol"
        s["vol"] = v
        check = s
        if cut is not None:
            h = simulate(cut, v / tested_vol, **kw)
            s["median_cut"], s["p_dd30_cut"], s["p_ruin_cut"] = h["median_pct"], h["p_dd30"], h["p_ruin"]
            s["haircut"] = haircut
            check = h
        rows.append(s)
        # the suggestion is the largest size with every smaller size also safe (stops at the first unsafe one)
        if check["p_dd30"] < 5 and check["p_ruin"] == 0 and not failed:
            best = v
        else:
            failed = True
    return rows, best


def risk_table(pnl_at_1pct, risks=(1.0, 2.0, 3.0), haircut=0.0, **kw):
    """Same thing for the single-coin strategies sized as % risk per trade (daily results at 1 %).
    haircut works as in table(): the suggestion then comes from the halved paths."""
    pnl = pd.Series(pnl_at_1pct).dropna()
    cut = pnl - haircut * max(float(pnl.mean()), 0.0) if haircut else None
    rows, best, failed = [], None, False
    for k in risks:
        s = simulate(pnl, k, **kw)
        s["size"] = f"{k:g} % risk"
        s["risk"] = k
        check = s
        if cut is not None:
            h = simulate(cut, k, **kw)
            s["median_cut"], s["p_dd30_cut"], s["p_ruin_cut"] = h["median_pct"], h["p_dd30"], h["p_ruin"]
            s["per_month_cut"] = h["per_month_pct"]
            s["haircut"] = haircut
            check = h
        rows.append(s)
        if check["p_dd30"] < 5 and check["p_ruin"] == 0 and not failed:
            best = k
        else:
            failed = True
    return rows, best


# ---------------------------------------------------------------
# 1.9 PROFIT LADDER: "what does more profit cost?"
# ---------------------------------------------------------------
# Making more money from the SAME edge is a sizing question, not a new strategy.
# Sizing is not a new tested idea, so it does not raise the luck bar.
# The ladder shows, for each size, the typical month and year and the drop that comes with it,
# and marks the largest size where a 30 % drop stays under 5 % even if the edge is only half as good.
LADDER_VOLS = (0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.50, 0.60)


def ladder(pnl, tested_vol=0.20, vols=LADDER_VOLS, haircut=0.5, **kw):
    """A finer size grid for one book (a 'pot' or the combined book). Returns (rows, suggested vol)."""
    rows, best = table(pnl, tested_vol=tested_vol, sizes=vols, haircut=haircut, **kw)
    # monthly return if the edge is only half as good (what to plan with)
    for r in rows:
        if "median_cut" in r:
            r["per_month_cut"] = round(((1 + r["median_cut"] / 100) ** (1 / 12) - 1) * 100, 2)
    return rows, best


def ladder_lines(entries):
    """entries: list of (name, rows, best). One table: return and drop at each size, side by side."""
    head = (f"  {'book':<24}{'size':<12}{'%/month':>8}{'year':>8}{'typical drop':>14}{'bad-year drop':>15}"
            f"{'P(-30%)':>9}  | {'%/month if edge halves':>23}{'P(-30%)':>9}")
    out = ["PROFIT LADDER (median of 10,000 fake years; 'bad year' = 1 in 20):", head]
    for name, rows, best in entries:
        for i, r in enumerate(rows):
            pick = r.get("vol", r.get("risk")) == best
            label = name if i == 0 else ""          # name the book once, on its first row
            out.append(f"  {label:<24}{r['size'] + (' <-' if pick else ''):<12}{r['per_month_pct']:>7}%{r['median_pct']:>7}%"
                       f"{r['dd_median_pct']:>13}%{r['dd_worst5_pct']:>14}%{r['p_dd30']:>8}%"
                       f"  | {r.get('per_month_cut', '-'):>22}%{r.get('p_dd30_cut', '-'):>8}%")
        # borderline: the next size up misses the 5 % line by under a point, so a different
        # random draw could move the arrow up one step. Say so, and plan with the arrow, not above it.
        ids = [r.get("vol", r.get("risk")) for r in rows]
        if best in ids:
            me = rows[ids.index(best)]
            nxt = rows[ids.index(best) + 1] if ids.index(best) + 1 < len(rows) else None
            if me.get("p_dd30_cut", me["p_dd30"]) >= 4 and ids.index(best) > 0:
                out.append(f"  {'':<24}borderline: {me['size']} is within a point of the 5 % line, so "
                           f"{rows[ids.index(best) - 1]['size']} is the cautious choice.")
            elif nxt is not None and nxt.get("p_dd30_cut", nxt["p_dd30"]) < 6:
                out.append(f"  {'':<24}borderline: {nxt['size']} misses the 5 % line by under a point; "
                           f"still plan with the arrow.")
        peak = max(rows, key=lambda r: r["median_pct"])
        if peak is not rows[-1]:
            out.append(f"  {'':<24}most money in a typical year at {peak['size']}; past that, more size makes LESS "
                       f"(big swings eat the gains) and only adds drop.")
    out.append("  <- = largest size where the chance of a 30 % drop stays under 5 % even if the edge is half as good.")
    out.append("  The drop grows with size every time; the extra return only comes if the edge is as good as the backtest.")
    return out


def lines(name, rows, best, unit="vol"):
    cut = bool(rows) and "median_cut" in rows[0]
    head = f"  {'size':<12}{'median':>8}{'worst 5%':>10}{'best 5%':>9}{'P(-20%)':>9}{'P(-30%)':>9}{'P(-50%)':>9}{'P(ruin)':>9}"
    if cut:
        head += f"  | {'median':>7}{'P(-30%)':>9}  <- if the edge is only {int(100 - rows[0]['haircut'] * 100)} % as good"
    out = [f"{name}: 10,000 fake years (20-day blocks of its real out-of-sample days)", head]
    for s in rows:
        line = (f"  {s['size']:<12}{s['median_pct']:>7}%{s['worst5_pct']:>9}%{s['best5_pct']:>8}%"
                f"{s['p_dd20']:>8}%{s['p_dd30']:>8}%{s['p_dd50']:>8}%{s['p_ruin']:>8}%")
        if cut:
            line += f"  | {s['median_cut']:>6}%{s['p_dd30_cut']:>8}%"
        out.append(line)
    why = "the chance of a 30 % drop stays under 5 %" + (
        f", even if the edge is only {int(100 - rows[0]['haircut'] * 100)} % as good as the backtest" if cut else "")
    if best is None:
        out.append(f"  Suggested: none of these sizes keeps {why.replace('stays under', 'under')}.")
    else:
        top = " (the largest size tested)" if rows and s is rows[-1] and (s.get("vol") == best or s["size"].startswith(f"{best:g} ")) else ""
        what = f"{int(best * 100)} % yearly volatility" if unit == "vol" else f"{best:g} % risk per trade"
        out.append(f"  Suggested: up to {what}{top}: {why}.")
    return out
