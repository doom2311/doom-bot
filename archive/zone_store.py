"""
zone_store.py  -  your zone edits from the dashboard, saved on disk (Doom Bot 1.7).

What you do on the chart is written to results/zones_user.json as a list of
dated actions, never overwritten:
    add     you drew a new zone
    edit    you dragged an edge of a zone (the bot's or yours)
    delete  you removed a zone: the bot forgets it, and a recalculation can
            never bring it back (the zone's name is fixed by its candle time)
Plus the Zones on/off switch.

Each edit counts only FROM THE MOMENT you made it. The zone paper test uses
the zone as it was at each moment, so an edit never rewrites the past.

Nothing here sends orders.
"""
import json
import os
import threading
import time

import numpy as np
import pandas as pd

import config
import zones

FILE = os.path.join(config.RESULTS_DIR, "zones_user.json")
_lock = threading.Lock()
TIMEFRAMES = (240, 15)          # 4H zones and 15-minute zones


# ---------------------------------------------------------------
# Reading and writing the file
# ---------------------------------------------------------------
def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            s = json.load(f)
    except (OSError, ValueError):
        s = {}
    s.setdefault("zones_on", True)
    s.setdefault("log", [])
    return s


def _save(s):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, FILE)                     # all or nothing, even if the laptop dies mid-write


def _now():
    return pd.Timestamp.now(tz="UTC").isoformat()


def _clean_price(x):
    x = float(x)
    if not np.isfinite(x) or x <= 0:
        raise ValueError("price must be a positive number")
    return x


def _ids(coin):
    """{zone id: last action} for this coin (to check that an edit names a real zone)."""
    out = {}
    for a in load()["log"]:
        if a.get("coin") == coin:
            out[a["id"]] = a
    return out


def set_on(flag):
    with _lock:
        s = load()
        if s["zones_on"] != bool(flag):
            s["log"].append({"time": _now(), "action": "on" if flag else "off", "coin": "*", "id": "*"})
        s["zones_on"] = bool(flag)
        _save(s)
    return True, "Zones are " + ("on: the zone paper test trades them." if flag else
                                 "off: the zone paper test takes no new zone trades.")


def add(coin, side, bottom, top, minutes=240):
    """You drew a new zone. side: 1 = demand (green, long), -1 = supply (red, short)."""
    side = 1 if int(side) == 1 else -1
    bottom, top = sorted((_clean_price(bottom), _clean_price(top)))
    if top / bottom > 1.2:
        return False, "That zone is more than 20 % tall; draw a tighter one.", None
    zid = f"U{'D' if side == 1 else 'S'}-{int(time.time() * 1000)}"
    with _lock:
        s = load()
        s["log"].append({"time": _now(), "action": "add", "coin": coin, "id": zid, "side": side,
                         "bottom": bottom, "top": top, "minutes": int(minutes)})
        _save(s)
    return True, f"Added your {'demand' if side == 1 else 'supply'} zone.", zid


def edit(coin, zid, bottom, top, side=None, minutes=240):
    bottom, top = sorted((_clean_price(bottom), _clean_price(top)))
    if top / bottom > 1.2:
        return False, "That zone is more than 20 % tall; draw a tighter one."
    with _lock:
        s = load()
        last = [a for a in s["log"] if a.get("coin") == coin and a["id"] == zid]
        if last and last[-1]["action"] == "delete":
            return False, "That zone was deleted."
        s["log"].append({"time": _now(), "action": "edit", "coin": coin, "id": str(zid),
                         "bottom": bottom, "top": top, "side": side, "minutes": int(minutes)})
        _save(s)
    return True, "Zone changed. The bot uses the new edges from now on."


def delete(coin, zid):
    with _lock:
        s = load()
        s["log"].append({"time": _now(), "action": "delete", "coin": coin, "id": str(zid)})
        _save(s)
    return True, "Zone deleted. The bot has forgotten it, and it will not come back."


# ---------------------------------------------------------------
# What the bot uses
# ---------------------------------------------------------------
def versions(coin, log=None):
    """
    {zone id: [(from_time, bottom, top), ...]} for zones.simulate.
    bottom None means deleted from that time on.
    """
    out = {}
    for a in (load()["log"] if log is None else log):
        if a.get("coin") != coin:
            continue
        t = pd.Timestamp(a["time"])
        if a["action"] in ("add", "edit"):
            out.setdefault(a["id"], []).append((t, a["bottom"], a["top"]))
        elif a["action"] == "delete":
            out.setdefault(a["id"], []).append((t, None, None))
    return out


