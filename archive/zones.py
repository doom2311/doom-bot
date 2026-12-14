"""
zones.py  -  supply and demand zones (Doom Bot 1.7).

The rules come from the zone video you sent (TradingLab, "The ULTIMATE
Supply & Demand Guide"), with the defaults we agreed where the video says
nothing:

  1. A SHARP move: price moves at least 1.5 ATR within 2 4-hour candles.
  2. The move must BREAK STRUCTURE: a 4H close beyond the latest confirmed
     4H swing high (for a move up) or swing low (for a move down).
  3. The zone is the last opposite-coloured candle before the move:
        demand (GREEN, we buy there)  = last red candle before a sharp move up
        supply (RED, we sell there)   = last green candle before a sharp move down
     The zone runs from that candle's low to its high (wicks included).
  4. Entry: the first time price comes back to the zone (checked on 15-minute
     candles, or on 1-minute candles when you have them).
     A zone is USED UP after its first touch, trade or no trade.
  5. Stop-loss just past the far edge of the zone (0.1 ATR beyond it).
     Target: the end of the move (the highest high since the zone formed for
     demand, the lowest low for supply).
  6. Optional filters from the video's tips (tested on and off):
        slow : price must come back slowly (at least 3 4H candles after the
               move's end, and the last 2 4H candles were not a sharp move)
        fvg  : a fair value gap right after the zone candle

Leverage (your rule): each trade risks RISK % of the account between entry
and stop. Leverage = risk / stop distance, never above 30x. If the stop is so
far away that even 5x would risk more than RISK %, the trade is SKIPPED
(min_lev = 5). Setting min_lev = 0 turns that rule off.

Nothing here sends orders. It only reads candles.
"""
import math

import numpy as np
import pandas as pd

import config
from indicators import atr

ZONE_MINUTES = 240        # zones are drawn on 4-hour candles (15 = 15-minute zones)
MOVE_ATR = 1.5            # a sharp move is at least 1.5 ATR ...
MOVE_BARS = 2             # ... within 2 candles
SWING_K = 3               # a 4H swing needs 3 candles on each side
LOOKBACK = 10             # how far back (4H candles) to look for the zone candle
MAX_AGE_CANDLES = 180    # an untouched zone is forgotten after 180 zone candles
                          # (30 days for 4H zones, 45 hours for 15-minute zones)
STOP_BUFFER_ATR = 0.1     # stop sits 0.1 ATR past the zone
MIN_RR = 1.0              # skip a trade whose target is closer than its stop
RISK_PCT = 2.0            # default risk per zone trade (agreed for this test)
MIN_LEVERAGE = 5.0        # your rule: skip trades that would need less than 5x
MAX_LEVERAGE = 30.0       # your rule: never above 30x


# ---------------------------------------------------------------
# Candles
# ---------------------------------------------------------------
def resample(df, minutes=ZONE_MINUTES):
    """Turn finer candles into bigger ones (4h by default). Time = candle start (UTC)."""
    d = df.set_index("time")
    rule = f"{minutes}min"
    out = pd.DataFrame({
        "open": d["open"].resample(rule).first(),
        "high": d["high"].resample(rule).max(),
        "low": d["low"].resample(rule).min(),
        "close": d["close"].resample(rule).last(),
    }).dropna().reset_index()
    # drop the last candle if it is not finished yet
    step = df["time"].diff().median() if len(df) > 1 else pd.Timedelta(hours=1)
    last_end = out["time"].iloc[-1] + pd.Timedelta(minutes=minutes)
    if df["time"].iloc[-1] + step < last_end:
        out = out.iloc[:-1]
    return out.reset_index(drop=True)


def swing_levels(h4, k=SWING_K):
    """
    For every 4H candle i: the latest swing high and swing low that are already
    CONFIRMED at candle i (a swing at j is known only at j + k). No peeking.
    """
    h, lo = h4["high"].values, h4["low"].values
    n = len(h)
    hmax = pd.Series(h).rolling(2 * k + 1, center=True).max().values
    lmin = pd.Series(lo).rolling(2 * k + 1, center=True).min().values
    sh, sl = np.full(n, np.nan), np.full(n, np.nan)
    cur_h = cur_l = np.nan
    for i in range(n):
        j = i - k
        if j >= k:
            if h[j] == hmax[j]:
                cur_h = h[j]
            if lo[j] == lmin[j]:
                cur_l = lo[j]
        sh[i], sl[i] = cur_h, cur_l
    return sh, sl


