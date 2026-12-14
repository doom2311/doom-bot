"""
portfolio_lab.py  -  Doom Bot 1.8: test strategies that hold many coins at once.

How a test works (same honesty rules as every earlier version, plus a holdout):
  1. A strategy turns the panel (panel.py) into target weights: for each day
     (or hour) and coin, how much of the account to hold. +0.1 = long 10 %,
     -0.1 = short 10 %. Weights are decided at the END of a day and held
     during the NEXT day, so a rule can never see the day it trades.
  2. run() turns weights into daily profit: price moves, minus funding a long
     pays (a short receives it), minus spread + slippage on every change.
     The whole book is scaled so its ups and downs are about the same size
     every year ("volatility target", e.g. 20 % a year), using only past days.
     Gross leverage (all positions added up) is never above 30x.
  3. walk_forward(): pick the best setting on 365 days, trade the next 90 days
     with it, move on 90 days. Only the 90-day parts are counted.
  4. The LAST 12 MONTHS are a holdout: no picking ever looks at them. The
     settings picked just before them are frozen and run once on them.

Strategy families (where each idea comes from is in RESEARCH_1_8.md):
  xs_momentum  long the coins that rose most, short the ones that fell most
  ts_momentum  each coin long or short by its own trend, sized by its volatility
  carry        short the coins whose longs pay the most funding, long the cheapest
  reversal     the opposite of yesterday's winners and losers
  pairs        two related coins (ETH vs BTC ...): bet their gap returns to normal
  hours        hour-of-day pattern learned from the past year (hourly)
  flush        after a fast fall with open interest dropping (forced selling), buy (hourly)
  trend_fast   hourly trend
  max_breakout, overnight_max, night_window, mtf_macd, weekday   ideas from Quantpedia's free articles
  funding_extreme  per coin: bet against crowded funding
  lead_lag     the other coins follow a big BTC hour (hourly)
"""
import math

import numpy as np
import pandas as pd

import panel

DAY, HOUR = 365, 365 * 24               # rows per year
MAX_GROSS = 30.0                        # never more than 30x in total
TARGET_VOL = 0.20                       # yearly ups and downs the book is scaled to
HOLDOUT_DAYS = 365

# 1.9: Lighter's own maximum leverage per coin (from its contract specs, Dec 2026).
# Coins not listed here get 5x, to be safe. Used for the margin check in run().
LIGHTER_MAX_LEV = {"BTC": 50, "ETH": 50, "SOL": 25, "XRP": 20, "BNB": 20, "HYPE": 20,
                   "DOGE": 15, "NEAR": 15, "UNI": 15, "ARB": 15, "OP": 15,
                   "LINK": 10, "AVAX": 10, "DOT": 10, "SUI": 10, "ADA": 10, "LTC": 10, "AAVE": 10}
MARGIN_USE = 0.9      # never use more than 90 % of the account as margin


def max_lev(coin):
    return LIGHTER_MAX_LEV.get(coin.replace("USDT", ""), 5)


# ---------------------------------------------------------------
# 1. Weights -> profit
# ---------------------------------------------------------------
def costs_for(columns):
    return pd.Series({c: panel.cost_per_side(c) for c in columns})


def second_engine(W, P, cost_mult=1.0):
    """1.9: a second, independent way to compute the same book's daily results.
    run() works on whole tables at once. This one keeps a plain account day by day: dollar
    positions drift with price, get rebalanced to the weights W at each close, pay costs on the
    dollars actually traded and funding on what is held. If the two disagree, one has a bug
    (a 2026 study found 7 hidden bugs across 5 popular backtest engines, arXiv 2603.20319)."""
    r = P["ret"].reindex_like(W).fillna(0.0).values
    f = P["funding"].reindex_like(W).fillna(0.0).values
    c = costs_for(W.columns).values * cost_mult
    w = W.values
    E, pos, out = 1.0, np.zeros(w.shape[1]), []
    for t in range(len(w)):
        start = E
        E += float((pos * r[t]).sum() - (pos * f[t]).sum())    # profit of yesterday's positions
        pos = pos * (1 + r[t])                                 # positions drift with price
        target = w[t] * E                                      # rebalance at the close
        E -= float((np.abs(target - pos) * c).sum())           # cost on dollars traded
        pos = target
        out.append(E / start - 1 if start > 0 else -1.0)
        if E <= 0:
            out += [0.0] * (len(w) - t - 1)
            break
    return pd.Series(out, index=W.index)


