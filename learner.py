"""
learner.py  -  Doom Bot's daily learning (champion vs challenger).

Every day:
  1. Take the newest data (Binance history + Lighter candles up to the last hour).
  2. For every strategy that passed the full monthly test (the gate), re-pick its
     settings on data that ENDS 30 days ago, then score it on the last 30 days,
     which it has never seen. Do the same for the current champion's frozen settings.
  3. If something beats the champion on those 30 unseen days, it becomes the
     "challenger" and starts shadow paper trading from today.
  4. The challenger replaces the champion ONLY if, after at least MIN_SHADOW_DAYS
     of shadow trading on live candles, it has made more than the champion over
     the same days, still beats it on the 30 unseen days, and passes the same
     ETH check the monthly test uses.
  5. Every decision is written to results/learning.json (and shown on the
     dashboard), so each monthly release can say what was learned.

Between promotions the champion's settings never change. Nothing here can
skip the gate: a strategy that failed the full monthly test can't be promoted.
"""
import json
import os
from datetime import datetime, timezone

import pandas as pd

import config
from backtester import backtest
from strategies import STRATEGIES
from walkforward import latest_pick

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(config.RESULTS_DIR, "learning.json")
SUMMARY_FILE = os.path.join(config.RESULTS_DIR, "summary.json")
OOS_BARS = 30 * 24          # the last 30 days, never used for picking settings


def today():
    return datetime.now(timezone.utc).date().isoformat()


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            return json.load(f)
    return {"champion": None, "challenger": None, "last_run": None, "log": []}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    state["log"] = state["log"][-400:]
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2, default=str)


def gate():
    """Strategies that passed the full monthly test, and the monthly candidate."""
    if not os.path.exists(SUMMARY_FILE):
        return set(), None
    with open(SUMMARY_FILE) as f:
        s = json.load(f)
    passed = {n for n, r in s.get("strategies", {}).items() if r.get("verdict") == "EDGE"}
    passed |= set((s.get("research") or {}).get("passed", []))   # passed at its tested size (research.py)
    cand = s.get("candidate") or {}
    return passed, (cand if cand.get("is_candidate") else None)


def signal_for(df, name, settings, start, end):
    """Signal for rows [start, end) of df, with no peeking past each row."""
    func = STRATEGIES[name][0]
    if getattr(func, "trained", False):
        horizon = getattr(func, "horizon", 0)
        fit_from = max(0, start - horizon - config.TRAIN_DAYS * 24)
        return func(df, fit_from, start - horizon, start, end, **settings).reset_index(drop=True)
    return func(df, **settings).iloc[start:end].reset_index(drop=True)


def score(df, name, settings, start):
    """Backtest stats of a strategy on rows [start, end of data)."""
    part = df.iloc[start:].reset_index(drop=True)
    sig = signal_for(df, name, settings, start, len(df))
    return backtest(part, sig, **settings)["stats"]


def after_monthly_retest():
    """Called after run_all.py: keep the champion if it still passes, else use the new candidate."""
    state = load_state()
    passed, cand = gate()
    champ = state["champion"]
    if champ and champ["strategy"] in passed:
        msg = f"monthly re-test: champion {champ['strategy']} still passes, settings kept"
    elif cand:
        state["champion"] = {"strategy": cand["strategy"], "settings": cand["settings"], "since": today()}
        state["challenger"] = None
        msg = f"monthly re-test: champion is now {cand['strategy']} (passed BTC and ETH checks)"
    else:
        state["champion"], state["challenger"] = None, None
        msg = "monthly re-test: no strategy passes, so no champion (paper trading pauses)"
    state["log"].append({"date": today(), "decision": msg})
    save_state(state)
    print(msg)
    return state


def eth_passes(name):
    """The same last check the monthly test uses: does the strategy also work on ETH?"""
    try:
        import run_all
        r = run_all.eth_check(name)
        return r["verdict"] == "EDGE", f"ETH {r['verdict']}, Sharpe {r['out_of_sample']['sharpe']}"
    except Exception as e:
        return False, f"could not run: {e.__class__.__name__}"


