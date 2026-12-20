"""
confidence_test.py  -  Do breakouts where more signals agree win more? (analysis only, changes nothing)

Follows strategies/confidence_test_plan.md, written before any result.

    python confidence_test.py      writes results/research/confidence_test.md
"""
import os

import numpy as np
import pandas as pd

import research
from doom import engine

SHUFFLES, SEED = 10000, 5
NAMES = ["RSI above 50", "above 200-day average", "also at 50-day high", "volume above 20-day average",
         "funding below its 30-day median"]


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def trades(P, coin, start):
    c = P["close"][coin].dropna()
    if len(c) < 260:
        return []
    sig = c >= c.rolling(20, min_periods=20).max()
    parts = pd.DataFrame({
        NAMES[0]: rsi(c) > 50,
        NAMES[1]: c > c.rolling(200, min_periods=200).mean(),
        NAMES[2]: c >= c.rolling(50, min_periods=50).max(),
        NAMES[3]: P["volume"][coin].reindex(c.index) > P["volume"][coin].reindex(c.index).rolling(20, min_periods=20).mean(),
    })
    f = P["funding_real"][coin].reindex(c.index)
    parts[NAMES[4]] = (f < f.rolling(30, min_periods=15).median()).fillna(False)
    out, i, idx = [], 1, c.index
    while i < len(idx):
        if sig.iloc[i] and not sig.iloc[i - 1] and idx[i] >= start:
            j = i + 1
            while j < len(idx) and sig.iloc[j]:
                j += 1
            if j >= len(idx):
                break                                   # still open: no outcome yet
            row = parts.iloc[i]
            out.append({"coin": coin, "date": idx[i], "ret": c.iloc[j] / c.iloc[i] - 1, "days": j - i,
                        "score": int(row.sum()), **{k: bool(row[k]) for k in NAMES}})
            i = j
        i += 1
    return out


def spearman(x, y):
    return pd.Series(x).rank().corr(pd.Series(y).rank())


def luck(df, within_month=False):
    """Spearman of score vs result, and the share of random shuffles of the scores that do as well."""
    rng = np.random.default_rng(SEED)
    sr = pd.Series(df["score"].values).rank().values          # shuffling ranks = ranks of shuffled scores
    rr = pd.Series(df["ret"].values).rank().values
    rr = (rr - rr.mean()) / rr.std()
    def corr(a):
        return float(np.mean((a - a.mean()) / a.std() * rr))
    obs = corr(sr)
    groups = df["date"].dt.to_period("M").astype(str).values
    masks = [groups == g for g in np.unique(groups)] if within_month else None
    hits = 0
    for _ in range(SHUFFLES):
        if within_month:
            t = sr.copy()
            for m in masks:
                t[m] = rng.permutation(sr[m])
        else:
            t = rng.permutation(sr)
        hits += corr(t) >= obs - 1e-12
    return obs, (hits + 1) / (SHUFFLES + 1)


def summary(df):
    hi, lo = df[df.score >= 4], df[df.score <= 2]
    return {"n": len(df), "hi_n": len(hi), "lo_n": len(lo),
            "hi_avg": hi.ret.mean() * 100 if len(hi) else float("nan"),
            "lo_avg": lo.ret.mean() * 100 if len(lo) else float("nan"),
            "hi_win": (hi.ret > 0).mean() * 100 if len(hi) else float("nan"),
            "lo_win": (lo.ret > 0).mean() * 100 if len(lo) else float("nan")}


def main():
    P = research.research_panel(engine.COINS)
    start = P["close"].index[0] + pd.Timedelta(days=research.WARMUP_DAYS)
    allt = pd.DataFrame([t for c in P["close"].columns for t in trades(P, c, start)])
    btc = allt[allt.coin == "BTC"]
    out = ["# Confidence test: do breakouts where more signals agree win more?", "",
           f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC, plan in strategies/confidence_test_plan.md "
           f"(written first). History {start:%Y-%m-%d} to {P['close'].index[-1]:%Y-%m-%d}, research prices.", ""]
    verdict_parts = []
    for label, df in (("All 20 coins (main test)", allt), ("BTC only (the live bot's coin)", btc)):
        rho, p = luck(df)
        rho_m, p_m = luck(df, within_month=True)
        s = summary(df)
        verdict_parts.append((rho, p))
        out += [f"## {label}", "",
                f"- Trades: {s['n']}. Score 4-5: {s['hi_n']} trades, average {s['hi_avg']:+.2f} %, "
                f"{s['hi_win']:.0f} % won. Score 0-2: {s['lo_n']} trades, average {s['lo_avg']:+.2f} %, "
                f"{s['lo_win']:.0f} % won.",
                f"- Score vs result (Spearman): {rho:+.3f}, luck p = {p:.3f}. Shuffled inside each month: "
                f"{rho_m:+.3f}, p = {p_m:.3f}.", "",
                "| Score | Trades | Average result | Won |", "|---|---|---|---|"]
        for k in range(6):
            g = df[df.score == k]
            if len(g):
                out.append(f"| {k} | {len(g)} | {g.ret.mean() * 100:+.2f} % | {(g.ret > 0).mean() * 100:.0f} % |")
        out.append("")
    corr = allt[NAMES].astype(float).corr()
    out += ["## How much the five points move together (all coins)", "",
            "| | " + " | ".join(f"{i + 1}" for i in range(5)) + " |", "|---" * 6 + "|"]
    for i, n in enumerate(NAMES):
        out.append(f"| {i + 1}. {n} | " + " | ".join(f"{corr.iloc[i, j]:.2f}" for j in range(5)) + " |")
    out += ["", "Each point on its own (all coins): average result with the point vs without it.", ""]
    for n in NAMES:
        a, b = allt[allt[n]].ret.mean() * 100, allt[~allt[n]].ret.mean() * 100
        out.append(f"- {n}: {a:+.2f} % with ({int(allt[n].sum())} trades) vs {b:+.2f} % without")
    passed = verdict_parts[0][1] < 0.05 and verdict_parts[1][0] > 0
    out += ["", "## Verdict", "",
            ("- PASS on step 1: go to step 2." if passed else
             "- **NO EDGE.** High-score breakouts did not win clearly more than low-score ones "
             "(plan: p < 0.05 on all coins and a positive link on BTC). Step 2 (2x/3x/4x by score) is not run.")]
    text = "\n".join(out) + "\n"
    os.makedirs(research.OUT, exist_ok=True)
    with open(os.path.join(research.OUT, "confidence_test.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)
    return passed


if __name__ == "__main__":
    main()
