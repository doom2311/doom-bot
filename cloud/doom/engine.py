"""
engine.py  -  the money maths, copied from the laptop bot (Doom Bot 2.0, portfolio_lab.py
and panel.py). Logic is unchanged; only the coin names are bare ("BTC", not "BTCUSDT").

How a book works:
  1. A strategy turns the daily panel into target weights: for each day and coin, how much
     of the account to hold (+0.1 = long 10 %, -0.1 = short 10 %). Weights are decided at
     the END of a day and held during the NEXT day, so a rule never sees the day it trades.
  2. run() turns weights into daily profit: price move, minus funding a long pays (a short
     receives it), minus spread + slippage on every change. The book is scaled so its ups
     and downs are about `target_vol` a year, using only past days.
  3. Hard limits: total (gross) leverage never above 30x; each coin uses at most Lighter's
     own max leverage, and all margin together at most 90 % of the account. No minimum
     leverage (the 5x minimum was dropped on Dec 13 2026).
"""
import math

import numpy as np
import pandas as pd

DAY = 365
MAX_GROSS = 30.0                        # never more than 30x in total
TARGET_VOL = 0.20

LIGHTER_MAX_LEV = {"BTC": 50, "ETH": 50, "SOL": 25, "XRP": 20, "BNB": 20, "HYPE": 20,
                   "DOGE": 15, "NEAR": 15, "UNI": 15, "ARB": 15, "OP": 15,
                   "LINK": 10, "AVAX": 10, "DOT": 10, "SUI": 10, "ADA": 10, "LTC": 10, "AAVE": 10}
MARGIN_USE = 0.9

# Same 20 coins as the laptop research (Binance perps that existed by 2021).
COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT", "LTC", "TRX",
         "BCH", "ATOM", "NEAR", "UNI", "ETC", "FIL", "AAVE", "XLM"]
MAJORS = {"BTC", "ETH"}
MIDS = {"SOL", "BNB", "XRP", "DOGE", "LINK", "AVAX", "LTC", "ADA"}


def cost_per_side(coin):
    """Spread + slippage for one trade of this coin, as a fraction (0.00015 = 0.015 %).
    Lighter charges 0 fees on Standard accounts; this is the cost of crossing the spread."""
    if coin in MAJORS:
        return 0.00015
    if coin in MIDS:
        return 0.0004
    return 0.0008


def max_lev(coin):
    return LIGHTER_MAX_LEV.get(coin, 5)


def costs_for(columns):
    return pd.Series({c: cost_per_side(c) for c in columns})


def run(weights, P, per_year=DAY, target_vol=TARGET_VOL, cost_mult=1.0, max_gross=MAX_GROSS,
        span=None, warmup=None):
    """Profit of holding `weights` (decided at the end of each row) during the next row.
    Returns a dict: pnl (per row), equity, gross (leverage used), wiped, weights (sized)."""
    ret = P["ret"]
    w = weights.reindex(index=ret.index, columns=ret.columns).fillna(0.0)
    w = w.where(ret.notna(), 0.0)
    r = ret.fillna(0.0)
    f = P["funding"].reindex_like(ret).fillna(0.0)
    held = w.shift(1).fillna(0.0)
    raw = (held * r).sum(axis=1) - (held * f).sum(axis=1)

    span = span or 60
    warmup = warmup or 30
    active = held.abs().sum(axis=1) > 0
    vol = raw.where(active).ewm(span=span, min_periods=warmup).std().ffill().shift(1) * math.sqrt(per_year)
    gross_unit = w.abs().sum(axis=1).replace(0, np.nan)
    if target_vol is None:
        scale = pd.Series(1.0, index=w.index).clip(upper=(max_gross / gross_unit).fillna(1.0))
    else:
        scale = (target_vol / vol).replace([np.inf, -np.inf], np.nan)
        scale = scale.clip(upper=max_gross / gross_unit).fillna(0.0)
    W = w.mul(scale, axis=0)
    lev = pd.Series({c: max_lev(c) for c in W.columns})
    margin = W.abs().div(lev, axis=1).sum(axis=1)
    W = W.mul((MARGIN_USE / margin.replace(0, np.nan)).clip(upper=1.0).fillna(1.0), axis=0)
    Wh = W.shift(1).fillna(0.0)

    c = costs_for(W.columns) * cost_mult
    trade_cost = ((W - W.shift(1)).abs().fillna(W.abs()) * c).sum(axis=1).shift(1).fillna(0.0)
    pnl = (Wh * r).sum(axis=1) - (Wh * f).sum(axis=1) - trade_cost

    wiped = False
    if "low_move" in P and "high_move" in P:
        lo = P["low_move"].reindex_like(ret).fillna(0.0)
        hi = P["high_move"].reindex_like(ret).fillna(0.0)
        worst = (Wh.clip(lower=0) * lo).sum(axis=1) - (Wh.clip(upper=0) * hi).sum(axis=1)
        dead = worst <= -0.9
        if dead.any():
            first = dead.idxmax()
            pnl.loc[first] = -1.0
            pnl.loc[pnl.index > first] = 0.0
            wiped = True
    pnl = pnl.clip(lower=-1.0)
    equity = (1 + pnl).cumprod()
    return {"pnl": pnl, "equity": equity, "gross": W.abs().sum(axis=1), "wiped": wiped, "weights": W,
            "trade_cost": trade_cost}


