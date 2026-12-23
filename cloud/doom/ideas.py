"""
ideas.py  -  rule families that research.py tests against the champion books.

Every function takes the daily panel P and returns weights decided at each day's close
(held the next day), like the families in engine.py. Importing this module adds them to
engine.FAMILIES, so a challenger registered from research runs as a normal paper book.

Each family only looks at days that have closed (self-tested in selftest.py).
"""
import numpy as np
import pandas as pd

from . import engine


def _inv_vol(P):
    return 1 / P["ret"].rolling(30, min_periods=20).std()


def weekday_only(P, base, base_settings=None, mode="hold"):
    """The base rule, but the bot does not run on Saturday or Sunday (IST morning runs).
    Those runs would decide at Friday's and Saturday's close, so those rows are skipped.
    mode "hold": keep Thursday's positions through the weekend (no trades on Sat/Sun).
    mode "flat": hold nothing on Saturday and Sunday, reopen from Sunday's close."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    skip = pd.Series(w.index.dayofweek.isin([4, 5]), index=w.index)
    if mode == "flat":
        return w.where(~skip, 0.0, axis=0)
    return w.where(~skip, np.nan, axis=0).ffill().fillna(0.0)


def breakout_sma(P, lookback, sma):
    """max_breakout, but only on coins closing above their `sma`-day average (trend filter)."""
    w = engine.max_breakout(P, lookback, "max")
    above = P["close"] > P["close"].rolling(sma, min_periods=sma).mean()
    return w.where(above, 0.0)


def breakout_btc_regime(P, lookback, btc_sma):
    """max_breakout, but only while BTC closes above its `btc_sma`-day average."""
    w = engine.max_breakout(P, lookback, "max")
    btc = P["close"]["BTC"]
    on = btc > btc.rolling(btc_sma, min_periods=btc_sma).mean()
    return w.where(on, 0.0, axis=0)


def tsmom(P, lookback, step):
    """Long a coin while its `lookback`-day return is positive, re-checked every `step` days
    in `step` slices (one per day), sized by 1 / 30-day volatility. Long only."""
    close = P["close"]
    up = (close / close.shift(lookback) - 1 > 0).astype(float)
    inv = _inv_vol(P)
    base = inv.where(engine._listed(P, lookback) & inv.notna())
    w = (up * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def xs_momentum(P, lookback, top, step):
    """Long the `top` coins with the best `lookback`-day return (only if that return is
    positive), re-checked every `step` days in slices, sized by 1 / volatility. Long only."""
    close = P["close"]
    mom = (close / close.shift(lookback) - 1).where(engine._listed(P, lookback))
    rank = mom.rank(axis=1, ascending=False)
    pick = ((rank <= top) & (mom > 0)).astype(float)
    inv = _inv_vol(P)
    raw = (pick * inv).where(inv.notna(), 0.0)
    w = raw.div(raw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    w = w.mul(pick.sum(axis=1) / float(top), axis=0)          # fewer winners = smaller book
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def _funding_signal(P):
    """Funding for a signal: the real history where research has it (NaN where unknown, so
    a rule never acts on the cautious cost guess), else the panel's funding."""
    return P["funding_real"] if "funding_real" in P else P["funding"]


