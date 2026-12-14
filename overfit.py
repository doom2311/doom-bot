"""
overfit.py  -  Doom Bot 1.9: two checks for "did we just get lucky by trying many things?"

1. PBO, the Probability of Backtest Overfitting
   (Bailey, Borwein, Lopez de Prado and Zhu, "The Probability of Backtest
   Overfitting", Journal of Computational Finance 2017).
   - Put the daily results of every setting we tried side by side (columns).
   - Cut the days into S equal blocks (S = 16).
   - For every way of choosing half of the blocks (12,870 ways for S = 16):
       pick the setting with the best Sharpe on that half ("in-sample"),
       then see where that same setting ranks on the other half.
   - PBO = how often the in-sample winner lands in the BOTTOM half on the
     other half. 0.0 = picking the best is reliable. 0.5 = a coin flip.

2. Deflated Sharpe Ratio (Bailey and Lopez de Prado, 2014)
   The chance that a strategy's true Sharpe is above zero, after allowing for
   how many settings were tried, how different their Sharpes were, and for
   skew and fat tails in the daily results. 0.95 or more is strong.

Only numpy, pandas and the standard library (no scipy needed).
"""
import itertools
import math

import numpy as np
import pandas as pd

EULER = 0.5772156649


def _norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _norm_ppf(p):
    """Inverse of the normal curve (Acklam's formula, accurate to about 1e-9)."""
    if p <= 0 or p >= 1:
        raise ValueError("p must be between 0 and 1")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    lo, hi = 0.02425, 1 - 0.02425
    if p < lo:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p > hi:
        return -_norm_ppf(1 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


def pbo(trials, blocks=16):
    """trials: DataFrame, one column per setting, one row per day (daily profit).
    Returns a dict: pbo (0..1), splits (how many were tried), median_logit."""
    X = trials.dropna(how="all").fillna(0.0)
    X = X.loc[:, X.std() > 0]
    T, N = X.shape
    if N < 2 or T < blocks * 10:
        return {"pbo": None, "splits": 0, "settings": N, "note": "too few settings or days"}
    edges = np.linspace(0, T, blocks + 1).astype(int)
    v = X.values
    # per block: number of days, sum, and sum of squares, so any half can be scored fast
    cnt = np.array([edges[i + 1] - edges[i] for i in range(blocks)], dtype=float)
    s1 = np.array([v[edges[i]:edges[i + 1]].sum(axis=0) for i in range(blocks)])
    s2 = np.array([(v[edges[i]:edges[i + 1]] ** 2).sum(axis=0) for i in range(blocks)])

    def sharpe(idx):
        n = cnt[list(idx)].sum()
        m = s1[list(idx)].sum(axis=0) / n
        var = s2[list(idx)].sum(axis=0) / n - m ** 2
        return m / np.sqrt(np.maximum(var, 1e-18))

    logits = []
    every = list(range(blocks))
    for half in itertools.combinations(every, blocks // 2):
        other = [i for i in every if i not in half]
        ins, outs = sharpe(half), sharpe(other)
        best = int(np.argmax(ins))
        rank = (outs < outs[best]).sum() + 0.5 * ((outs == outs[best]).sum() - 1) + 1   # 1 = worst
        w = rank / (N + 1)                                    # relative rank, between 0 and 1
        logits.append(math.log(w / (1 - w)))
    logits = np.array(logits)
    return {"pbo": round(float((logits <= 0).mean()), 3), "splits": len(logits),
            "settings": N, "median_logit": round(float(np.median(logits)), 2)}


def deflated_sharpe(pnl, n_trials, sharpe_var):
    """pnl: daily results of ONE strategy (out of sample).
    n_trials: settings tried in all versions (the luck-bar count).
    sharpe_var: variance of the DAILY (not yearly) Sharpe across the settings tried.
    Returns the chance (0..1) that its true Sharpe beats the best-of-n luck level."""
    x = pd.Series(pnl).dropna()
    T = len(x)
    if T < 30 or x.std() == 0:
        return None
    sr = x.mean() / x.std()
    skew = float(((x - x.mean()) ** 3).mean() / x.std(ddof=0) ** 3)
    kurt = float(((x - x.mean()) ** 4).mean() / x.std(ddof=0) ** 4)
    n = max(int(n_trials), 2)
    sr0 = math.sqrt(max(sharpe_var, 0.0)) * ((1 - EULER) * _norm_ppf(1 - 1 / n)
                                              + EULER * _norm_ppf(1 - 1 / (n * math.e)))
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr ** 2
    if denom <= 0:
        return None
    return round(_norm_cdf((sr - sr0) * math.sqrt(T - 1) / math.sqrt(denom)), 3)


def sharpe_variance(trials):
    """Variance of the daily Sharpe across settings (columns of a DataFrame)."""
    X = trials.dropna(how="all").fillna(0.0)
    X = X.loc[:, X.std() > 0]
    if X.shape[1] < 2:
        return 0.0
    return float((X.mean() / X.std()).var())