# ---------------------------------------------------------------
# Finding zones
# ---------------------------------------------------------------
def zone_id(side, candle_time):
    """A fixed name for a zone, so an edit or delete sticks after a recalculation."""
    kind = "D" if side == 1 else "S"
    return f"{kind}-{pd.Timestamp(candle_time).strftime('%Y%m%d%H%M')}"


def find_zones(df, move_atr=MOVE_ATR, move_bars=MOVE_BARS, k=SWING_K, minutes=ZONE_MINUTES):
    """
    df: candles finer than the zone timeframe (1h for 4H zones, 1m for 15m zones). Returns a list of zones, oldest first. Each zone:
      id, side (+1 demand, -1 supply), bottom, top, candle_time (start of the
      zone candle), born (when the zone is known = close of the candle that
      broke structure), extreme / extreme_time (end of the move so far),
      fvg (fair value gap right after the zone candle), atr (4H ATR at birth)
    """
    h4 = resample(df, minutes)
    if len(h4) < 30:
        return []
    o, h, lo, c = (h4[x].values for x in ("open", "high", "low", "close"))
    t = h4["time"].values
    a = atr(h4).values
    sh, sl = swing_levels(h4, k)
    zones, seen = [], set()
    for i in range(move_bars, len(c)):
        ai = a[i - 1]
        if not ai > 0:
            continue
        for side in (1, -1):
            level = sh[i] if side == 1 else sl[i]
            if np.isnan(level):
                continue
            moved = (c[i] - c[i - move_bars]) * side >= move_atr * ai          # sharp move
            broke = (c[i] - level) * side > 0 and (c[i - 1] - level) * side <= 0  # BOS on this candle
            if not (moved and broke):
                continue
            # last opposite-coloured candle before the move
            j = None
            for x in range(i - 1, max(i - LOOKBACK, 0) - 1, -1):
                if (c[x] - o[x]) * side < 0:
                    j = x
                    break
            if j is None:
                continue
            bottom, top = float(lo[j]), float(h[j])
            # price must have left the zone cleanly (no candle after it went past its far edge)
            after = slice(j + 1, i + 1)
            if side == 1 and lo[after].min() < bottom:
                continue
            if side == -1 and h[after].max() > top:
                continue
            zid = zone_id(side, t[j])
            if zid in seen:
                continue
            seen.add(zid)
            if side == 1:
                ext_i = j + 1 + int(np.argmax(h[after]))
                extreme = float(h[ext_i])
            else:
                ext_i = j + 1 + int(np.argmin(lo[after]))
                extreme = float(lo[ext_i])
            fvg = False
            if j + 2 <= i:
                fvg = bool(lo[j + 2] > h[j]) if side == 1 else bool(h[j + 2] < lo[j])
            zones.append({
                "id": zid, "side": side, "bottom": bottom, "top": top,
                "candle_time": pd.Timestamp(t[j]).tz_localize("UTC") if pd.Timestamp(t[j]).tzinfo is None else pd.Timestamp(t[j]),
                "born": pd.Timestamp(t[i]) + pd.Timedelta(minutes=minutes),
                "extreme": extreme, "extreme_time": pd.Timestamp(t[ext_i]) + pd.Timedelta(minutes=minutes),
                "fvg": fvg, "atr": float(ai), "source": "bot", "minutes": minutes,
            })
    for z in zones:
        for key in ("born", "extreme_time"):
            if z[key].tzinfo is None:
                z[key] = z[key].tz_localize("UTC")
    return zones


def zone_to_json(z):
    """Zone as plain JSON (for the dashboard)."""
    out = dict(z)
    for key in ("candle_time", "born", "extreme_time"):
        if key in out and out[key] is not None:
            out[key] = pd.Timestamp(out[key]).isoformat()
    return out