def off_times(log=None):
    """[(from, to), ...] when the Zones switch was off (to = None: still off)."""
    out, start = [], None
    for a in (load()["log"] if log is None else log):
        if a["action"] == "off" and start is None:
            start = pd.Timestamp(a["time"])
        elif a["action"] == "on" and start is not None:
            out.append((start, pd.Timestamp(a["time"])))
            start = None
    if start is not None:
        out.append((start, None))
    return out


def your_zones(coin, candles, minutes=240, log=None):
    """
    The zones you drew, as zone dicts the simulator understands.
    Their target is the far end of the last move: the highest high of the
    7 days before you drew a demand zone (lowest low for supply).
    candles: 1h (or finer) candles covering those days.
    """
    out = []
    t = candles["time"]
    for a in (load()["log"] if log is None else log):
        if a.get("coin") != coin or a["action"] != "add" or int(a.get("minutes", 240)) != minutes:
            continue
        born = pd.Timestamp(a["time"])
        before = candles[(t < born) & (t >= born - pd.Timedelta(days=7))]
        if len(before):
            ext = float(before["high"].max()) if a["side"] == 1 else float(before["low"].min())
            ext_t = before["time"].iloc[int(np.argmax(before["high"].values) if a["side"] == 1
                                            else np.argmin(before["low"].values))]
        else:
            ext, ext_t = (a["top"] * 1.03, born) if a["side"] == 1 else (a["bottom"] * 0.97, born)
        h = zones.resample(candles[t < born], minutes) if len(candles[t < born]) > 40 else None
        a_ = 0.0
        if h is not None and len(h) > 15:
            from indicators import atr
            a_ = float(atr(h).iloc[-1])
        out.append({"id": a["id"], "side": a["side"], "bottom": a["bottom"], "top": a["top"],
                    "candle_time": born, "born": born, "extreme": ext, "extreme_time": ext_t,
                    "fvg": True, "atr": a_ if np.isfinite(a_) else 0.0, "source": "you", "minutes": minutes})
    return out


def all_zones(coin, candles, minutes=240, fine=None):
    """Bot zones + your zones (before edits). fine: 15m/1m candles for 15m zones."""
    src = fine if (minutes < 60 and fine is not None) else candles
    return zones.find_zones(src, minutes=minutes) + your_zones(coin, candles, minutes)


def for_chart(coin, candles, minutes=240, fine=None, now=None):
    """
    The zones to draw: still untouched and not deleted, with your edges applied.
    candles: recent 1h candles (for 15m zones also pass 15m candles as fine).
    """
    now = pd.Timestamp(now) if now is not None else max(candles["time"].iloc[-1], pd.Timestamp.now(tz="UTC"))
    vers = versions(coin)
    src = fine if (minutes < 60 and fine is not None) else candles
    out = []
    for z in all_zones(coin, candles, minutes, fine):
        if z["born"] > now or now - z["born"] > pd.Timedelta(minutes=zones.MAX_AGE_CANDLES * minutes):
            continue
        spans = [(z["born"], z["bottom"], z["top"])] if z["source"] == "bot" else []
        spans += [s_ for s_ in vers.get(z["id"], []) if s_[0] >= z["born"]]
        if not spans or spans[-1][1] is None:
            continue                                  # you deleted it
        used = False
        for k, (t0, b, tp) in enumerate(spans):       # each version only in its own time span
            t1 = spans[k + 1][0] if k + 1 < len(spans) else now + pd.Timedelta(days=1)
            seg = src[(src["time"] >= t0) & (src["time"] < t1)]
            if (seg["low"] <= tp).any() if z["side"] == 1 else (seg["high"] >= b).any():
                used = True                           # first touch already happened
                break
        if used:
            continue
        z = dict(z)
        z["bottom"], z["top"] = spans[-1][1], spans[-1][2]
        if z["source"] == "bot" and len(spans) > 1:
            z["source"] = "edited"
        out.append(zones.zone_to_json(z))
    return out