def funding_filter(P, base, base_settings=None, max_annual=0.30):
    """The base rule, skipping coins whose last 7 days of funding cost more than
    `max_annual` a year (a crowded long pays a lot to stay in)."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    f7 = _funding_signal(P).reindex_like(w).rolling(7, min_periods=3).mean() * 365
    return w.where(~(f7 > max_annual), 0.0)


def _rsi(close, n):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def rsi_pullback(P, sma, n, entry, exit):
    """Buy a dip in an uptrend: enter when close > `sma`-day average and RSI(n) < entry,
    stay in until RSI(n) > exit or close falls below the average. Sized by 1 / volatility,
    the book grows with the number of coins in a trade. Long only."""
    close = P["close"]
    trend = close > close.rolling(sma, min_periods=sma).mean()
    rsi = _rsi(close, n)
    enter = trend & (rsi < entry)
    leave = (~trend) | (rsi > exit) | close.isna()
    state = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    state = state.mask(enter, 1.0).mask(leave, 0.0)
    pos = state.ffill().fillna(0.0)
    inv = _inv_vol(P).where(engine._listed(P, sma))
    raw = (pos * inv).fillna(0.0)
    return raw.div(inv.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


def combo(P, parts):
    """Half the weights of each part (parts: list of [family, settings])."""
    ws = [engine.FAMILIES[f](P, **(s or {})) for f, s in parts]
    out = ws[0] * 0.0
    for w in ws:
        out = out.add(w.reindex_like(out).fillna(0.0), fill_value=0.0)
    return out / float(len(ws))


def tsmom_blend(P, lookbacks, step):
    """Trend vote over several lookbacks: the share of `lookbacks` (days) with a positive
    return sets how much of a coin to hold (0 to 1), sized by 1 / 30-day volatility,
    re-checked every `step` days in slices. Long only."""
    close = P["close"]
    longest = max(lookbacks)
    vote = sum((close / close.shift(L) - 1 > 0).astype(float) for L in lookbacks) / float(len(lookbacks))
    inv = _inv_vol(P)
    base = inv.where(engine._listed(P, longest) & inv.notna())
    w = (vote * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def donchian_hold(P, entry, exit):
    """Turtle-style channel: buy when a coin closes at its highest close of `entry` days,
    stay in until it closes at its lowest close of `exit` days. Sized by 1 / volatility,
    the book grows with the number of coins in a trade. Long only."""
    close = P["close"]
    hi = close.rolling(entry, min_periods=entry).max()
    lo = close.rolling(exit, min_periods=exit).min()
    state = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    state = state.mask(close >= hi, 1.0).mask((close <= lo) | close.isna(), 0.0)
    pos = state.ffill().fillna(0.0)
    inv = _inv_vol(P).where(engine._listed(P, entry))
    raw = (pos * inv).fillna(0.0)
    return raw.div(inv.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)


def _book(sig, P, listed):
    """Inverse-volatility weights over the coins with a signal; the book grows with the
    share of listed coins that have one (like max_breakout)."""
    inv = _inv_vol(P)
    raw = (sig * inv).where(listed & inv.notna(), 0.0)
    w = raw.div(raw.sum(axis=1).replace(0, np.nan), axis=0)
    share = sig.where(listed, 0.0).sum(axis=1) / listed.sum(axis=1).replace(0, np.nan)
    return w.mul(share, axis=0).fillna(0.0)


def regime_short(P, long_lookback, short_rule, short_lookback, btc_sma, step=1):
    """Long side: max_breakout(long_lookback). Short side only while BTC closes below its
    `btc_sma`-day average (bear regime): short_rule "breakdown" shorts coins closing at their
    lowest close of `short_lookback` days (re-checked daily); "trend" shorts coins whose
    `short_lookback`-day return is negative (re-checked every `step` days in slices)."""
    close = P["close"]
    long_w = engine.max_breakout(P, long_lookback, "max")
    btc = close["BTC"]
    bear = btc < btc.rolling(btc_sma, min_periods=btc_sma).mean()
    listed = engine._listed(P, max(short_lookback, 30))
    if short_rule == "breakdown":
        lo = close.rolling(short_lookback, min_periods=short_lookback).min()
        sig = (close <= lo).astype(float)
        short_w = _book(sig, P, listed)
    else:
        sig = (close / close.shift(short_lookback) - 1 < 0).astype(float)
        short_w = _book(sig, P, listed)
        if step > 1:
            parts = [engine._every(short_w.iloc[k:], step).reindex(short_w.index).fillna(0.0)
                     for k in range(step)]
            short_w = sum(parts) / float(step)
    short_w = short_w.where(bear, 0.0, axis=0)
    return long_w.sub(short_w.reindex_like(long_w).fillna(0.0), fill_value=0.0)


def breakout_volume(P, lookback, vol_days, ratio):
    """max_breakout, but a breakout counts only on volume at least `ratio` times the average of
    the previous `vol_days` days. Where volume is unknown (exchange not trading yet), the plain
    breakout is kept."""
    w = engine.max_breakout(P, lookback, "max")
    vol = P["volume"].reindex_like(w)
    vol = vol.where(vol > 0)
    avg = vol.rolling(vol_days, min_periods=vol_days).mean().shift(1)
    unknown = vol.isna() | avg.isna()
    return w.where((vol >= ratio * avg) | unknown, 0.0)


def breakout_near_high(P, lookback, long_days, within):
    """max_breakout, but only for coins within `within` (e.g. 0.25 = 25 %) of their highest
    close of the last `long_days` days: a new 20-day high near the 1-year high, not a bounce
    in a coin far below it."""
    w = engine.max_breakout(P, lookback, "max")
    close = P["close"]
    top = close.rolling(long_days, min_periods=long_days).max()
    return w.where(close >= (1 - within) * top, 0.0)


def regime_filter(P, base, base_settings, btc_sma):
    """Any rule, but held only while BTC closes above its `btc_sma`-day average."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    btc = P["close"]["BTC"]
    on = btc > btc.rolling(btc_sma, min_periods=btc_sma).mean()
    return w.where(on, 0.0, axis=0)