# ---------------------------------------------------------------
# Trading the zones (backtest and forward test use the same code)
# ---------------------------------------------------------------
def leverage_for(stop_frac, risk_pct=RISK_PCT, min_lev=MIN_LEVERAGE, max_lev=MAX_LEVERAGE):
    """
    Leverage from risk: risk_pct of the account is lost if the stop is hit.
    Returns 0 if the trade must be skipped (needs less than min_lev).
    Liquidation must stay at least 20 % farther away than the stop.
    """
    if stop_frac <= 0:
        return 0.0
    lev = (risk_pct / 100) / stop_frac
    if min_lev and lev < min_lev:
        return 0.0
    safe = 1 / (stop_frac * 1.2 + config.MAINTENANCE_MARGIN)
    return float(min(lev, max_lev, safe))


def _sharp_return(h4c, a4, idx, side, move_atr=MOVE_ATR, bars=MOVE_BARS):
    """True if the last `bars` finished 4H candles moved sharply TOWARD the zone."""
    if idx - bars < 0:
        return False
    move = (h4c[idx] - h4c[idx - bars]) * side      # negative = toward the zone
    return a4[idx] > 0 and -move >= move_atr * a4[idx]


def _np(t):
    """Any time -> numpy datetime64 in UTC (no time zone attached)."""
    t = pd.Timestamp(t)
    if t.tzinfo is not None:
        t = t.tz_convert("UTC").tz_localize(None)
    return np.datetime64(t, "ns")


def _first(mask, lo, hi):
    """First index in [lo, hi) where mask is True, or -1."""
    if hi <= lo:
        return -1
    k = int(np.argmax(mask[lo:hi]))
    return lo + k if mask[lo + k] else -1


