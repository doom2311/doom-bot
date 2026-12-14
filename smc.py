"""
smc.py  -  Doom Bot 1.6: "smart money" ideas and market data, as fixed rules.

Traders draw order blocks, fair value gaps and supply/demand zones by eye.
A bot can't, and a test can't check "by eye". So every idea here is written
as an exact rule that only uses candles that have already closed. Then it
gets the same walk-forward test, costs and gate as everything else.

Building block: SWING POINTS
  A swing high is a candle whose high is the highest of the k candles on
  each side. We only KNOW it is a swing high k candles later, so the rules
  below only use a swing high from the moment it is confirmed (no peeking).

The ideas (each is one strategy with a small grid of settings):
  smc_structure   break of structure / change of character: long after a close
                  above the last swing high, short after a close below the
                  last swing low, until the opposite break.
  smc_sweep       liquidity sweep (stop hunt): a wick above the last swing high
                  that closes back below it = short; a wick below the last swing
                  low that closes back above it = long.
  smc_order_block after a strong break of structure, the last opposite candle
                  before the move is the order block; buy (sell) the first
                  return into it.
  smc_fvg         fair value gap: a 3-candle gap (candle 3's low above candle
                  1's high); buy (sell) the first return into the gap.
  smc_supply_demand  a quiet "base" (1-2 small candles) followed by a big
                  candle away from it = a demand (supply) zone; buy (sell) the
                  first return.
  smc_trendline   a line through the last two falling swing highs (rising swing
                  lows); a close through it = long (short).
  blackbox        the "black box" from the two videos you sent: skip the first
                  break of a swing level; trade the reclaim after a stop hunt
                  ("reclaim") or the failed break ("failed"). See blackbox_events.
  va_trap         the "value area" gold video: yesterday-to-3:30 PM India time
                  volume profile, 70% value area; after that, a close back
                  inside from above the top = sell, from below the bottom = buy;
                  1 or 2 trades a day, closed at the end of the day.
  sniper          the "sniper headshot entry" video: price takes out a swing low
                  (stop hunt), then a strong green candle opens below it = buy
                  (mirror for sells); optional double-bottom and trend filters.
  liq_heatmap     your liquidation heatmap idea on an ESTIMATED map (liqmap.py):
                  bias when 3 or 4 of the 15m/1H/4H/1D maps agree, entry in the
                  bias direction (while it lasts, on structure, or on a sweep).
  five_...        mixes of your 5 (see "YOUR 5 STRATEGIES" further down).
  oi_flush        liquidation proxy: in one hour open interest drops a lot while
                  price moves hard = forced selling (buying); trade against it.
  oi_trend        price and open interest both up over a day = new money
                  pushing the trend: long; price down and open interest up: short.

with_trend=True means an idea only trades in the direction of the 200-day
SMA (your SMA 200). Event ideas hold for `hold` hours unless the stop hits
first or the opposite event comes.

Confluence with doom_mix (trained the same way as doom_mix, no peeking):
  mix_structure   doom_mix, but only while market structure agrees
  mix_oi          doom_mix, but only while open interest grew over the last day
                  (no filter before open-interest history exists)
  mix_funding     doom_mix, but no longs when funding is in its top 5 % of the
                  past year and no shorts in its bottom 5 % (crowded trades)
  mix_sweep       enter only on a liquidity sweep in doom_mix's direction
All of them use the 1.5 trade handling: 3 ATR stop that never moves, about a
third booked at 2R, no time cap.
"""
import numpy as np
import pandas as pd

from indicators import atr, sma

STOP_FIXED = [{"stop_atr": 2, "trail": False, "tp_atr": 0}, {"stop_atr": 3, "trail": False, "tp_atr": 0}]
STOP_TREND = [{"stop_atr": 3, "trail": False, "tp_atr": 0}, {"stop_atr": 3, "trail": True, "tp_atr": 0}]
# Black box: stop just past the level, book part at 1:2, then hold or trail (as in the videos)
STOP_BB = [{"stop_atr": 1.5, "trail": False, "tp_atr": 0, "book_at_r": 2},
           {"stop_atr": 1.5, "trail": True, "tp_atr": 0, "book_at_r": 2}]
# Value-area trap: stop just past the level, fixed target at 1:1.5, 1:2 or 1:3 (as in the video)
STOP_VA = [{"stop_atr": st, "trail": False, "tp_atr": st * r} for st in (1.0, 1.5) for r in (1.5, 2, 3)]
# Sniper: stop a little under the middle of the reversal candle (about 1 ATR), target 1:2 or 1:4
STOP_SNIPER = [{"stop_atr": 1.0, "trail": False, "tp_atr": 2.0}, {"stop_atr": 1.0, "trail": False, "tp_atr": 4.0}]
# heatmap and the mixes: 2 ATR stop with a 2R target, or the 1.5 handling (3 ATR stop, book at 2R)
STOP_LIQ = [{"stop_atr": 2.0, "trail": False, "tp_atr": 4.0},
            {"stop_atr": 3.0, "trail": False, "tp_atr": 0, "book_at_r": 2}]
