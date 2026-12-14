"""
scalp.py  -  Doom Bot 1.3 research: fast trades (minutes, not hours) with
LIMIT orders, the one thing Lighter's zero fees make possible.

On most exchanges a limit order (maker) costs a fee on every trade, and
trades that only aim for a few basis points die on fees. Lighter's
Standard account charges 0. So the question is simple: are there 1-minute
rules that still make money after everything ELSE that costs money?

The simulator is deliberately strict, because limit-order backtests are
the easiest backtests to fool yourself with:

  1. A limit order fills only if the price trades THROUGH it by
     THROUGH_BPS (default 1 bp), not if it merely touches it. Touching
     means other people's orders at that price may have filled first.
  2. Being filled is bad news on average (adverse selection: you get
     filled exactly when the price is running against you). Every fill
     is charged an extra ADVERSE_BPS on top of the price.
  3. Cancelling takes 300 ms on Lighter. An order we cancel at the end of
     its life can still fill if the next minute opens through it.
  4. Stops and time exits are MARKET (taker) orders: they pay the half
     spread, slippage and LATENCY_BPS for the 300 ms delay, and a stop
     that gaps fills at the worse open price.
  5. Inside one minute we don't know the order of highs and lows. If a
     stop and a target are both touched in the same minute, we assume
     the stop came first. In the minute we got filled, only the stop
     is checked.
  6. Funding is always charged against us, whichever side we are on.

It never places orders and needs no API key.
"""
import math

import numpy as np
import pandas as pd

import config

# ---- cost model (bps = 0.01 %) ----
THROUGH_BPS = 1.0       # limit fills only if price trades this far beyond it
ADVERSE_BPS = 1.0       # extra cost on every limit fill (adverse selection)
LATENCY_BPS = 1.0       # extra cost on every market exit (300 ms delay)
TOUCH_FILLS = False     # True only for the optimistic upper bound: a touch fills our limit
FUNDING_PER_HOUR = 0.0001 / 8   # 0.01 % per 8 h, always paid
ORDER_LIFE = 5          # minutes a limit order waits before we cancel it
RISK_PCT = 1.0          # % of the account lost if a stop is hit
MAX_LEVERAGE = 5.0
MIN_TRADES = 50         # training settings with fewer trades are ignored

# ---- the rules, fixed in advance (16 + 16 = 32 settings) ----
GRIDS = {
    "scalp_reversion": [dict(window=w, k=k, offset_bps=o, stop_atr=s, hold=30)
                        for w in (30, 120) for k in (2.0, 3.0) for o in (2.0, 6.0) for s in (2.0, 4.0)],
    "scalp_momentum": [dict(lookback=n, offset_bps=o, tp_atr=t, stop_atr=s, hold=60)
                       for n in (60, 240) for o in (2.0, 6.0) for t in (2.0, 4.0) for s in (2.0, 4.0)],
}
SETTINGS_COUNT = sum(len(g) for g in GRIDS.values())


# ---------------------------------------------------------------
# Signals: for every minute, which side to bid/offer, at what limit,
# with what target and stop. Decided at the minute's close only.
# ---------------------------------------------------------------
def prepare(df):
    """1-minute candles (time, open, high, low, close) as numpy arrays plus ATR."""
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    prev = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))
    atr = pd.Series(tr).rolling(60).mean().to_numpy()
    t = df["time"].to_numpy("datetime64[ns]").astype(np.int64)
    return {"t": t, "o": o, "h": h, "l": l, "c": c, "atr": atr, "close_s": df["close"].reset_index(drop=True)}


def scalp_reversion(m, window, k, offset_bps, stop_atr, hold):
    """Price stretched k standard deviations from its average: bid below (or offer
    above) the price, aim back at the average, stop at stop_atr ATRs."""
    c, atr = m["c"], m["atr"]
    mean = m["close_s"].rolling(window).mean().to_numpy()
    sd = m["close_s"].rolling(window).std().to_numpy()
    z = (c - mean) / sd
    side = np.where(z < -k, 1, np.where(z > k, -1, 0))
    limit = c * (1 - side * offset_bps / 1e4)
    tp = mean
    stop = limit - side * stop_atr * atr
    ok = np.isfinite(z) & np.isfinite(atr) & (side * (tp - limit) > 0)
    return np.where(ok, side, 0), limit, tp, stop