def second_engine(W, P, cost_mult=1.0):
    """An independent day-by-day account for the same sized weights W (bug check)."""
    r = P["ret"].reindex_like(W).fillna(0.0).values
    f = P["funding"].reindex_like(W).fillna(0.0).values
    c = costs_for(W.columns).values * cost_mult
    w = W.values
    E, pos, out = 1.0, np.zeros(w.shape[1]), []
    for t in range(len(w)):
        start = E
        E += float((pos * r[t]).sum() - (pos * f[t]).sum())
        pos = pos * (1 + r[t])
        target = w[t] * E
        E -= float((np.abs(target - pos) * c).sum())
        pos = target
        out.append(E / start - 1 if start > 0 else -1.0)
        if E <= 0:
            out += [0.0] * (len(w) - t - 1)
            break
    return pd.Series(out, index=W.index)


def stats(pnl, per_year=DAY):
    pnl = pnl.dropna()
    if len(pnl) < 2 or pnl.std() == 0:
        return {"sharpe": None, "total_pct": 0.0, "max_dd_pct": 0.0, "days": len(pnl)}
    eq = (1 + pnl).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    return {"sharpe": round(float(pnl.mean() / pnl.std() * math.sqrt(per_year)), 2),
            "total_pct": round(float(eq.iloc[-1] - 1) * 100, 2),
            "max_dd_pct": round(float(dd) * 100, 2), "days": len(pnl)}


# ---------------------------------------------------------------
# Strategies (unchanged from portfolio_lab.py)
# ---------------------------------------------------------------
def _listed(P, min_rows):
    return P["close"].notna() & P["close"].shift(min_rows).notna()


def _every(w, k):
    if k <= 1:
        return w
    keep = pd.Series(np.arange(len(w)) % k == 0, index=w.index)
    return w.where(keep, np.nan).ffill().fillna(0.0)


def max_breakout(P, lookback, variant):
    """Buy a coin when it closes at its highest close of the last `lookback` days, hold a day,
    check again (Quantpedia). Sized by 1/volatility; more coins at highs = bigger book."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    lo = close.rolling(lookback, min_periods=lookback).min()
    sig = (close >= hi).astype(float)
    if variant == "max_min":
        sig = sig + (close <= lo).astype(float)
    vol = P["ret"].rolling(30, min_periods=20).std()
    raw = (sig.clip(upper=1) / vol).where(_listed(P, lookback))
    n = P["close"].notna().sum(axis=1).replace(0, np.nan)
    return (raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0)
            .mul(sig.clip(upper=1).sum(axis=1) / n, axis=0)).fillna(0.0)


def tsmom_28_5(P, offset=0):
    """Long a coin when its 28-day return is positive, checked every 5 days, sized by
    1 / its 30-day volatility. Long only."""
    close = P["close"]
    up = (close / close.shift(28) - 1 > 0).astype(float)
    inv = 1 / P["ret"].rolling(30, min_periods=20).std()
    ok = _listed(P, 28) & inv.notna()
    base = inv.where(ok)
    w = (up * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if offset:
        return _every(w.iloc[offset:], 5).reindex(w.index).fillna(0.0)
    return _every(w, 5)


def tsmom_28_5_sliced(P):
    """tsmom_28_5 in 5 slices, each checked on a different day of the 5 (less check-day luck)."""
    return sum(tsmom_28_5(P, offset=k) for k in range(5)) / 5.0


FAMILIES = {"max_breakout": max_breakout, "tsmom_28_5": tsmom_28_5, "tsmom_28_5_sliced": tsmom_28_5_sliced}