STOP_MIX = STOP_LIQ

_cache = {}


def _cached(df, name, make):
    key = (id(df), len(df), name)
    if key not in _cache:
        if len(_cache) > 200:
            _cache.clear()
        _cache[key] = make()
    return _cache[key]


# ---------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------
def swings(df, k):
    """
    For every candle i: the last CONFIRMED swing high and low (price and row),
    and the one before it. A swing at row j is confirmed at row j + k.
    Returns a dict of numpy arrays (NaN / -1 when there is none yet).
    """
    def make():
        h, lo = df["high"].values, df["low"].values
        n = len(h)
        hmax = pd.Series(h).rolling(2 * k + 1, center=True).max().values
        lmin = pd.Series(lo).rolling(2 * k + 1, center=True).min().values
        out = {name: np.full(n, np.nan) for name in ("sh", "sh_prev", "sl", "sl_prev")}
        out.update({name: np.full(n, -1) for name in ("sh_i", "sh_prev_i", "sl_i", "sl_prev_i")})
        sh = sh_prev = sl = sl_prev = np.nan
        sh_i = sh_prev_i = sl_i = sl_prev_i = -1
        for i in range(n):
            j = i - k                               # the candle that becomes known now
            if j >= k:
                if h[j] == hmax[j]:
                    sh_prev, sh_prev_i, sh, sh_i = sh, sh_i, h[j], j
                if lo[j] == lmin[j]:
                    sl_prev, sl_prev_i, sl, sl_i = sl, sl_i, lo[j], j
            out["sh"][i], out["sh_prev"][i], out["sl"][i], out["sl_prev"][i] = sh, sh_prev, sl, sl_prev
            out["sh_i"][i], out["sh_prev_i"][i], out["sl_i"][i], out["sl_prev_i"][i] = sh_i, sh_prev_i, sl_i, sl_prev_i
        return out
    return _cached(df, ("swings", k), make)


def trend200(df):
    """+1 above the 200-day SMA, -1 below, 0 before it exists."""
    def make():
        line = sma(df["close"], 200 * 24).values
        c = df["close"].values
        return np.where(np.isnan(line), 0, np.where(c > line, 1, -1))
    return _cached(df, "trend200", make)


def _atr(df):
    return _cached(df, "atr", lambda: atr(df).values)


def hold_events(long_ev, short_ev, hold, trend=None):
    """Turn one-candle events into a position held for `hold` candles."""
    n = len(long_ev)
    sig = np.zeros(n, dtype=int)
    pos, left = 0, 0
    for i in range(n):
        lg = long_ev[i] and (trend is None or trend[i] > 0)
        sh = short_ev[i] and (trend is None or trend[i] < 0)
        if lg:
            pos, left = 1, hold
        elif sh:
            pos, left = -1, hold
        elif pos:
            left -= 1
            if left <= 0:
                pos = 0
        sig[i] = pos
    return sig


def _out(df, sig):
    return pd.Series(np.asarray(sig, dtype=int), index=df.index)


# ---------------------------------------------------------------
# 1. Market structure: break of structure / change of character
# ---------------------------------------------------------------
def structure_state(df, k):
    def make():
        s = swings(df, k)
        c = df["close"].values
        state = np.zeros(len(c), dtype=int)
        cur = 0
        for i in range(len(c)):
            if not np.isnan(s["sh"][i]) and c[i] > s["sh"][i]:
                cur = 1
            elif not np.isnan(s["sl"][i]) and c[i] < s["sl"][i]:
                cur = -1
            state[i] = cur
        return state
    return _cached(df, ("structure", k), make)


def smc_structure(df, k, allow_short=True, **_):
    st = structure_state(df, k).copy()
    if not allow_short:
        st = np.maximum(st, 0)
    return _out(df, st)


# ---------------------------------------------------------------
# 2. Liquidity sweep (stop hunt)
# ---------------------------------------------------------------
def sweep_events(df, k):
    def make():
        s = swings(df, k)
        h, lo, c = df["high"].values, df["low"].values, df["close"].values
        n = len(c)
        up, down = np.zeros(n, bool), np.zeros(n, bool)
        used_h, used_l = -1, -1                     # each swing level is swept once
        for i in range(1, n):
            lvl_h, lvl_l = s["sh"][i - 1], s["sl"][i - 1]   # levels known before this candle
            if not np.isnan(lvl_h) and s["sh_i"][i - 1] != used_h and h[i] > lvl_h and c[i] < lvl_h:
                down[i], used_h = True, s["sh_i"][i - 1]    # swept the highs, closed back under: short
            if not np.isnan(lvl_l) and s["sl_i"][i - 1] != used_l and lo[i] < lvl_l and c[i] > lvl_l:
                up[i], used_l = True, s["sl_i"][i - 1]      # swept the lows, closed back above: long
        return up, down
    return _cached(df, ("sweep", k), make)