def scalp_momentum(m, lookback, offset_bps, tp_atr, stop_atr, hold):
    """New lookback-minute high (low): bid just below the price to join the move
    on a small dip; target tp_atr ATRs, stop stop_atr ATRs."""
    c, atr = m["c"], m["atr"]
    hi = pd.Series(m["h"]).rolling(lookback).max().shift(1).to_numpy()
    lo = pd.Series(m["l"]).rolling(lookback).min().shift(1).to_numpy()
    side = np.where(c > hi, 1, np.where(c < lo, -1, 0))
    limit = c * (1 - side * offset_bps / 1e4)
    tp = limit + side * tp_atr * atr
    stop = limit - side * stop_atr * atr
    ok = np.isfinite(hi) & np.isfinite(lo) & np.isfinite(atr) & (atr > 0)
    return np.where(ok, side, 0), limit, tp, stop


RULES = {"scalp_reversion": scalp_reversion, "scalp_momentum": scalp_momentum}


# ---------------------------------------------------------------
# The fill simulator
# ---------------------------------------------------------------
def simulate(m, side, limit, tp, stop, hold, cost_mult=1.0, order_life=ORDER_LIFE):
    """
    Walk through the signals one at a time (one position at a time).
    Returns a DataFrame of trades; 'r' is the trade's return on the account.
    """
    t, o, h, l, c = m["t"], m["o"], m["h"], m["l"], m["c"]
    n = len(c)
    thr = THROUGH_BPS / 1e4

    def below(x, level):                       # did the price trade down through our buy?
        return x <= level if TOUCH_FILLS else x < level * (1 - thr)

    def above(x, level):                       # did the price trade up through our sell?
        return x >= level if TOUCH_FILLS else x > level * (1 + thr)
    adverse = ADVERSE_BPS * cost_mult / 1e4
    taker = (config.HALF_SPREAD_BPS + config.SLIPPAGE_BPS + LATENCY_BPS) * cost_mult / 1e4
    fund_h = FUNDING_PER_HOUR * cost_mult
    idx = np.flatnonzero(side)
    rows = []
    orders = 0
    free = 0
    while True:
        p = int(np.searchsorted(idx, free, side="left"))
        if p >= len(idx):
            break
        i = int(idx[p])
        if i + 2 >= n:
            break
        s, L, T, S = int(side[i]), limit[i], tp[i], stop[i]
        orders += 1
        # 1) does the limit order fill? (trade-through only)
        last = min(i + order_life, n - 1)
        if s == 1:
            hit = below(l[i + 1:last + 1], L)
        else:
            hit = above(h[i + 1:last + 1], L)
        if hit.any():
            j = i + 1 + int(np.argmax(hit))
        else:
            k = last + 1                       # the cancel takes 300 ms:
            if k < n and ((s == 1 and below(o[k], L)) or (s == -1 and above(o[k], L))):
                j = k                          # the next minute opened through us
            else:
                free = last + 1
                continue
        entry = L * (1 + s * adverse)          # filled at our price, minus adverse selection
        # 2) exits: stop (market), target (limit, trade-through), or time (market)
        end = min(j + hold, n - 1)
        lo_seg, hi_seg = l[j:end + 1], h[j:end + 1]
        if s == 1:
            stop_hit = lo_seg <= S
            tp_hit = above(hi_seg, T)
        else:
            stop_hit = hi_seg >= S
            tp_hit = below(lo_seg, T)
        tp_hit[0] = False                      # fill minute: we don't know the order of events
        ks = int(np.argmax(stop_hit)) if stop_hit.any() else None
        kt = int(np.argmax(tp_hit)) if tp_hit.any() else None
        if ks is not None and (kt is None or ks <= kt):
            k = j + ks
            px = S
            if ks > 0 and ((s == 1 and o[k] < S) or (s == -1 and o[k] > S)):
                px = o[k]                      # gapped through the stop
            raw, exit_px, reason = px, px * (1 - s * taker), "stop_loss"
        elif kt is not None:
            k = j + kt
            raw, exit_px, reason = T, T, "take_profit"   # our limit, no extra cost
        else:
            k = end
            raw, exit_px, reason = c[k], c[k] * (1 - s * taker), "time"
        # 3) size: risk RISK_PCT between entry and stop, capped
        dist = abs(L - S) / L
        lev = min(MAX_LEVERAGE, (RISK_PCT / 100) / dist) if dist > 0 else MAX_LEVERAGE
        move = s * (exit_px / entry - 1)
        hours = (t[k] - t[j]) / 3.6e12
        worst = (lo_seg[:k - j + 1].min() / entry - 1) if s == 1 else -(hi_seg[:k - j + 1].max() / entry - 1)
        if 1 + lev * worst <= config.MAINTENANCE_MARGIN * lev:
            r, reason = -1.0, "liquidated"
        else:
            r = lev * move - lev * fund_h * max(hours, 1 / 60)
        gross = lev * s * (raw / L - 1)          # before every cost: shows the rule itself
        # the same two numbers per unit of position (notional), without leverage
        pos_net = (r / lev) if lev > 0 else 0.0
        pos_gross = s * (raw / L - 1)
        rows.append((t[j], t[k], s, lev, r, reason, L, exit_px, gross, pos_net, pos_gross))
        free = k + 1
    tr = pd.DataFrame(rows, columns=["entry_ns", "exit_ns", "side", "leverage", "r", "reason",
                                     "entry_price", "exit_price", "gross_r", "pos_r", "pos_gross_r"])
    tr.attrs["orders"] = orders
    return tr