def learn_daily(df):
    """One day of learning. df = full history up to the last closed candle."""
    state = load_state()
    passed, cand = gate()
    if state["champion"] is None and cand:
        state["champion"] = {"strategy": cand["strategy"], "settings": cand["settings"], "since": today()}
    champ = state["champion"]
    entry = {"date": today(), "data_until": str(df["time"].iloc[-1])}

    if not passed:
        entry["decision"] = "no strategy passes the monthly test, nothing to learn from"
        return _finish(state, entry)
    if len(df) < OOS_BARS + config.TRAIN_DAYS * 24:
        entry["decision"] = "not enough history yet"
        return _finish(state, entry)

    cut = len(df) - OOS_BARS
    train = df.iloc[:cut].reset_index(drop=True)
    scores = {}
    for name in sorted(passed):
        settings = latest_pick(train, name)
        if settings is None:
            continue
        s = score(df, name, settings, cut)
        scores[name] = {"settings": settings, "sharpe": s["sharpe"], "return_pct": s["net_return_pct"]}
    entry["last_30d_unseen"] = {n: {"sharpe": v["sharpe"], "return_pct": v["return_pct"]}
                                for n, v in scores.items()}
    champ_score = None
    if champ:
        c = score(df, champ["strategy"], champ["settings"], cut)
        champ_score = c["sharpe"]
        entry["champion"] = {"strategy": champ["strategy"], "sharpe_30d": c["sharpe"],
                             "return_30d_pct": c["net_return_pct"]}
    if not scores:
        entry["decision"] = "no gated strategy traded enough to score"
        return _finish(state, entry)

    def beats_champion(sharpe):
        return sharpe > 0 and (champ_score is None or sharpe > champ_score)

    # 1) an existing challenger keeps its frozen settings while it still beats the champion
    ch = state["challenger"]
    dropped = ""
    if ch:
        ch_oos = score(df, ch["strategy"], ch["settings"], cut)["sharpe"]
        entry["challenger_sharpe_30d"] = ch_oos
        if ch["strategy"] in passed and beats_champion(ch_oos):
            return _shadow_check(state, entry, df, ch, champ)
        dropped = f"Challenger {ch['strategy']} dropped (no longer beats the champion on unseen days). "
        state["challenger"] = ch = None

    # 2) otherwise the best fresh pick may become the new challenger
    best = max(scores, key=lambda n: scores[n]["sharpe"])
    b = scores[best]
    same_as_champ = champ and best == champ["strategy"] and b["settings"] == champ["settings"]
    if same_as_champ or not beats_champion(b["sharpe"]):
        entry["decision"] = dropped + "Champion kept: nothing beat it on the last 30 unseen days."
        return _finish(state, entry)
    state["challenger"] = {"strategy": best, "settings": b["settings"], "since": today(),
                           "since_bar": str(df["time"].iloc[-1])}
    entry["decision"] = (dropped + f"New challenger {best} (Sharpe {b['sharpe']} on unseen days vs "
                         f"champion {champ_score}); shadow trading starts today.")
    return _finish(state, entry)


def _shadow_check(state, entry, df, ch, champ):
    """Has the challenger shadow-traded long enough, and did it win?"""
    best = ch["strategy"]
    start = int((df["time"] <= pd.Timestamp(ch["since_bar"])).sum())
    days = (len(df) - start) / 24
    if days < config.MIN_SHADOW_DAYS:
        entry["decision"] = f"Challenger {best} still ahead; shadow trading day {days:.0f} of {config.MIN_SHADOW_DAYS}."
        return _finish(state, entry)
    ch_shadow = score(df, best, ch["settings"], start)
    champ_shadow = score(df, champ["strategy"], champ["settings"], start) if champ else None
    entry["shadow"] = {"days": round(days), "challenger_return_pct": ch_shadow["net_return_pct"],
                       "champion_return_pct": champ_shadow["net_return_pct"] if champ_shadow else None}
    won = champ_shadow is None or ch_shadow["net_return_pct"] > champ_shadow["net_return_pct"]
    if not won:
        entry["decision"] = f"Challenger {best} lost the shadow test; champion kept."
        state["challenger"] = None
        return _finish(state, entry)
    eth_ok, eth_note = eth_passes(best)
    entry["shadow"]["eth_check"] = eth_note
    if not eth_ok:
        entry["decision"] = f"Challenger {best} won the shadow test but failed the ETH check ({eth_note}); champion kept."
        state["challenger"] = None
        return _finish(state, entry)
    state["champion"] = {"strategy": best, "settings": ch["settings"], "since": today()}
    state["challenger"] = None
    state.setdefault("promotions", []).append({"date": today(), "strategy": best, "settings": ch["settings"]})
    entry["decision"] = (f"PROMOTED {best}: beat the champion on unseen days, in {days:.0f} days "
                         f"of shadow trading, and on ETH.")
    return _finish(state, entry)


def _finish(state, entry):
    state["last_run"] = today()
    state["log"].append(entry)
    save_state(state)
    print("Daily learning:", entry["decision"])
    return state


def due():
    return load_state().get("last_run") != today()


if __name__ == "__main__":
    import data
    learn_daily(data.full_history())