def smc_sweep(df, k, hold, with_trend=False, **_):
    up, down = sweep_events(df, k)
    return _out(df, hold_events(up, down, hold, trend200(df) if with_trend else None))


# ---------------------------------------------------------------
# Zones: shared logic for order blocks, fair value gaps and supply/demand
# ---------------------------------------------------------------
def _zone_entries(df, new_zones, valid):
    """
    new_zones: list of (row_made, side, bottom, top). From the next candle on,
    for `valid` candles, the first candle that trades into the zone and closes
    on the right side of it is an entry. A close through the zone kills it.
    One live zone per side (the newest).
    """
    lo, h, c = df["low"].values, df["high"].values, df["close"].values
    n = len(c)
    up, down = np.zeros(n, bool), np.zeros(n, bool)
    by_row = {}
    for z in new_zones:
        by_row.setdefault(z[0], []).append(z)
    live = {1: None, -1: None}
    for i in range(n):
        for side in (1, -1):
            z = live[side]
            if z is None or i > z[0] + valid:
                live[side] = None
                continue
            _, _, bot, top = z
            if side == 1:
                if c[i] < bot:
                    live[side] = None
                elif lo[i] <= top:
                    up[i], live[side] = True, None
            else:
                if c[i] > top:
                    live[side] = None
                elif h[i] >= bot:
                    down[i], live[side] = True, None
        for z in by_row.get(i, ()):                 # zones made on this candle start on the next one
            live[z[1]] = z
    return up, down


def order_block_zones(df, k, disp):
    def make():
        s = swings(df, k)
        o, h, lo, c = (df[x].values for x in ("open", "high", "low", "close"))
        a = _atr(df)
        zones = []
        for i in range(3, len(c)):
            if np.isnan(a[i - 1]):
                continue
            lvl_h, lvl_l = s["sh"][i - 1], s["sl"][i - 1]
            strong_up = c[i] - c[i - 3] >= disp * a[i - 1]
            strong_dn = c[i - 3] - c[i] >= disp * a[i - 1]
            if not np.isnan(lvl_h) and c[i] > lvl_h >= c[i - 1] and strong_up:
                for j in range(i - 1, max(i - 11, 0), -1):     # last down candle before the move
                    if c[j] < o[j]:
                        zones.append((i, 1, lo[j], h[j]))
                        break
            if not np.isnan(lvl_l) and c[i] < lvl_l <= c[i - 1] and strong_dn:
                for j in range(i - 1, max(i - 11, 0), -1):     # last up candle before the drop
                    if c[j] > o[j]:
                        zones.append((i, -1, lo[j], h[j]))
                        break
        return zones
    return _cached(df, ("ob", k, disp), make)


def smc_order_block(df, k, disp, valid, hold, with_trend=False, **_):
    up, down = _zone_entries(df, order_block_zones(df, k, disp), valid)
    return _out(df, hold_events(up, down, hold, trend200(df) if with_trend else None))


def fvg_zones(df, min_gap):
    def make():
        h, lo = df["high"].values, df["low"].values
        a = _atr(df)
        zones = []
        for i in range(2, len(h)):
            if np.isnan(a[i - 1]):
                continue
            if lo[i] - h[i - 2] >= min_gap * a[i - 1]:
                zones.append((i, 1, h[i - 2], lo[i]))      # bullish gap
            if lo[i - 2] - h[i] >= min_gap * a[i - 1]:
                zones.append((i, -1, h[i], lo[i - 2]))     # bearish gap
        return zones
    return _cached(df, ("fvg", min_gap), make)


def smc_fvg(df, min_gap, valid, hold, with_trend=False, **_):
    up, down = _zone_entries(df, fvg_zones(df, min_gap), valid)
    return _out(df, hold_events(up, down, hold, trend200(df) if with_trend else None))


def supply_demand_zones(df, base_max, disp):
    def make():
        o, h, lo, c = (df[x].values for x in ("open", "high", "low", "close"))
        a = _atr(df)
        rng = h - lo
        zones = []
        for i in range(3, len(c)):
            if np.isnan(a[i - 1]) or rng[i] < disp * a[i - 1]:
                continue
            base = [j for j in (i - 1, i - 2) if rng[j] < base_max * a[i - 1]]
            if not base or base[0] != i - 1:
                continue
            bot, top = min(lo[j] for j in base), max(h[j] for j in base)
            if c[i] > o[i] and c[i] > top:
                zones.append((i, 1, bot, top))             # demand
            elif c[i] < o[i] and c[i] < bot:
                zones.append((i, -1, bot, top))            # supply
        return zones
    return _cached(df, ("sd", base_max, disp), make)