def run_rule(m, rule, params, cost_mult=1.0):
    side, limit, tp, stop = RULES[rule](m, **params)
    return simulate(m, side, limit, tp, stop, params["hold"], cost_mult)


# ---------------------------------------------------------------
# Equity and walk-forward (same windows and gate as every other strategy)
# ---------------------------------------------------------------
def equity_curve(trades, start_ns, end_ns, start_value=1.0):
    """Hourly account value from compounded trade returns (booked at exit)."""
    grid = pd.date_range(pd.Timestamp(start_ns, tz="UTC").ceil("h"),
                         pd.Timestamp(end_ns, tz="UTC").floor("h"), freq="1h")
    if len(grid) < 2:
        return pd.Series(dtype=float)
    if len(trades):
        vals = start_value * np.cumprod(1 + trades["r"].to_numpy())
        s = pd.Series(vals, index=pd.to_datetime(trades["exit_ns"].to_numpy(), utc=True))
        s = s[~s.index.duplicated(keep="last")]
        eq = s.reindex(s.index.union(grid)).ffill().reindex(grid).fillna(start_value)
    else:
        eq = pd.Series(start_value, index=grid)
    return eq.clip(lower=0)


def _sharpe(eq):
    r = eq.pct_change().dropna()
    return float(r.mean() / r.std() * math.sqrt(365 * 24)) if len(r) > 2 and r.std() > 0 else -9.0


def _between(tr, a_ns, b_ns):
    return tr[(tr["entry_ns"] >= a_ns) & (tr["entry_ns"] < b_ns)]


def walk_forward(m, rule, windows_ns, cost_mult=1.0, chosen=None, cache=None):
    """
    windows_ns: list of (train_start, train_end, test_end) in ns.
    Picks the best training-year setting per window (or reuses `chosen`), trades
    it on the next 90 days. Returns equity (hourly), trades, picks, window returns.
    """
    cache = {} if cache is None else cache
    grid = GRIDS[rule]

    def trades_for(gi):
        key = (gi, cost_mult)
        if key not in cache:
            cache[key] = run_rule(m, rule, grid[gi], cost_mult)
        return cache[key]

    picks, parts, test_trades, win_ret = [], [], [], []
    value = config.START_EQUITY
    for w, (a, b, c) in enumerate(windows_ns):
        if chosen is not None:
            best = chosen[w]
        else:
            best, best_s = None, -1e9
            for gi in range(len(grid)):
                tr = _between(trades_for(gi), a, b)
                if len(tr) < MIN_TRADES:
                    continue
                s = _sharpe(equity_curve(tr, a, b))
                if s > best_s:
                    best, best_s = gi, s
        picks.append(best)
        tr = _between(trades_for(best), b, c) if best is not None else _between(trades_for(0), 0, 0)
        eq = equity_curve(tr, b, c, value)
        if len(eq):
            win_ret.append(round((eq.iloc[-1] / value - 1) * 100, 2))
            value = float(eq.iloc[-1])
            parts.append(eq)
        test_trades.append(tr)
        if value <= 0:
            break
    equity = pd.concat(parts)
    equity = equity[~equity.index.duplicated()]
    trades = pd.concat(test_trades, ignore_index=True)
    return {"equity": equity, "trades": trades, "picks": picks, "windows": win_ret,
            "orders": sum(cache[(p, cost_mult)].attrs.get("orders", 0) for p in set(picks) if p is not None)}


def trade_table(trades, value_start=None):
    """Turn returns into the columns backtester.stats() reads."""
    t = trades.copy()
    t["pnl"] = t["r"]
    t["spread_cost"] = 0.0
    t["fees"] = 0.0
    t["funding"] = 0.0
    return t