def run(weights, P, per_year=DAY, target_vol=TARGET_VOL, cost_mult=1.0, max_gross=MAX_GROSS,
        span=None, warmup=None):
    """
    Profit of holding `weights` (decided at the end of each row) during the next row.
    Returns a dict: pnl (per row), equity, gross (leverage used), wiped (True/False).
    """
    ret = P["ret"]
    w = weights.reindex(index=ret.index, columns=ret.columns).fillna(0.0)
    w = w.where(ret.notna(), 0.0)                       # no position in a coin that isn't trading
    r = ret.fillna(0.0)
    f = P["funding"].reindex_like(ret).fillna(0.0)
    held = w.shift(1).fillna(0.0)
    raw = (held * r).sum(axis=1) - (held * f).sum(axis=1)   # unscaled book, before costs

    # volatility target: scale = target / recent volatility (only past rows)
    span = span or (60 if per_year == DAY else 24 * 30)
    warmup = warmup or (30 if per_year == DAY else 24 * 10)
    # Measured only on rows where the book held something, so a strategy that is often
    # flat (pairs, hours, flush) isn't blown up to huge size after a quiet spell.
    active = held.abs().sum(axis=1) > 0
    vol = raw.where(active).ewm(span=span, min_periods=warmup).std().ffill().shift(1) * math.sqrt(per_year)
    gross_unit = w.abs().sum(axis=1).replace(0, np.nan)
    if target_vol is None:                              # no volatility target: weights are the leverage itself
        scale = pd.Series(1.0, index=w.index).clip(upper=(max_gross / gross_unit).fillna(1.0))
    else:
        scale = (target_vol / vol).replace([np.inf, -np.inf], np.nan)
        scale = scale.clip(upper=max_gross / gross_unit).fillna(0.0)
    W = w.mul(scale, axis=0)
    # 1.9: each coin can only use Lighter's maximum leverage for it. Margin needed for a
    # position = its size / that coin's max leverage. If all of them together would need
    # more than 90 % of the account, the whole book is shrunk to fit.
    lev = pd.Series({c: max_lev(c) for c in W.columns})
    margin = W.abs().div(lev, axis=1).sum(axis=1)
    W = W.mul((MARGIN_USE / margin.replace(0, np.nan)).clip(upper=1.0).fillna(1.0), axis=0)
    Wh = W.shift(1).fillna(0.0)

    c = costs_for(W.columns) * cost_mult * P.get("cost_scale", 1.0)   # 2.0 for a hedged book (two legs)
    trade_cost = ((W - W.shift(1)).abs().fillna(W.abs()) * c).sum(axis=1).shift(1).fillna(0.0)
    pnl = (Wh * r).sum(axis=1) - (Wh * f).sum(axis=1) - trade_cost

    # liquidation: if the worst moves inside the row could take everything, the account is gone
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
    return {"pnl": pnl, "equity": equity, "gross": W.abs().sum(axis=1), "wiped": wiped, "weights": W}


def stats(pnl, per_year=DAY, gross=None):
    pnl = pnl.dropna()
    if len(pnl) < 2 or pnl.std() == 0:
        return {"sharpe": 0.0, "total": 0.0, "max_dd": 0.0, "per_month": 0.0, "days": len(pnl), "avg_gross": 0.0}
    eq = (1 + pnl).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    years = len(pnl) / per_year
    months = years * 12
    total = eq.iloc[-1] - 1
    per_month = (eq.iloc[-1] ** (1 / months) - 1) if eq.iloc[-1] > 0 else -1.0
    return {"sharpe": round(float(pnl.mean() / pnl.std() * math.sqrt(per_year)), 2),
            "total": round(float(total) * 100, 2), "max_dd": round(float(dd) * 100, 2),
            "per_month": round(float(per_month) * 100, 2), "days": round(years * 365, 1),
            "avg_gross": round(float(gross.loc[pnl.index].mean()), 2) if gross is not None else None}


# ---------------------------------------------------------------
# 2. Strategy families: panel + settings -> target weights
# ---------------------------------------------------------------
def _listed(P, min_rows):
    return P["close"].notna() & P["close"].shift(min_rows).notna()


def _rank_book(score, ok, frac, min_coins=4):
    """Long the top `frac` of coins by score, short the bottom `frac`; each side half the book."""
    s = score.where(ok)
    n = s.notna().sum(axis=1)
    k = (n * frac).round().clip(lower=1)
    rank = s.rank(axis=1, ascending=False)
    longs = rank.le(k, axis=0) & s.notna()
    shorts = rank.gt(n - k, axis=0) & s.notna()
    w = longs.astype(float).div(longs.sum(axis=1).replace(0, np.nan), axis=0) * 0.5 \
        - shorts.astype(float).div(shorts.sum(axis=1).replace(0, np.nan), axis=0) * 0.5
    return w.mul((n >= min_coins).astype(float), axis=0).fillna(0.0)


def _every(w, k):
    """Only change the book every k rows (keep it in between)."""
    if k <= 1:
        return w
    keep = pd.Series(np.arange(len(w)) % k == 0, index=w.index)
    return w.where(keep, np.nan).ffill().fillna(0.0)


def xs_momentum(P, lookback, frac, every):
    score = P["close"] / P["close"].shift(lookback) - 1
    return _every(_rank_book(score, _listed(P, lookback), frac), every)


def ts_momentum(P, lookback, long_only):
    close = P["close"]
    looks = [10, 20, 40, 80, 160] if lookback == "blend" else [lookback]
    sig = sum(np.sign(close / close.shift(L) - 1) for L in looks) / len(looks)
    if long_only:
        sig = sig.clip(lower=0)
    vol = P["ret"].rolling(30, min_periods=20).std()
    raw = (sig / vol).where(_listed(P, max(looks)))
    return raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