def smc_supply_demand(df, base_max, disp, valid, hold, with_trend=False, **_):
    up, down = _zone_entries(df, supply_demand_zones(df, base_max, disp), valid)
    return _out(df, hold_events(up, down, hold, trend200(df) if with_trend else None))


# ---------------------------------------------------------------
# 6. Trendline breaks
# ---------------------------------------------------------------
def trendline_events(df, k):
    def make():
        s = swings(df, k)
        c = df["close"].values
        n = len(c)
        up, down = np.zeros(n, bool), np.zeros(n, bool)
        done_h = done_l = None
        for i in range(1, n):
            # falling line through the last two swing highs
            y1, y2, x1, x2 = s["sh_prev"][i], s["sh"][i], s["sh_prev_i"][i], s["sh_i"][i]
            if x1 >= 0 and y2 < y1 and (x1, x2) != done_h:
                slope = (y2 - y1) / (x2 - x1)
                if c[i] > y2 + slope * (i - x2) and c[i - 1] <= y2 + slope * (i - 1 - x2):
                    up[i], done_h = True, (x1, x2)
            # rising line through the last two swing lows
            y1, y2, x1, x2 = s["sl_prev"][i], s["sl"][i], s["sl_prev_i"][i], s["sl_i"][i]
            if x1 >= 0 and y2 > y1 and (x1, x2) != done_l:
                slope = (y2 - y1) / (x2 - x1)
                if c[i] < y2 + slope * (i - x2) and c[i - 1] >= y2 + slope * (i - 1 - x2):
                    down[i], done_l = True, (x1, x2)
        return up, down
    return _cached(df, ("tl", k), make)


def smc_trendline(df, k, hold, with_trend=False, **_):
    up, down = trendline_events(df, k)
    return _out(df, hold_events(up, down, hold, trend200(df) if with_trend else None))


# ---------------------------------------------------------------
# 6b. "Black box" (from the two Traders Paradise Live videos you sent)
# ---------------------------------------------------------------
def blackbox_events(df, k, mode, depth, wait):
    """
    A level = the last confirmed swing high (resistance) or swing low (support).
    Step 1: a candle CLOSES through the level. We do NOT trade it (the videos:
            "don't trade the first breakout, just observe and mark the zone").
    Step 2, mode "reclaim" (video 1): within `wait` candles price closes back
            inside the level, but not more than `depth` ATR past it (the stop
            hunt), then closes through the level again -> trade the breakout
            direction. A close more than `depth` ATR back inside cancels it.
    Step 2, mode "failed" (video 1's fake breakout and video 2): within `wait`
            candles price closes back inside the level by at least `depth` ATR
            -> the breakout failed, trade the other way.
    ATR is the one at the breakout candle. Each swing level is used once.
    """
    def make():
        s = swings(df, k)
        c = df["close"].values
        a = _atr(df)
        n = len(c)
        up, down = np.zeros(n, bool), np.zeros(n, bool)
        setups = []                                     # [direction, level, break_row, atr, dipped]
        used_h = used_l = -1
        for i in range(1, n):
            alive = []
            for d, lvl, b, ab, dipped in setups:
                if i - b > wait or np.isnan(ab):
                    continue                            # too late: forget it
                back = (lvl - c[i]) * d                 # how far price closed back inside the level
                if mode == "reclaim":
                    if back > depth * ab:
                        continue                        # fell too far back: not a stop hunt
                    if back > 0:
                        dipped = True
                    elif dipped and back < 0:
                        (up if d > 0 else down)[i] = True
                        continue
                else:                                   # "failed"
                    if back >= depth * ab:
                        (down if d > 0 else up)[i] = True
                        continue
                alive.append([d, lvl, b, ab, dipped])
            setups = alive
            lvl_h, lvl_l = s["sh"][i - 1], s["sl"][i - 1]       # levels known before this candle
            if not np.isnan(lvl_h) and s["sh_i"][i - 1] != used_h and c[i] > lvl_h:
                used_h = s["sh_i"][i - 1]
                setups.append([1, lvl_h, i, a[i], False])       # broke resistance: watch it
            if not np.isnan(lvl_l) and s["sl_i"][i - 1] != used_l and c[i] < lvl_l:
                used_l = s["sl_i"][i - 1]
                setups.append([-1, lvl_l, i, a[i], False])      # broke support: watch it
        return up, down
    return _cached(df, ("bb", k, mode, depth, wait), make)


def blackbox(df, k, mode, depth, wait, hold, **_):
    up, down = blackbox_events(df, k, mode, depth, wait)
    return _out(df, hold_events(up, down, hold))