def simulate(zones, fine, hourly, risk_pct=RISK_PCT, min_lev=MIN_LEVERAGE,
             max_lev=MAX_LEVERAGE, slow=False, fvg=False, cost=None,
             start=None, min_rr=MIN_RR, cost_multiplier=1.0, versions=None, minutes=ZONE_MINUTES,
             off_times=None, risk_scale=None):
    """
    Trade the zones on `fine` candles (15m, 1m or 1h; columns time/open/high/low/close).
      hourly   : the 1h candles (for the 4H "slow return" filter and funding)
      start    : only take trades from this time
      versions : your dashboard edits, {zone id: [(from_time, bottom, top), ...]}
                 with bottom = None meaning "you deleted it from this time on".
                 Edits only count from the moment you made them (no rewriting history).
      off_times: [(from, to), ...] when your Zones switch was off: no new trades then.
      risk_scale: [(from, to, scale), ...] from the Decider agent: 1 = normal risk,
                 0.5 = half risk, 0 = stand aside (no new trades). Default: always 1.
    One position at a time; a zone is used up at its first touch.
    Returns (equity Series, trades DataFrame, info dict).
    """
    if cost is None:
        from backtester import cost_per_side
        cost = cost_per_side(hourly, "1h")
    cost *= cost_multiplier
    h4 = resample(fine if minutes < 60 else hourly, minutes)      # zone-timeframe candles
    h4t = h4["time"].values.astype("datetime64[ns]")
    h4c = h4["close"].values
    a4 = atr(h4).values
    cum_f = None
    if "funding_rate" in hourly:
        cum_f = pd.Series(hourly["funding_rate"].fillna(0).values.cumsum(),
                          index=hourly["time"].values.astype("datetime64[ns]"))

    ft = fine["time"].values.astype("datetime64[ns]")
    fo, fh, fl, fc = (fine[x].values.astype(float) for x in ("open", "high", "low", "close"))
    n = len(ft)
    start64 = _np(start) if start is not None else ft[0]
    max_age = np.timedelta64(MAX_AGE_CANDLES * minutes, "m")
    info = {"zones": 0, "touched": 0, "leverage_under_min": 0, "reward_too_small": 0,
            "fast_return": 0, "no_gap": 0, "gapped_through": 0, "busy": 0, "deleted_by_you": 0,
            "zones_switched_off": 0, "agents_stand_aside": 0}
    offs = [(_np(a), _np(b) if b is not None else np.datetime64("2262-01-01")) for a, b in (off_times or [])]
    scales = [(_np(a), _np(b) if b is not None else np.datetime64("2262-01-01"), float(k))
              for a, b, k in (risk_scale or [])]

    # 1) every zone's first touch (each version of an edited zone is checked in its own time span)
    events = []
    for z in zones:
        born = _np(z["born"])
        end = born + max_age
        vers = (versions or {}).get(z["id"]) or [(z["born"], z["bottom"], z["top"])]
        vers = sorted(((_np(t), b, tp) for t, b, tp in vers), key=lambda v: v[0])
        if vers[0][0] > born and z.get("source", "bot") == "bot":
            vers = [(born, z["bottom"], z["top"])] + vers
        info["zones"] += 1
        hit = None
        for k, (t0, bottom, top) in enumerate(vers):
            t1 = vers[k + 1][0] if k + 1 < len(vers) else end
            lo_i = int(np.searchsorted(ft, max(t0, born)))
            hi_i = int(np.searchsorted(ft, min(t1, end)))
            if bottom is None:
                info["deleted_by_you"] += 1
                break
            mask = (fl <= top) if z["side"] == 1 else (fh >= bottom)
            i = _first(mask, lo_i, hi_i)
            if i >= 0:
                hit = (i, bottom, top)
                break
        if hit is None:
            continue
        i, bottom, top = hit
        b_i = int(np.searchsorted(ft, born))
        ext, ext_t = z["extreme"], _np(z["extreme_time"])
        if i > b_i:
            seg = fh[b_i:i] if z["side"] == 1 else fl[b_i:i]
            k = int(np.argmax(seg)) if z["side"] == 1 else int(np.argmin(seg))
            if (seg[k] - ext) * z["side"] > 0:
                ext, ext_t = float(seg[k]), ft[b_i + k]
        events.append((i, z, bottom, top, ext, ext_t))
    events.sort(key=lambda e: e[0])

    # 2) walk through the touches in time order
    trades, busy_until = [], -1
    for i, z, bottom, top, ext, ext_t in events:
        if ft[i] < start64:
            continue
        info["touched"] += 1
        if any(a <= ft[i] < b for a, b in offs):
            info["zones_switched_off"] += 1
            continue
        if i <= busy_until:
            info["busy"] += 1
            continue
        scale = min([k for a, b, k in scales if a <= ft[i] < b] or [1.0])
        if scale <= 0:
            info["agents_stand_aside"] += 1
            continue
        r_pct = risk_pct * scale
        side = z["side"]
        edge, far = (top, bottom) if side == 1 else (bottom, top)
        entry = edge
        if (fo[i] - edge) * side < 0:                        # opened inside or past the zone
            if (fo[i] - far) * side < 0:
                info["gapped_through"] += 1
                continue
            entry = fo[i]
        stop = far - side * STOP_BUFFER_ATR * z.get("atr", 0.0)
        risk = abs(entry - stop)
        reward = (ext - entry) * side
        if risk <= 0 or reward <= 0 or reward < min_rr * risk:
            info["reward_too_small"] += 1
            continue
        if fvg and not z.get("fvg", False):
            info["no_gap"] += 1
            continue
        if slow:
            idx = int(np.searchsorted(h4t, ft[i] - np.timedelta64(minutes, "m"), side="right")) - 1
            if (ft[i] - ext_t) < np.timedelta64(3 * minutes, "m") or _sharp_return(h4c, a4, idx, side):
                info["fast_return"] += 1
                continue
        stop_frac = risk / entry
        lev = leverage_for(stop_frac + 2 * cost, r_pct, min_lev, max_lev)
        if lev <= 0:
            info["leverage_under_min"] += 1
            continue
        # exit: stop from this candle on, target from the next candle on (careful choice)
        hit_stop = (fl <= stop) if side == 1 else (fh >= stop)
        hit_tgt = (fh >= ext) if side == 1 else (fl <= ext)
        js = _first(hit_stop, i, n)
        jt = _first(hit_tgt, i + 1, n)
        if js >= 0 and (jt < 0 or js <= jt):
            j, reason = js, ("stop (same candle)" if js == i else "stop")
            px = stop if js == i else ((min(stop, fo[js]) if side == 1 else max(stop, fo[js])))
        elif jt >= 0:
            j, reason = jt, "target"
            px = ext if (fo[jt] - ext) * side < 0 else fo[jt]
        else:
            j, reason, px = n - 1, "still open", fc[n - 1]
        f = 0.0
        if cum_f is not None:
            a_ = cum_f.asof(ft[i])
            b_ = cum_f.asof(ft[j])
            f = 0.0 if (pd.isna(a_) or pd.isna(b_)) else float(b_ - a_) * side
        move = (px - entry) / entry * side
        ret = max(lev * (move - 2 * cost - f), -1.0)
        trades.append({
            "zone": z["id"], "source": z.get("source", "bot"), "side": side,
            "entry_time": pd.Timestamp(ft[i]).tz_localize("UTC"), "entry": float(entry),
            "stop": float(stop), "target": float(ext),
            "exit_time": pd.Timestamp(ft[j]).tz_localize("UTC"), "exit": float(px), "reason": reason,
            "leverage": round(lev, 2), "stop_pct": round(stop_frac * 100, 3),
            "rr": round(reward / risk, 2), "pnl": ret, "r": ret / (r_pct / 100),
            "risk_pct": r_pct,
            "slip_r": ((stop - px) * side / entry * lev) / (r_pct / 100) if reason.startswith("stop") else 0.0,
            "cost_r": lev * 2 * cost / (r_pct / 100), "i": i, "j": j})
        busy_until = j

    # 3) account value over time (an open trade is marked at each candle's close)
    curve = np.ones(n)
    equity = 1.0
    last = 0
    for t in trades:
        i, j = t["i"], t["j"]
        curve[last:i] = equity
        unreal = t["leverage"] * ((fc[i:j] - t["entry"]) / t["entry"] * t["side"] - 0.0)
        curve[i:j] = equity * (1 + np.maximum(unreal, -1.0))
        if t["reason"] != "still open":
            equity *= 1 + t["pnl"]
            last = j
        else:
            last = n
            curve[j:] = curve[j - 1] if j > i else equity
    curve[last:] = equity
    eq = pd.Series(curve, index=pd.to_datetime(ft).tz_localize("UTC"))
    eq = eq[eq.index >= pd.Timestamp(start64).tz_localize("UTC")]
    tr = pd.DataFrame(trades).drop(columns=["i", "j"], errors="ignore")
    if len(tr) and (tr["reason"] == "still open").any():
        info["open_now"] = tr[tr["reason"] == "still open"].iloc[-1].to_dict()
        tr = tr[tr["reason"] != "still open"].reset_index(drop=True)
    return eq, tr, info