def low_vol(P, n, vol_days, step):
    """Hold the `n` listed coins with the lowest `vol_days`-day volatility, sized by
    1 / volatility, re-checked every `step` days in slices. Long only."""
    vol = P["ret"].rolling(vol_days, min_periods=vol_days).std()
    vol = vol.where(engine._listed(P, vol_days))
    pick = (vol.rank(axis=1, method="first") <= n) & vol.notna()
    raw = (1 / vol).where(pick, 0.0).fillna(0.0)
    w = raw.div(raw.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def pair_revert(P, a, b, lookback, entry, exit):
    """Pairs trade on coin a vs coin b: z = how far log(a/b) is from its `lookback`-day
    average, in standard deviations. Above +entry: short a, long b; below -entry: long a,
    short b; close when z gets back to `exit` (0 = the average). Half the book on each leg."""
    close = P["close"]
    s = np.log(close[a] / close[b])
    z = (s - s.rolling(lookback, min_periods=lookback).mean()) / s.rolling(lookback, min_periods=lookback).std()
    pos, out = 0.0, []
    for v in z.values:
        if np.isnan(v):
            pos = 0.0
        elif pos == 0.0 and v > entry:
            pos = -1.0
        elif pos == 0.0 and v < -entry:
            pos = 1.0
        elif (pos < 0 and v <= exit) or (pos > 0 and v >= -exit):
            pos = 0.0
        out.append(pos)
    p = pd.Series(out, index=close.index)
    w = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    w[a] = 0.5 * p
    w[b] = -0.5 * p
    return w


def smooth(P, base, base_settings, speed):
    """Any rule, but each day the book moves only `speed` (e.g. 0.5 = half) of the way from
    yesterday's positions to the rule's new target: fewer trades, lower costs."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    return w.ewm(alpha=speed, adjust=False).mean()


def relative_breakout(P, lookback):
    """Relative strength: buy an altcoin when its price measured in BTC closes at its highest
    of `lookback` days (it is beating BTC); BTC itself when its dollar price does. Sized by
    1 / volatility, the book grows with the share of coins with a signal. Long only."""
    close = P["close"]
    ratio = close.div(close["BTC"], axis=0)
    ratio["BTC"] = close["BTC"]
    hi = ratio.rolling(lookback, min_periods=lookback).max()
    sig = (ratio >= hi).astype(float)
    return _book(sig, P, engine._listed(P, lookback))


def ma_trend(P, ma_days):
    """Moving-average rule: hold a coin while it closes above its `ma_days`-day average.
    Sized by 1 / volatility; the book grows with the share of coins above their average,
    so it shrinks toward cash in a broad downturn. Long only."""
    close = P["close"]
    sig = (close > close.rolling(ma_days, min_periods=ma_days).mean()).astype(float)
    return _book(sig, P, engine._listed(P, ma_days))


def breakout_squeeze(P, lookback, vol_days, base_days):
    """Breakout after a quiet spell: buy a coin closing at its `lookback`-day high only if its
    volatility over the `vol_days` days BEFORE today was below its own median of the last
    `base_days` days (a "squeeze"). Today's jump is left out of the quiet test on purpose.
    Sized like max_breakout. Long only."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    vol = P["ret"].rolling(vol_days, min_periods=vol_days).std().shift(1)
    base = vol.rolling(base_days, min_periods=base_days // 2).median()
    sig = ((close >= hi) & (vol < base)).astype(float)
    return _book(sig, P, engine._listed(P, max(lookback, vol_days + base_days // 2)))


def breakout_liquid(P, lookback, top_n, dv_days):
    """max_breakout, but only among the `top_n` coins with the most trading in dollars over
    the `dv_days` days before today (volume x close). Thin markets make more false breakouts.
    Sized like max_breakout over the coins kept. Long only."""
    close = P["close"]
    dv = (P["volume"] * close).rolling(dv_days, min_periods=dv_days).mean().shift(1)
    keep = dv.rank(axis=1, ascending=False, method="first") <= top_n
    hi = close.rolling(lookback, min_periods=lookback).max()
    sig = ((close >= hi) & keep).astype(float)
    listed = engine._listed(P, max(lookback, dv_days + 1)) & keep
    return _book(sig, P, listed)


def breakout_hold(P, lookback, hold_days):
    """max_breakout, but each breakout is kept for `hold_days` days (including the day of
    the signal) instead of one: a coin is held while it made a `lookback`-day high on any of
    the last `hold_days` closes. Sized like max_breakout. Long only."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    sig = (close >= hi).astype(float)
    held = sig.rolling(hold_days, min_periods=1).max().where(close.notna(), 0.0)
    return _book(held, P, engine._listed(P, lookback))


def breakout_downvol(P, lookback, vol_days):
    """max_breakout exactly, but each coin is sized by 1 / its downside volatility (spread of
    its falling days only, over `vol_days` days) instead of 1 / total volatility, so a coin
    is not cut for jumping up. Same book size rule as max_breakout. Long only."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    sig = (close >= hi).astype(float)
    down = (P["ret"].clip(upper=0) ** 2).rolling(vol_days, min_periods=20).mean() ** 0.5
    raw = (sig / down.replace(0, np.nan)).where(engine._listed(P, lookback))
    n = close.notna().sum(axis=1).replace(0, np.nan)
    return (raw.div(raw.abs().sum(axis=1).replace(0, np.nan), axis=0)
            .mul(sig.sum(axis=1) / n, axis=0)).fillna(0.0)


def tsmom_tstat(P, lookback, step, min_t):
    """tsmom, but long a coin only while its uptrend is clear: the t-statistic of its daily
    returns over `lookback` days (average / spread x square root of days) is above `min_t`,
    not just a positive total return. Re-checked every `step` days in slices, sized by
    1 / 30-day volatility. Long only."""
    r = P["ret"]
    m = r.rolling(lookback, min_periods=lookback).mean()
    sd = r.rolling(lookback, min_periods=lookback).std()
    t = m / sd.replace(0, np.nan) * np.sqrt(lookback)
    up = (t > min_t).astype(float)
    inv = _inv_vol(P)
    base = inv.where(engine._listed(P, lookback) & inv.notna())
    w = (up * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def funding_rise(P, base, base_settings, short_days, long_days):
    """The base rule, skipping a coin while crowding into longs is building: its average
    funding over the last `short_days` days is positive and above its own average over the
    last `long_days` days. Unlike funding_filter, this compares a coin with its own past,
    not with a fixed yearly cost."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    f = _funding_signal(P).reindex_like(w)
    fs = f.rolling(short_days, min_periods=short_days).mean()
    fl = f.rolling(long_days, min_periods=long_days // 2).mean()
    return w.where(~((fs > 0) & (fs > fl)), 0.0)


def breakout_top(P, lookback, top_n, rank_days):
    """max_breakout, but on days when more than `top_n` coins break out, hold only the
    `top_n` with the best `rank_days`-day return (dual momentum: trend first, then the
    strongest). Sized by 1 / volatility like max_breakout. Long only."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    brk = close >= hi
    mom = (close / close.shift(rank_days) - 1).where(brk)
    keep = mom.rank(axis=1, ascending=False, method="first") <= top_n
    sig = (brk & keep).astype(float)
    return _book(sig, P, engine._listed(P, max(lookback, rank_days)))


def tsmom_skip(P, lookback, skip, step):
    """tsmom, but the trend is measured from `lookback` days ago to `skip` days ago, leaving
    out the most recent days (the skip-period rule from stock momentum). Re-checked every
    `step` days in slices, sized by 1 / 30-day volatility. Long only."""
    close = P["close"]
    up = (close.shift(skip) / close.shift(lookback) - 1 > 0).astype(float)
    inv = _inv_vol(P)
    base = inv.where(engine._listed(P, lookback) & inv.notna())
    w = (up * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def vol_managed(P, base, base_settings, short_days, long_days, cap):
    """The base rule, scaled by how calm the market is: long-run variance of the equal-weight
    coin market over `long_days` divided by its variance over the last `short_days` (more size
    when recent swings are small, less when they are large), clipped to [1/cap, cap]. The
    engine's own volatility target still applies on top."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    mkt = P["ret"].mean(axis=1)
    v_s = mkt.rolling(short_days, min_periods=short_days).var()
    v_l = mkt.rolling(long_days, min_periods=long_days // 2).var()
    k = (v_l / v_s.replace(0, np.nan)).clip(lower=1.0 / cap, upper=cap).fillna(1.0)
    return w.mul(k.reindex(w.index).fillna(1.0), axis=0)


def ewma_cross(P, fast, slow, step):
    """Moving-average crossover trend rule: hold a coin while its `fast`-day exponential
    average is above its `slow`-day exponential average (the CTA-style trend signal).
    Sized by 1 / 30-day volatility like tsmom, re-checked every `step` days in slices.
    Long only."""
    close = P["close"]
    ef = close.ewm(span=fast, adjust=False, min_periods=fast).mean()
    es = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    up = (ef > es).astype(float)
    inv = _inv_vol(P)
    base = inv.where(engine._listed(P, slow) & inv.notna())
    w = (up * base).div(base.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    if step <= 1:
        return w
    parts = [engine._every(w.iloc[k:], step).reindex(w.index).fillna(0.0) for k in range(step)]
    return sum(parts) / float(step)


def market_momentum(P, base, base_settings, days):
    """Any rule, but held only while the coin market went up over the last `days` days
    (equal-weight average of the listed coins' daily returns, summed as log returns).
    The time-series momentum of the crypto market itself, used as an on/off switch."""
    w = engine.FAMILIES[base](P, **(base_settings or {}))
    mkt = np.log1p(P["ret"].mean(axis=1))
    on = mkt.rolling(days, min_periods=days).sum() > 0
    return w.where(on.reindex(w.index).fillna(False), 0.0, axis=0)


def breakout_pyramid(P, lookback, step, max_adds):
    """max_breakout, adding to winners only: inside each trade, once the close is `step` above the
    entry close the weight rises by half the first size, at 2 x `step` by another half, up to
    `max_adds` adds. Adds are kept until the trade closes (when the breakout signal ends). Never
    adds to a losing trade. Decided at the close, held the next day."""
    w = engine.max_breakout(P, lookback, "max")
    close = P["close"]
    on = w > 0
    start = on & ~on.shift(1, fill_value=False)
    trade = start.cumsum().where(on)
    entry = close.where(start).ffill().where(on)
    adds = np.floor((close / entry - 1) / step).clip(lower=0, upper=max_adds)
    out = pd.DataFrame(0.0, index=w.index, columns=w.columns)
    for c in w.columns:
        a = adds[c]
        t = trade[c]
        kept = a.groupby(t).cummax().reindex(a.index)
        out[c] = (w[c] * (1 + 0.5 * kept.fillna(0.0))).where(on[c], 0.0)
    return out


def breakout_no_spike(P, lookback, vol_days, k):
    """max_breakout, but not on a day the coin jumped more than `k` times its usual daily move
    (standard deviation of the `vol_days` days BEFORE today). Such a spike day is skipped; if the
    coin is still at its high the next day without a spike, it is bought then."""
    w = engine.max_breakout(P, lookback, "max")
    r = P["ret"]
    sd = r.shift(1).rolling(vol_days, min_periods=vol_days).std()
    spike = (r > k * sd).reindex(w.index).fillna(False)
    return w.where(~spike, 0.0)


def breakout_band(P, lookback, band):
    """max_breakout, but the close must beat the highest of the previous `lookback` - 1 closes
    by at least `band` (for example 1 %), not just touch it. Days that only match the old high,
    or beat it by less, are left out."""
    w = engine.max_breakout(P, lookback, "max")
    close = P["close"]
    prev_hi = close.shift(1).rolling(lookback - 1, min_periods=lookback - 1).max()
    ok = (close >= prev_hi * (1 + band)).reindex(w.index).fillna(False)
    return w.where(ok, 0.0)


def breakout_small_tilt(P, lookback, dv_days):
    """max_breakout, with more weight on the coins that trade fewer dollars: each coin's weight is
    multiplied by its rank by 30-day dollar volume (most traded = 1, least traded = highest),
    divided by the average rank of the coins listed that day, so the book's size stays about the
    same. Dollar volume (volume x close, days before today) stands in for coin size."""
    w = engine.max_breakout(P, lookback, "max")
    dv = (P["volume"] * P["close"]).rolling(dv_days, min_periods=dv_days).mean().shift(1)
    rank = dv.rank(axis=1, ascending=False)
    tilt = rank.div(rank.mean(axis=1), axis=0).reindex(w.index).fillna(1.0)
    return w * tilt


def breakout_trail(P, lookback, vol_days, k):
    """Buy a coin when it closes at its `lookback`-day high (like max_breakout), then stay in
    until the close falls more than `k` daily moves below the highest close since entry
    (daily move = the coin's `vol_days`-day standard deviation of returns, fixed at entry):
    a trailing stop instead of leaving the day the coin is no longer at its high.
    Sized like max_breakout over the coins held. Long only."""
    close = P["close"]
    hi = close.rolling(lookback, min_periods=lookback).max()
    sd = P["ret"].rolling(vol_days, min_periods=vol_days).std()
    sig = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    for c in close.columns:
        cl, h, v = close[c].values, hi[c].values, sd[c].values
        out = np.zeros(len(cl))
        inpos, peak, width = False, 0.0, 0.0
        for t in range(len(cl)):
            if np.isnan(cl[t]):
                inpos = False
                continue
            if inpos:
                peak = max(peak, cl[t])
                if cl[t] < peak * (1 - width):
                    inpos = False
            if not inpos and not np.isnan(h[t]) and cl[t] >= h[t] and not np.isnan(v[t]):
                inpos, peak, width = True, cl[t], k * v[t]
            out[t] = 1.0 if inpos else 0.0
        sig[c] = out
    return _book(sig, P, engine._listed(P, lookback))


def funding_carry(P, avg_days):
    """Carry: hold a coin while its real funding, averaged over the last `avg_days` days, is
    below zero (shorts are paying longs to hold it). Sized like max_breakout (1 / volatility,
    the book grows with the share of coins with a signal). No real funding that day = no signal.
    Long only. The profit and loss counts the funding received."""
    f = _funding_signal(P).reindex(index=P["close"].index, columns=P["close"].columns)
    avg = f.rolling(avg_days, min_periods=max(2, avg_days - 2)).mean()
    sig = (avg < 0).astype(float)
    return _book(sig, P, engine._listed(P, 30))


FAMILIES = {
    "weekday_only": weekday_only,
    "breakout_sma": breakout_sma,
    "breakout_btc_regime": breakout_btc_regime,
    "tsmom": tsmom,
    "xs_momentum": xs_momentum,
    "funding_filter": funding_filter,
    "rsi_pullback": rsi_pullback,
    "combo": combo,
    "tsmom_blend": tsmom_blend,
    "donchian_hold": donchian_hold,
    "regime_short": regime_short,
    "breakout_volume": breakout_volume,
    "breakout_near_high": breakout_near_high,
    "regime_filter": regime_filter,
    "low_vol": low_vol,
    "pair_revert": pair_revert,
    "smooth": smooth,
    "relative_breakout": relative_breakout,
    "ma_trend": ma_trend,
    "breakout_squeeze": breakout_squeeze,
    "breakout_liquid": breakout_liquid,
    "breakout_hold": breakout_hold,
    "breakout_downvol": breakout_downvol,
    "tsmom_tstat": tsmom_tstat,
    "funding_rise": funding_rise,
    "breakout_top": breakout_top,
    "tsmom_skip": tsmom_skip,
    "vol_managed": vol_managed,
    "ewma_cross": ewma_cross,
    "market_momentum": market_momentum,
    "breakout_pyramid": breakout_pyramid,
    "breakout_no_spike": breakout_no_spike,
    "breakout_band": breakout_band,
    "breakout_small_tilt": breakout_small_tilt,
    "breakout_trail": breakout_trail,
    "funding_carry": funding_carry,
}
engine.FAMILIES.update(FAMILIES)