# ---------------------------------------------------------------
# 6c. Value-area trap (from the Booming Bulls gold video you sent, "Best Gold
#     Trading Strategy Explained")
# ---------------------------------------------------------------
def value_area(prices, volumes, rows=24, pct=0.70):
    """
    Volume profile of some candles: split the price range into `rows` rows,
    put each candle's volume in the row of its typical price, start at the
    busiest row (the POC) and add the busier neighbour until `pct` of all
    volume is inside. Returns (VAL, VAH): the bottom and top of that area.
    (The video: TradingView fixed range volume profile, value area 70, rows 24.)
    """
    lo, hi = float(np.min(prices)), float(np.max(prices))
    if not hi > lo or np.sum(volumes) <= 0:
        return np.nan, np.nan
    edges = np.linspace(lo, hi, rows + 1)
    row = np.clip(np.searchsorted(edges, prices, side="right") - 1, 0, rows - 1)
    vol = np.bincount(row, weights=volumes, minlength=rows)
    a = b = int(np.argmax(vol))                     # the POC row
    inside, need = vol[a], pct * vol.sum()
    while inside < need and (a > 0 or b < rows - 1):
        below = vol[a - 1] if a > 0 else -1
        above = vol[b + 1] if b < rows - 1 else -1
        if above >= below:
            b += 1
            inside += vol[b]
        else:
            a -= 1
            inside += vol[a]
    return edges[a], edges[b + 1]


def va_trap_events(df, cutoff_hour, max_trades):
    """
    Every UTC day: the value area of the candles from the start of yesterday
    until `cutoff_hour` UTC today (10 UTC = 3:30 PM India time, the nearest
    1-hour close to the video's 4 PM). After the cutoff:
      - a close back inside from ABOVE the value-area high -> sell (the trap)
      - a close back inside from BELOW the value-area low  -> buy
    At most `max_trades` trades a day; everything is closed at the end of the day.
    Only candles that closed before the cutoff are used for the levels.
    """
    def make():
        t = pd.to_datetime(df["time"], utc=True)
        day = t.dt.floor("D").values
        hour = t.dt.hour.values
        c = df["close"].values
        typ = ((df["high"] + df["low"] + df["close"]) / 3).values
        vol = df["volume"].values.astype(float)
        n = len(c)
        sig = np.zeros(n, dtype=int)
        starts = {}
        for i in range(n):                          # first row of each day
            starts.setdefault(day[i], i)
        val = vah = np.nan
        pos, trades_today, cur_day, pending = 0, 0, None, 0
        for i in range(n):
            if day[i] != cur_day:                   # a new UTC day: flat, reset the count
                cur_day, pos, trades_today, val, vah, pending = day[i], 0, 0, np.nan, np.nan, 0
            if pending:                             # a 2nd trade the same way: re-open now
                pos, pending = pending, 0
            if hour[i] == cutoff_hour:              # first candle after the cutoff: build the levels
                j0 = starts.get(day[i] - np.timedelta64(1, "D"), starts[cur_day])
                if i - j0 >= 12:
                    val, vah = value_area(typ[j0:i], vol[j0:i])
            if hour[i] >= cutoff_hour and not np.isnan(vah) and trades_today < max_trades:
                new = -1 if c[i - 1] > vah >= c[i] else (1 if c[i - 1] < val <= c[i] else 0)
                if new:
                    trades_today += 1
                    if new == pos:                  # flat for one candle so it counts as a new trade
                        pos, pending = 0, new
                    else:
                        pos = new
            last_of_day = i == n - 1 or day[i + 1] != cur_day
            sig[i] = 0 if last_of_day else pos      # closed at the next day's first open
        return sig
    return _cached(df, ("vatrap", cutoff_hour, max_trades), make)


def va_trap(df, max_trades, cutoff_hour=10, **_):
    return _out(df, va_trap_events(df, cutoff_hour, max_trades))