def open_position_info(info):
    """The trade still open at the end of a simulation, if any (for the dashboard)."""
    p = info.get("open_now")
    if not p:
        return None
    return {k: (v.isoformat() if isinstance(v, pd.Timestamp) else v) for k, v in p.items()}


def nearest(zones, price, now, n=3):
    """The untouched zones closest to the price (for the Technical agent)."""
    now = pd.Timestamp(now)
    live = [z for z in zones if z["born"] <= now
            and now - z["born"] <= pd.Timedelta(minutes=MAX_AGE_CANDLES * z.get("minutes", ZONE_MINUTES))]
    dem = sorted([z for z in live if z["side"] == 1 and z["top"] < price], key=lambda z: price - z["top"])[:n]
    sup = sorted([z for z in live if z["side"] == -1 and z["bottom"] > price], key=lambda z: z["bottom"] - price)[:n]
    return dem, sup


def untouched(zones, df, now=None):
    """
    Zones that price has not come back to yet (what the chart shows).
    df: 1h (or finer) candles up to now.
    """
    out = []
    t = df["time"]
    for z in zones:
        after = df[t >= z["born"]]
        if len(after) == 0:
            out.append(z)
            continue
        hit = (after["low"] <= z["top"]).any() if z["side"] == 1 else (after["high"] >= z["bottom"]).any()
        age = (t.iloc[-1] - z["born"]) if len(t) else pd.Timedelta(0)
        if not hit and age <= pd.Timedelta(minutes=MAX_AGE_CANDLES * z.get("minutes", ZONE_MINUTES)):
            out.append(z)
    return out