def carry(P, lookback, frac, every):
    paid = P["funding"].where(P["ret"].notna()).rolling(lookback, min_periods=max(1, lookback // 2)).mean()
    return _every(_rank_book(-paid, _listed(P, lookback), frac), every)


def reversal(P, lookback, universe):
    score = -(P["close"] / P["close"].shift(lookback) - 1)
    ok = _listed(P, 30)
    if universe == "small":                             # outside the busiest half (by $ volume)
        dv = P["dollar_volume"].rolling(30, min_periods=10).mean()
        ok &= dv.rank(axis=1, ascending=False).gt(dv.notna().sum(axis=1) / 2, axis=0)
    elif universe == "big":
        dv = P["dollar_volume"].rolling(30, min_periods=10).mean()
        ok &= dv.rank(axis=1, ascending=False).le(dv.notna().sum(axis=1) / 2, axis=0)
    return _rank_book(score, ok, 0.33, min_coins=3)


PAIRS = [("ETHUSDT", "BTCUSDT"), ("SOLUSDT", "ETHUSDT"), ("SOLUSDT", "BTCUSDT"), ("BNBUSDT", "BTCUSDT"),
         ("LTCUSDT", "BTCUSDT"), ("BCHUSDT", "BTCUSDT"), ("LINKUSDT", "ETHUSDT"), ("AVAXUSDT", "SOLUSDT")]


def pairs(P, window, entry, pair_list=None):
    """Spread = log(a) - beta*log(b). Enter when it is `entry` standard deviations away, exit at 0."""
    close = P["close"]
    use = [(a, b) for a, b in (pair_list or PAIRS) if a in close and b in close]
    w = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    if not use:
        return w
    for a, b in use:
        la, lb = np.log(close[a]), np.log(close[b])
        cov = la.diff().rolling(window).cov(lb.diff())
        beta = (cov / lb.diff().rolling(window).var()).clip(0.2, 3.0)
        spread = la - beta * lb
        z = ((spread - spread.rolling(window).mean()) / spread.rolling(window).std()).values
        bt = beta.values
        pos = np.zeros(len(z))
        p = 0.0
        for t in range(len(z)):
            zt = z[t]
            if np.isnan(zt):
                p = 0.0
            elif p == 0 and zt > entry:
                p = -1.0                                 # spread too high: short a, long b
            elif p == 0 and zt < -entry:
                p = 1.0
            elif p != 0 and (abs(zt) > 4 or (p > 0 and zt >= 0) or (p < 0 and zt <= 0)):
                p = 0.0                                  # back to normal, or broken: out
            pos[t] = p
        bt = np.nan_to_num(bt, nan=1.0)
        size = 1 / (1 + bt)
        w[a] += pos * size
        w[b] -= pos * bt * size
    return w.div(len(use))


def hours(P, k, mode):
    """Hourly. Hold during the k hours of day that rose most over the past year (and short the k worst)."""
    r = P["ret"]
    hour = r.index.hour
    exp = pd.DataFrame(0.0, index=r.index, columns=r.columns)
    for c in r.columns:
        s = r[c]
        by = pd.DataFrame({"r": s.values, "h": hour, "d": r.index.floor("1D")})
        tab = by.pivot_table(index="d", columns="h", values="r")          # day x hour
        past = tab.rolling(365, min_periods=120).mean().shift(1)          # only days before
        rk = past.rank(axis=1, ascending=False)
        want = (rk <= k).astype(float)
        if mode == "longshort":
            want -= (rk > 24 - k).astype(float)
        want = want.where(past.notna(), 0.0)
        flat = want.stack()
        flat.index = [d + pd.Timedelta(hours=int(h)) for d, h in flat.index]
        exp[c] = pd.Series(flat).reindex(r.index).fillna(0.0).values
    w = exp.shift(-1).fillna(0.0)                       # weight set one hour before the hour it covers
    return w / len(r.columns)


def flush(P, sigmas, oi_drop, hold):
    """Hourly. A 4-hour fall of `sigmas` with open interest down `oi_drop` = forced selling: buy.
    The mirror (fast rise with open interest falling = shorts squeezed): sell."""
    if "oi" not in P:
        return None
    lr = np.log(P["close"]).diff(4)
    z = lr / lr.rolling(24 * 30, min_periods=24 * 7).std()
    oich = P["oi"].ffill(limit=2) / P["oi"].ffill(limit=2).shift(4) - 1
    long_ev = (z < -sigmas) & (oich < -oi_drop)
    short_ev = (z > sigmas) & (oich < -oi_drop)
    ev = long_ev.astype(float) - short_ev.astype(float)
    w = ev.replace(0, np.nan).ffill(limit=hold - 1).fillna(0.0)
    return w / len(P["close"].columns)


def trend_fast(P, lookback, long_bias, every=6):
    """Hourly, all coins. Each coin long if it rose over the last `lookback` hours, short if it fell,
    sized by its own volatility, re-decided every 6 hours (idea: AdaptiveTrend, arXiv 2602.11708).
    long_bias: shorts get 30 % of the risk, longs 70 % (crypto drifts up over time)."""
    close = P["close"]
    sig = np.sign(close / close.shift(lookback) - 1)
    if long_bias:
        sig = sig.where(sig > 0, sig * 0.43)              # 0.7 : 0.3 split of risk
    vol = P["ret"].rolling(24 * 7, min_periods=24 * 3).std()
    raw = (sig / vol).where(_listed(P, lookback))
    w = raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    return _every(w, every)


# ---- ideas from Quantpedia's free articles (their tests were before costs; ours are after) ----
def max_breakout(P, lookback, variant):
    """Daily. Quantpedia 'Trend-following and Mean-reversion in Bitcoin' (2022, revisited 2024):
    buy a coin when it closes at its highest close of the last `lookback` days, hold a day, check again.
    variant 'max_min' also buys at the lowest close (their MIN rule, which they found weakened after 2022)."""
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
            .mul(sig.clip(upper=1).sum(axis=1) / n, axis=0)).fillna(0.0)   # more coins at highs = bigger book


def night_window(P, filt):
    """Hourly. Quantpedia 'The Seasonality of Bitcoin': hold from 21:00 to 23:00 UTC every day.
    filt 'highvol': only on days when 30-day volatility is above its 1-year median."""
    r = P["ret"]
    hours = r.index.hour
    on = pd.DataFrame(np.repeat(((hours == 21) | (hours == 22))[:, None], r.shape[1], axis=1),
                      index=r.index, columns=r.columns).astype(float)
    if filt == "highvol":
        dv = r.rolling(24 * 30, min_periods=24 * 20).std()
        med = dv.rolling(24 * 365, min_periods=24 * 180).median()
        on = on.where((dv > med).shift(1).fillna(False), 0.0)
    w = on.shift(-1).fillna(0.0)                         # set one hour early so it is held during 21:00 and 22:00
    return w.where(P["close"].notna(), 0.0) / r.shape[1]


def overnight_max(P, days):
    """Hourly. Quantpedia 'How To Profitably Trade Bitcoin's Overnight Sessions?':
    when a coin is at its 10-day high, hold it outside US stock hours (21:00 to 15:00 UTC;
    the US clock change shifts this by an hour, ignored here). days 'all' or 'mon_wed'
    (only the nights starting Friday, Monday and Tuesday, their best ones)."""
    close = P["close"]
    daily_close = close.resample("1D").last()
    at_max = (daily_close >= daily_close.rolling(10, min_periods=10).max()).shift(1)   # known at midnight
    at_max = at_max.reindex(close.index, method="ffill").fillna(False)
    h = close.index.hour
    night = (h >= 21) | (h < 15)
    if days == "mon_wed":
        start_day = (close.index - pd.Timedelta(hours=21)).dayofweek   # weekday the night started
        night &= np.isin(start_day, [4, 5, 6, 0, 1])                   # Fri night to Mon, Mon, Tue nights
    on = at_max & pd.DataFrame(np.repeat(np.asarray(night)[:, None], close.shape[1], axis=1),
                               index=close.index, columns=close.columns)
    w = on.astype(float).shift(-1).fillna(0.0)
    return w.where(close.notna(), 0.0) / close.shape[1]


def mtf_macd(P, exit_rule):
    """Hourly, long only. Quantpedia 'How to Design a Simple Multi-Timeframe Trend Strategy on Bitcoin' (2025):
    buy when the hourly MACD(12,26,9) crosses up while the daily MACD is above its signal line.
    exit_rule 'cross': sell on the hourly cross down; 'red_bar': sell after the first hourly candle that closes down."""
    close = P["close"]

    def macd_up(c):
        m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
        return m > m.ewm(span=9, adjust=False).mean()
    h_up = macd_up(close)
    d_up = macd_up(close.resample("1D").last()).shift(1).reindex(close.index, method="ffill").fillna(False)
    cross_up = h_up & ~h_up.shift(1, fill_value=False)
    red = close < P["open"]
    pos = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for c in close.columns:
        cu, du, hu, rd = cross_up[c].values, d_up[c].values, h_up[c].values, red[c].values
        p, out = 0.0, np.zeros(len(cu))
        for t in range(len(cu)):
            if p == 0 and cu[t] and du[t]:
                p = 1.0
            elif p == 1 and ((exit_rule == "cross" and not hu[t]) or (exit_rule == "red_bar" and rd[t])):
                p = 0.0
            out[t] = p
        pos[c] = out
    return pos.where(close.notna(), 0.0) / close.shape[1]


# ---- extra ideas with weaker evidence (counted in the luck bar like everything else) ----
def funding_extreme(P, z, lookback):
    """Daily, per coin. Crowded-trade idea (exchange research notes, e.g. Kraken's funding-rate guide;
    anecdotes, no published test): when a coin's 7-day funding is far above its own past (longs crowded),
    short it; far below (shorts crowded), buy it. z = how unusual, in standard deviations."""
    f7 = P["funding"].where(P["ret"].notna()).rolling(7, min_periods=5).mean()
    mu = f7.rolling(lookback, min_periods=lookback // 2).mean()
    sd = f7.rolling(lookback, min_periods=lookback // 2).std()
    score = (f7 - mu) / sd.replace(0, np.nan)
    sig = (score < -z).astype(float) - (score > z).astype(float)
    n = P["close"].notna().sum(axis=1).replace(0, np.nan)
    return sig.where(_listed(P, lookback), 0.0).div(n, axis=0).fillna(0.0)


def lead_lag(P, thresh, hold):
    """Hourly. Does the rest of the market follow a big BTC hour? Papers disagree on who leads
    (Wei et al. 2022, arXiv 2205.00974, find altcoins lead BTC at 4h); we test BTC leading, after costs.
    After a BTC hour beyond `thresh` standard deviations, hold the other coins in BTC's direction for `hold` hours."""
    if "BTCUSDT" not in P["ret"].columns:
        return None
    b = P["ret"]["BTCUSDT"]
    zb = b / b.rolling(24 * 30, min_periods=24 * 7).std()
    ev = (zb > thresh).astype(float) - (zb < -thresh).astype(float)
    sig = ev.replace(0.0, np.nan)
    if hold > 1:
        sig = sig.ffill(limit=hold - 1)                  # keep it for `hold` hours in all
    sig = sig.fillna(0.0)
    others = [c for c in P["ret"].columns if c != "BTCUSDT"]
    w = pd.DataFrame(0.0, index=P["ret"].index, columns=P["ret"].columns)
    for c in others:
        w[c] = sig
    return w.where(P["close"].notna(), 0.0) / max(1, len(others))


def weekday(P, k):
    """Daily. Quantpedia's day-of-the-week effect in crypto: hold each coin on the k weekdays
    that did best for it over the past year (only past days used)."""
    r = P["ret"]
    dow = r.index.dayofweek
    means = {d: r.where(pd.Series(dow == d, index=r.index), axis=0)
                .rolling(365, min_periods=26).mean().shift(1).ffill() for d in range(7)}   # ~52 such days a year
    stack = np.stack([means[d].values for d in range(7)])          # 7 x days x coins
    rank = (-stack).argsort(0).argsort(0)                          # 0 = best weekday so far
    nxt = (dow + 1) % 7                                            # weight set the evening before
    w = np.zeros(r.shape)
    for i, d in enumerate(nxt):
        w[i] = (rank[d, i] < k) & ~np.isnan(stack[d, i])
    w = pd.DataFrame(w, index=r.index, columns=r.columns).where(r.notna(), 0.0)
    return w / r.shape[1]


def hourly_panel(h):
    """Add the in-hour worst moves (for the liquidation check) to an hourly panel."""
    P = dict(h)
    prev = h["close"].shift(1)
    P["high_move"] = h["high"] / prev - 1
    P["low_move"] = h["low"] / prev - 1
    return P


def _grid(**opts):
    import itertools
    keys = list(opts)
    return [dict(zip(keys, v)) for v in itertools.product(*opts.values())]


FAMILIES = {
    # name: (function, settings, "daily" or "hourly", source tag for the report)
    "xs_momentum": (xs_momentum, _grid(lookback=[7, 14, 28], frac=[0.2, 0.33], every=[1, 7]), "daily", "LTW22"),
    "ts_momentum": (ts_momentum, _grid(lookback=[20, 60, 120, "blend"], long_only=[False, True]), "daily", "TREND"),
    "carry": (carry, _grid(lookback=[3, 7, 14], frac=[0.2, 0.33], every=[1, 7]), "daily", "CARRY"),
    "reversal": (reversal, _grid(lookback=[1, 3], universe=["all", "small", "big"]), "daily", "ZAR21"),
    "pairs": (pairs, _grid(window=[30, 90], entry=[1.5, 2.0]), "daily", "PAIRS"),
    "trend_fast": (trend_fast, _grid(lookback=[24, 72, 168], long_bias=[False, True]), "hourly", "ADAPT"),
    "max_breakout": (max_breakout, _grid(lookback=[10, 20, 50], variant=["max", "max_min"]), "daily", "QP-MAX"),
    "night_window": (night_window, _grid(filt=["all", "highvol"]), "hourly", "QP-SEAS"),
    "overnight_max": (overnight_max, _grid(days=["all", "mon_wed"]), "hourly", "QP-NIGHT"),
    "mtf_macd": (mtf_macd, _grid(exit_rule=["cross", "red_bar"]), "hourly", "QP-MACD"),
    "funding_extreme": (funding_extreme, _grid(z=[1.5, 2.5], lookback=[90]), "daily", "FUND-X"),
    "lead_lag": (lead_lag, _grid(thresh=[2.0, 3.0], hold=[1, 4]), "hourly", "LEADLAG"),
    "weekday": (weekday, _grid(k=[2, 4]), "daily", "QP-DOW"),
    "hours": (hours, _grid(k=[2, 4, 8], mode=["long", "longshort"]), "hourly", "SEASON"),
    "flush": (flush, _grid(sigmas=[2.5, 3.5], oi_drop=[0.02, 0.05], hold=[12, 48]), "hourly", "FLUSH"),
}
NEW_SETTINGS = sum(len(g) for _, g, _, _ in FAMILIES.values())


# ---------------------------------------------------------------
# 2b. Doom Bot 1.9 families (pre-registered in RESEARCH_1_9.md, ONE setting each)
# ---------------------------------------------------------------
ZARATTINI_LOOKBACKS = [5, 10, 20, 30, 60, 90, 150, 250, 360]


def _donchian_state(close, L, side):
    """One Donchian trend model for every coin (Zarattini, Pagani and Barbon 2025).
    Long: enter when today's close is above the highest close of the previous L days.
    Exit when the close falls below the trailing stop. The stop starts at the
    midpoint of the highest and lowest close of the last L days and only moves up
    (short: the mirror image). Returns +1 / -1 / 0 for every day and coin."""
    c = close.values
    hi_prev = close.shift(1).rolling(L, min_periods=L).max().values
    lo_prev = close.shift(1).rolling(L, min_periods=L).min().values
    mid = ((close.rolling(L, min_periods=L).max() + close.rolling(L, min_periods=L).min()) / 2).values
    n, m = c.shape
    out = np.zeros((n, m))
    inpos = np.zeros(m, dtype=bool)
    stop = np.full(m, np.nan)
    sgn = 1.0 if side == "long" else -1.0
    for t in range(n):
        ct, hp, lp, md = c[t], hi_prev[t], lo_prev[t], mid[t]
        valid = ~np.isnan(ct)
        inpos &= valid                                       # coin stopped trading: out
        if side == "long":
            exit_now = inpos & (ct < stop)                   # close below yesterday's stop
            inpos &= ~exit_now
            stop = np.where(inpos, np.fmax(stop, md), stop)  # stop only moves up
            enter = ~inpos & valid & (ct > hp)
        else:
            exit_now = inpos & (ct > stop)
            inpos &= ~exit_now
            stop = np.where(inpos, np.fmin(stop, md), stop)  # stop only moves down
            enter = ~inpos & valid & (ct < lp)
        stop = np.where(enter, md, stop)
        inpos |= enter
        out[t] = inpos * sgn
    return pd.DataFrame(out, index=close.index, columns=close.columns)


def trend_ensemble(P, side="long", regime=False):
    """H1/H2/H3. Average of 9 Donchian models per coin, each position sized
    25 % / (yearly volatility of the last 90 days), at most 2x; every coin gets
    an equal share of the account. Meant to run WITHOUT the extra volatility
    target (target_vol=None), like the paper."""
    close = P["close"]
    vol = P["ret"].rolling(90, min_periods=60).std() * math.sqrt(DAY)
    size = (0.25 / vol).clip(upper=2.0)
    states = [_donchian_state(close, L, "long") for L in ZARATTINI_LOOKBACKS]
    if side == "both":
        states = [s + _donchian_state(close, L, "short") for s, L in zip(states, ZARATTINI_LOOKBACKS)]
    sig = sum(states) / len(states)                          # -1 .. +1
    if regime:                                               # longs only while BTC is above its 200-day average
        btc = close["BTCUSDT"] if "BTCUSDT" in close else close.iloc[:, 0]
        up = (btc > btc.rolling(200, min_periods=200).mean())
        sig = sig.clip(upper=0).add(sig.clip(lower=0).mul(up.astype(float), axis=0))
    ok = _listed(P, 90) & vol.notna()
    n = ok.sum(axis=1).replace(0, np.nan)
    return (sig * size).where(ok).div(n, axis=0).fillna(0.0)


def tsmom_28_5(P, offset=0):
    """H5 (per-coin version of the AUT/ACFR paper's rule; the paper's own rule is H5b,
    tsmom_index_28_5): long a coin when its 28-day return is positive, checked
    every 5 days, each sized by 1 / its 30-day volatility. Long only.
    offset (0-4) only shifts which day of the 5 the check happens; the test uses 0.
    The paper found the start day alone moves Sharpe from 1.09 to 1.40, so the
    research also shows all 5 as a robustness check (never used for picking)."""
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
    """tsmom_28_5 split into 5 equal slices, each checked on a different day of the
    5, so one slice changes every day. Same average return; much less luck from
    which day the check happens (Newfound/Quantpedia "The Tranching Dilemma").
    Decided before any real run: if tsmom_28_5 passes, the paper test holds this."""
    return sum(tsmom_28_5(P, offset=k) for k in range(5)) / 5.0

def tsmom_index_28_5(P, offset=0):
    """H5b (AUT/ACFR paper, its own rule): one market index of all coins, each weighted by its
    30-day average dollar volume (our stand-in for market cap, which we don't have; BTC and ETH
    dominate either way). Long the whole index when its 28-day return is in the top third of
    all its past 28-day returns (at least a year of them), checked every 5 days; otherwise cash.
    The paper's data ended in Aug 2023, so every day after that is unseen by its authors."""
    dv = P["dollar_volume"].rolling(30, min_periods=10).mean()
    dv = dv.where(P["ret"].notna() & _listed(P, 28))
    mix = dv.div(dv.sum(axis=1).replace(0, np.nan), axis=0)              # index weights, known at t
    r_idx = (mix.shift(1) * P["ret"]).sum(axis=1, min_count=1).fillna(0.0)
    level = (1 + r_idx).cumprod()
    r28 = level / level.shift(28) - 1
    # share of all 28-day returns so far (today included) that are at or below today's
    pct = r28.expanding(min_periods=365).apply(lambda x: (x <= x[-1]).mean(), raw=True)
    long = (pct > 2.0 / 3.0).astype(float)
    w = mix.mul(long, axis=0).fillna(0.0)
    # offset (0-4) only moves which day of the 5 the check happens; the test uses 0
    return _every(w.iloc[offset:], 5).reindex(w.index).fillna(0.0) if offset else _every(w, 5)


def tsmom_index_28_5_sliced(P):
    """H5b split into 5 slices, one checked on each day of the 5 (same idea as
    tsmom_28_5_sliced). Decided before any real run: if H5b passes, the paper test holds this."""
    return sum(tsmom_index_28_5(P, offset=k) for k in range(5)) / 5.0


def oi_aggressor(P):
    """H6 (K33 Research 2023): open interest up + funding up -> long tomorrow;
    open interest up + funding down -> short; otherwise flat. Only coins with
    open interest history (BTC, ETH, SOL)."""
    if "oi_change" not in P:
        return None
    oi = P["oi_change"]
    if oi.notna().sum().sum() < 200:
        return None
    df = P["funding"].diff()
    sig = ((oi > 0) & (df > 0)).astype(float) - ((oi > 0) & (df < 0)).astype(float)
    inv = 1 / P["ret"].rolling(30, min_periods=20).std()
    ok = oi.notna() & inv.notna()
    base = inv.where(ok)
    return (sig * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


CARVER_PAIRS = [(8, 32, 5.3), (16, 64, 3.75), (32, 128, 2.65), (64, 256, 1.87)]   # fast, slow, forecast scalar


def carver_ewmac(P):
    """H7 (Carver, "Systematic Trading"): blend of 4 moving-average crossovers,
    each turned into a forecast scaled to an average size of 10, averaged,
    times 1.1, capped at +-20. Position = forecast / 10 / volatility, long and
    short. A coin's position only changes when it moves by more than 10 % of
    its normal size (the buffer saves costs)."""
    close = P["close"]
    pvol = (close * P["ret"]).ewm(span=36, min_periods=20).std()     # daily price moves, in price units
    fc = sum((close.ewm(span=f, min_periods=s).mean() - close.ewm(span=s, min_periods=s).mean()) / pvol * k
             for f, s, k in CARVER_PAIRS) / len(CARVER_PAIRS)
    fc = (fc * 1.1).clip(-20, 20)
    rvol = P["ret"].ewm(span=36, min_periods=20).std()
    ok = _listed(P, 256) & rvol.notna() & fc.notna()
    n = ok.sum(axis=1).replace(0, np.nan)
    unit = (1 / rvol).where(ok).div(n, axis=0)                       # position at forecast 10
    target = (fc / 10 * unit).fillna(0.0).values
    u = unit.fillna(0.0).values
    held = np.zeros_like(target)
    cur = np.zeros(target.shape[1])
    for t in range(len(target)):
        move = np.abs(target[t] - cur) > 0.1 * u[t]
        cur = np.where(move, target[t], cur)
        cur = np.where(u[t] == 0, 0.0, cur)                          # not trading: flat
        held[t] = cur
    return pd.DataFrame(held, index=close.index, columns=close.columns)


# name: (function, settings, daily/hourly, source tag, volatility target for the book)
FAMILIES_1_9 = {
    "trend_ensemble": (trend_ensemble, [{"side": "long", "regime": False}], "daily", "ZPB25", None),
    "trend_ensemble_ls": (trend_ensemble, [{"side": "both", "regime": False}], "daily", "ZPB25", None),
    "trend_ensemble_regime": (trend_ensemble, [{"side": "long", "regime": True}], "daily", "ZPB25+GAL24", None),
    "tsmom_28_5": (tsmom_28_5, [{}], "daily", "AUT-TSMOM", TARGET_VOL),
    "tsmom_index_28_5": (tsmom_index_28_5, [{}], "daily", "AUT-TSMOM", TARGET_VOL),
    "oi_aggressor": (oi_aggressor, [{}], "daily", "K33", TARGET_VOL),
    "carver_ewmac": (carver_ewmac, [{}], "daily", "CARVER", TARGET_VOL),
}
MAX_BREAKOUT_VOLS = [0.10, 0.15, 0.20]          # H4: same rule, smaller sizes
ALL_FAMILIES = dict(FAMILIES)
ALL_FAMILIES.update({k: v[:4] for k, v in FAMILIES_1_9.items()})
SETTINGS_1_9 = len(FAMILIES_1_9) + len(MAX_BREAKOUT_VOLS) + 1   # +1 = the combined book (H8)


# ---------------------------------------------------------------
# 3. Walk-forward with a holdout
# ---------------------------------------------------------------
def windows(index, end, per_year, train_days=365, test_days=90):
    rows_per_day = 1 if per_year == DAY else 24
    tr, te = train_days * rows_per_day, test_days * rows_per_day
    stop = int(index.searchsorted(end))
    out, a = [], 0
    while a + tr + te <= stop:
        out.append((a, a + tr, a + tr + te))
        a += te
    return out


def _sharpe(x, per_year):
    x = x.dropna()
    return float(x.mean() / x.std() * math.sqrt(per_year)) if len(x) > 10 and x.std() > 0 else -9.0


def evaluate(name, P, per_year, holdout_start, say=print, target_vol=TARGET_VOL):
    """Walk-forward one family before the holdout, then run its frozen pick on the holdout."""
    func, grid, _, _ = ALL_FAMILIES[name]
    runs, runs2 = [], []
    for p in grid:
        w = func(P, **p)
        if w is None:
            return None
        runs.append(run(w, P, per_year, target_vol))
        runs2.append(run(w, P, per_year, target_vol, cost_mult=2.0))
    idx = P["ret"].index
    wins = windows(idx, holdout_start, per_year)
    if not wins:
        return None
    oos, oos2, picks, win_ret = [], [], [], []
    for a, b, c in wins:
        tr = [_sharpe(rr["pnl"].iloc[a:b], per_year) if (rr["gross"].iloc[a:b] > 0).mean() > 0.2 else -9
              for rr in runs]
        best = int(np.argmax(tr))
        picks.append(best)
        part = runs[best]["pnl"].iloc[b:c]
        oos.append(part)
        oos2.append(runs2[best]["pnl"].iloc[b:c])
        win_ret.append(float((1 + part).prod() - 1))
    oos, oos2 = pd.concat(oos), pd.concat(oos2)
    gross = pd.concat([runs[k]["gross"].iloc[b:c] for k, (a, b, c) in zip(picks, wins)])
    st = stats(oos, per_year, gross)
    st2 = stats(oos2, per_year)

    # holdout: pick on the 365 days just before it, then run it once
    h0 = int(idx.searchsorted(holdout_start))
    rows = per_year
    tr = [_sharpe(rr["pnl"].iloc[max(0, h0 - rows):h0], per_year) for rr in runs]
    frozen = int(np.argmax(tr))
    hold = runs[frozen]["pnl"].iloc[h0:]
    hst = stats(hold, per_year, runs[frozen]["gross"])
    # pick for the live paper test: the newest 365 days (holdout included)
    trl = [_sharpe(rr["pnl"].iloc[-rows:], per_year) for rr in runs]
    live = int(np.argmax(trl))
    return {"name": name, "oos": st, "oos_2x": st2, "windows_up": sum(x > 0 for x in win_ret),
            "windows": len(win_ret), "holdout": hst, "holdout_pick": grid[frozen], "live_pick": grid[live],
            "wiped": any(rr["wiped"] for rr in runs), "settings": len(grid),
            "oos_pnl": oos, "holdout_pnl": hold}


def gate(res):
    """Same bar as earlier versions: Sharpe 0.8+, still positive at 2x costs,
    more than half of the 90-day parts up, worst drop under 30 % at a 20 % volatility target."""
    o = res["oos"]
    checks = {"Sharpe >= 0.8": o["sharpe"] >= 0.8,
              "positive at 2x costs": res["oos_2x"]["total"] > 0,
              "most 90-day parts up": res["windows_up"] > res["windows"] / 2,
              "worst drop under 30 %": o["max_dd"] > -30,
              "never wiped out": not res["wiped"]}
    return all(checks.values()), [k for k, v in checks.items() if not v]


def blend(results, per_year=DAY):
    """Equal-risk mix of several families' daily results (each already at the same volatility)."""
    def daily(x):
        return x if per_year == DAY else (1 + x).groupby(x.index.floor("1D")).prod() - 1
    o = pd.concat([daily(r["oos_pnl"]) for r in results], axis=1).dropna(how="all").fillna(0.0).mean(axis=1)
    h = pd.concat([daily(r["holdout_pnl"]) for r in results], axis=1).dropna(how="all").fillna(0.0).mean(axis=1)
    # put the mix back at the same 20 % volatility (using past days only)
    for s in (o, h):
        pass
    vol_o = o.ewm(span=60, min_periods=30).std().shift(1) * math.sqrt(DAY)
    o2 = (o * (TARGET_VOL / vol_o).clip(upper=3)).dropna()
    vol_h = pd.concat([o, h]).ewm(span=60, min_periods=30).std().shift(1).loc[h.index] * math.sqrt(DAY)
    h2 = (h * (TARGET_VOL / vol_h).clip(upper=3)).dropna()
    return stats(o2), stats(h2), o2, h2