# ---------------------------------------------------------------
# 6d. "Sniper headshot entry" (from the Booming Bulls video you sent)
# ---------------------------------------------------------------
def sniper_events(df, k, touches, with_bias, body_atr=1.0, wait=24):
    """
    Long side (the short side is the mirror image):
      1. Support = the last confirmed swing low. With touches=2 it must be a
         double bottom: an earlier swing low within 0.5 ATR of it.
      2. Bias (with_bias=True): the trend was up before the break, i.e. the
         last swing high and low were both higher than the ones before.
      3. Price trades below the support (the buyers' stops get taken: the
         "liquidity grab"). We do NOT sell that break.
      4. Within `wait` candles: a strong green candle that opens below the old
         support and has a body of at least `body_atr` ATR -> buy at the next open.
    Each support level is used once.
    """
    def make():
        s = swings(df, k)
        o, h, lo, c = (df[x].values for x in ("open", "high", "low", "close"))
        a = _atr(df)
        n = len(c)
        up, down = np.zeros(n, bool), np.zeros(n, bool)
        arm_l = arm_s = None                        # (level, row it was swept)
        used_l = used_h = -1
        for i in range(1, n):
            if np.isnan(a[i]):
                continue
            sl, sl_p, sh, sh_p = s["sl"][i - 1], s["sl_prev"][i - 1], s["sh"][i - 1], s["sh_prev"][i - 1]
            # 1-3: the sweep of support / resistance
            if not np.isnan(sl) and s["sl_i"][i - 1] != used_l and lo[i] < sl:
                ok = touches < 2 or (not np.isnan(sl_p) and abs(sl - sl_p) <= 0.5 * a[i])
                bias = not with_bias or (sh > sh_p and sl > sl_p)
                used_l = s["sl_i"][i - 1]
                arm_l = (sl, i) if ok and bias else None
            if not np.isnan(sh) and s["sh_i"][i - 1] != used_h and h[i] > sh:
                ok = touches < 2 or (not np.isnan(sh_p) and abs(sh - sh_p) <= 0.5 * a[i])
                bias = not with_bias or (sh < sh_p and sl < sl_p)
                used_h = s["sh_i"][i - 1]
                arm_s = (sh, i) if ok and bias else None
            # 4: the strong reversal candle
            if arm_l is not None:
                lvl, b = arm_l
                if i - b > wait:
                    arm_l = None
                elif o[i] < lvl and c[i] - o[i] >= body_atr * a[i]:
                    up[i], arm_l = True, None
            if arm_s is not None:
                lvl, b = arm_s
                if i - b > wait:
                    arm_s = None
                elif o[i] > lvl and o[i] - c[i] >= body_atr * a[i]:
                    down[i], arm_s = True, None
        return up, down
    return _cached(df, ("sniper", k, touches, with_bias, body_atr, wait), make)


def sniper(df, k, touches, with_bias, hold, **_):
    up, down = sniper_events(df, k, touches, with_bias)
    return _out(df, hold_events(up, down, hold))


# ---------------------------------------------------------------
# 6e. Your liquidation heatmap idea (the map is an ESTIMATE, see liqmap.py)
#   bias  = at least `need` of the 4 maps (15m/1H/4H/1D) point the same way
#   entry ("trigger") in the bias direction only:
#     bias       be in the bias direction while it lasts
#     structure  only while market structure (break of structure, 24 h swings) agrees
#     sweep      on a liquidity sweep (stop hunt) in the bias direction, held `hold` hours
# ---------------------------------------------------------------
def liq_heatmap(df, need, edge, trigger, hold=48, **_):
    import liqmap
    b = liqmap.bias(df, need, edge)
    if trigger == "bias":
        sig = b
    elif trigger == "structure":
        st = structure_state(df, 24)
        sig = np.where((b != 0) & (st == b), b, 0)
    elif trigger == "sweep":
        up, down = sweep_events(df, 12)
        sig = hold_events(up & (b > 0), down & (b < 0), hold)
    else:
        raise ValueError(trigger)
    return _out(df, sig)


# ---------------------------------------------------------------
# 7-8. Open interest (only where the data exists; flat before)
# ---------------------------------------------------------------
def _oi(df):
    return df["oi"].values if "oi" in df else np.full(len(df), np.nan)


def oi_flush_events(df, q):
    def make():
        oi = pd.Series(_oi(df))
        d_oi = oi / oi.shift(1) - 1
        # "a lot" = among the lowest q of the last 90 days' hourly changes (past only)
        cut = d_oi.rolling(90 * 24, min_periods=30 * 24).quantile(q).shift(1)
        ret = df["close"].pct_change().values
        a_pct = (_atr(df) / df["close"].values)
        a_prev = np.concatenate([[np.nan], a_pct[:-1]])
        big = np.abs(ret) >= a_prev
        flush = (d_oi <= cut).values & big
        return flush & (ret < 0), flush & (ret > 0)      # long after forced selling, short after forced buying
    return _cached(df, ("flush", q), make)


def oi_flush(df, q, hold, with_trend=False, **_):
    up, down = oi_flush_events(df, q)
    return _out(df, hold_events(np.nan_to_num(up).astype(bool), np.nan_to_num(down).astype(bool),
                                hold, trend200(df) if with_trend else None))


def oi_trend(df, lookback, allow_short=True, **_):
    oi = pd.Series(_oi(df))
    d_oi = (oi / oi.shift(lookback) - 1).values
    d_px = (df["close"] / df["close"].shift(lookback) - 1).values
    sig = np.where((d_oi > 0) & (d_px > 0), 1, np.where((d_oi > 0) & (d_px < 0) & allow_short, -1, 0))
    sig[np.isnan(d_oi)] = 0
    return _out(df, sig)


# ---------------------------------------------------------------
# Confluence with doom_mix (trained like doom_mix: weights from the training part only)
# ---------------------------------------------------------------
def _mask(df, kind):
    """+1 = longs allowed, -1 = shorts allowed, 0 = none, 2 = both. For rows of df."""
    def make():
        n = len(df)
        if kind == "structure":
            return structure_state(df, 24)
        if kind == "oi":
            oi = pd.Series(_oi(df))
            grew = (oi / oi.shift(24) - 1).values
            return np.where(np.isnan(grew), 2, np.where(grew > 0, 2, 0))
        if kind == "funding":
            f = df["funding_rate"].replace(0.0, np.nan).ffill()      # last known funding rate
            hi = f.rolling(365 * 24, min_periods=90 * 24).quantile(0.95).shift(1)
            lo = f.rolling(365 * 24, min_periods=90 * 24).quantile(0.05).shift(1)
            crowd_long = (f > hi).values
            crowd_short = (f < lo).values
            return np.where(crowd_long, -1, np.where(crowd_short, 1, 2))
        if kind.startswith("f_"):                                # one of your 5 as a filter
            _, member, how = kind.split(":")
            v = five_vote(df, member, FILTER_MEMORY)
            return np.where(v == 0, 2, v) if how == "veto" else v
        raise ValueError(kind)
    return _cached(df, ("mask", kind), make)


_mix_cache = {}


def _doom_mix_once(df, fit_from, fit_to, pred_from, pred_to, p):
    """doom_mix is the slow part; every confluence uses the same doom_mix settings,
    so each one is trained once per window and reused."""
    from ensemble import doom_mix
    key = (id(df), len(df), fit_from, fit_to, pred_from, pred_to, tuple(sorted(p.items())))
    if key not in _mix_cache:
        if len(_mix_cache) > 4000:
            _mix_cache.clear()
        _mix_cache[key] = doom_mix(df, fit_from, fit_to, pred_from, pred_to, **p).values.astype(np.int8)
    return _mix_cache[key].astype(int)


def doom_mix_plus(df, fit_from, fit_to, pred_from, pred_to, confluence, **p):
    mix = _doom_mix_once(df, fit_from, fit_to, pred_from, pred_to, p)
    if confluence == "sweep":
        up, down = sweep_events(df, 24)
        up, down = up[pred_from:pred_to], down[pred_from:pred_to]
        sig = hold_events(up & (mix > 0), down & (mix < 0), 72)
        sig = np.where(np.sign(sig) == np.sign(mix), sig, 0)    # leave when doom_mix leaves
        return pd.Series(sig.astype(int))
    m = _mask(df, confluence)[pred_from:pred_to]
    ok = (m == 2) | (m == np.sign(mix))
    return pd.Series(np.where(ok, mix, 0).astype(int))


doom_mix_plus.trained = True
doom_mix_plus.horizon = 0


# ---------------------------------------------------------------
# YOUR 5 STRATEGIES, ALONE AND MIXED
#   The 5: blackbox (videos 1-2), va_trap (video 3), sniper (video 4),
#   liq_heatmap (your heatmap idea) and order blocks (your pick).
#   Alone: each runs with its own small grid (in IDEAS).
#   Mixed: all 26 combinations of 2 or more. For a mix, each member uses ONE
#   fixed setting, chosen before the test (the middle of its grid), so the
#   mixes don't multiply the settings. A member "points" long or short while
#   its own trade would be open, and for `memory` hours after (0 or 24).
#   The mix enters when ALL its members point the same way, and holds 48 h
#   unless the stop or target hits first.
#   Filters on the 1.5 setup (doom_mix_book2r): "agree" trades doom_mix only
#   while the member points the same way; "veto" blocks doom_mix only while
#   the member points the opposite way.
# ---------------------------------------------------------------
FIVE = {
    "blackbox": (blackbox, {"k": 12, "mode": "reclaim", "depth": 0.5, "wait": 24, "hold": 72}),
    "va_trap": (va_trap, {"max_trades": 2}),
    "sniper": (sniper, {"k": 12, "touches": 1, "with_bias": False, "hold": 48}),
    "liq_heatmap": (liq_heatmap, {"need": 3, "edge": 1.0, "trigger": "bias"}),
    "order_block": (smc_order_block, {"k": 12, "disp": 1.5, "valid": 48, "hold": 48, "with_trend": False}),
}
SHORT = {"blackbox": "bb", "va_trap": "va", "sniper": "sn", "liq_heatmap": "liq", "order_block": "ob"}
FILTER_MEMORY = 24
MIX_HOLD = 48


def five_vote(df, member, memory):
    """+1 / -1 while the member points long / short (plus `memory` hours after), else 0."""
    def make():
        func, p = FIVE[member]
        sig = pd.Series(np.sign(np.asarray(func(df, **p), dtype=float)))
        if memory > 0:
            sig = sig.replace(0.0, np.nan).ffill(limit=memory).fillna(0.0)
        return sig.values.astype(int)
    return _cached(df, ("vote", member, memory), make)


def five_mix(df, members, memory, **_):
    """members: names joined by "+", e.g. "blackbox+sniper"."""
    votes = np.vstack([five_vote(df, m, memory) for m in members.split("+")])
    agree = np.where((votes == 1).all(axis=0), 1, np.where((votes == -1).all(axis=0), -1, 0))
    prev = np.concatenate([[0], agree[:-1]])
    up, down = (agree == 1) & (prev != 1), (agree == -1) & (prev != -1)
    return _out(df, hold_events(up, down, MIX_HOLD))


def _five_mixes():
    import itertools
    out = {}
    for r in range(2, len(FIVE) + 1):
        for combo in itertools.combinations(FIVE, r):
            name = "five_" + "+".join(SHORT[m] for m in combo)
            out[name] = (five_mix, _grid({"members": ["+".join(combo)], "memory": [0, 24]}, STOP_MIX))
    return out


# ---------------------------------------------------------------
# Grids (kept small: every setting counts against us in the luck check)
# ---------------------------------------------------------------
def _grid(options, stops):
    import itertools
    keys = list(options)
    return [{**dict(zip(keys, v)), **s} for v in itertools.product(*options.values()) for s in stops]


IDEAS = {
    "smc_structure": (smc_structure, _grid({"k": [6, 24, 72], "allow_short": [True, False]}, STOP_TREND)),
    "smc_sweep": (smc_sweep, _grid({"k": [12, 48], "hold": [24, 72], "with_trend": [True, False]}, STOP_FIXED)),
    "smc_order_block": (smc_order_block, _grid({"k": [12, 24], "disp": [1.5, 2.5], "valid": [48, 168],
                                                "hold": [48], "with_trend": [True, False]}, STOP_FIXED[:1])),
    "smc_fvg": (smc_fvg, _grid({"min_gap": [0.3, 0.8], "valid": [24, 96], "hold": [24, 72],
                                "with_trend": [True, False]}, STOP_FIXED[:1])),
    "smc_supply_demand": (smc_supply_demand, _grid({"base_max": [0.5, 0.8], "disp": [1.5, 2.5], "valid": [168],
                                                    "hold": [48], "with_trend": [True, False]}, STOP_FIXED)),
    "smc_trendline": (smc_trendline, _grid({"k": [12, 48], "hold": [48, 168], "with_trend": [True, False]},
                                           STOP_TREND)),
    "blackbox": (blackbox, _grid({"k": [12, 48], "mode": ["reclaim", "failed"], "depth": [0.5, 1.0],
                                  "wait": [24], "hold": [72]}, STOP_BB)),
    "va_trap": (va_trap, _grid({"max_trades": [1, 2]}, STOP_VA)),
    "sniper": (sniper, _grid({"k": [12, 48], "touches": [1, 2], "with_bias": [True, False], "hold": [48]},
                             STOP_SNIPER)),
    "liq_heatmap": (liq_heatmap, _grid({"need": [3, 4], "edge": [1.0, 2.0],
                                        "trigger": ["bias", "structure", "sweep"]}, STOP_LIQ)),
    "oi_flush": (oi_flush, _grid({"q": [0.01, 0.03], "hold": [12, 48], "with_trend": [True, False]}, STOP_FIXED)),
    "oi_trend": (oi_trend, _grid({"lookback": [24, 72], "allow_short": [True, False]}, STOP_TREND)),
}


def confluence_grid(kind):
    import intraday
    base = intraday.variant_grid("doom_mix", "book at 2R", "guard off", "no cap")
    seen, out = set(), []
    for p in base:                                      # the 1.5 grid has duplicate pairs; keep one each
        key = tuple(sorted(p.items()))
        if key not in seen:
            seen.add(key)
            out.append({**p, "confluence": kind})
    return out


CONFLUENCE = {f"mix_{k}": (doom_mix_plus, confluence_grid(k)) for k in ("structure", "oi", "funding", "sweep")}
FIVE_MIXES = _five_mixes()                                   # 26 mixes of your 5
FILTERS = {f"book2r_{how}_{SHORT[m]}": (doom_mix_plus, confluence_grid(f"f_:{m}:{how}"))
           for m in FIVE for how in ("agree", "veto")
           if not (m == "liq_heatmap" and how == "veto")}     # your 5 as filters on the 1.5 setup
# (the heatmap always points one way once it has data, so its "veto" would equal "agree")
SETTINGS_COUNT = sum(len(g) for d in (IDEAS, CONFLUENCE, FIVE_MIXES, FILTERS) for _, g in d.values())


def register(strategies):
    """Add every 1.6 idea to the strategy list (only inside the 1.6 research run)."""
    strategies.update(IDEAS)
    strategies.update(CONFLUENCE)
    strategies.update(FIVE_MIXES)
    strategies.update(FILTERS)
