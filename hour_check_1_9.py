"""
hour_check_1_9.py  -  does the published "Bitcoin late-evening hours" rule still work?  (optional)

The rule (Padysak and Vojtko, "Seasonality, Trend-following, and Mean reversion in
Bitcoin", SSRN 4081000, data up to 3 Feb 2022):
    buy BTC at 22:00 UTC, sell at 00:00 UTC, every day. Out of the market otherwise.
The paper reported about 33 % a year with a Sharpe of 1.58 (2015 to 2021, no costs).

Why test it: the rule was fixed and published in 2022, so every day AFTER the paper's
data ends is a fair, untouched test. Nothing here is tuned. On Lighter there is no
trading fee, so only the spread and slippage count, which is the best case for a
rule that trades every day.

What it reports, for BTC (and ETH, SOL for comparison):
  * the paper's own years, the years after the paper, and the last 12 months
  * at 0, 1, 2 and 4 basis points of spread/slippage per side (1 bp = 0.01 %)
  * where 22:00 ranks among all 24 possible 2-hour windows after the paper
    (if 22:00 is not near the top, the "special hours" were luck or have faded)

Pass rule, written before seeing any result:
  after-paper Sharpe at 2 bp >= 0.8, its t-stat >= 2, the last 12 months above 0,
  and 22:00 in the top 3 of the 24 windows after the paper. Anything else = faded.
It is one more setting tried (939 in all), too few to move the luck bar.

    python hour_check_1_9.py              (your downloaded hourly data)
    python hour_check_1_9.py --synthetic  (fake data with a planted effect that fades;
                                           checks the script, says nothing about markets)

Saves results/hour_check_1_9.json. Reads prices only: no orders, no keys.
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd

import config
import panel

PAPER_END = pd.Timestamp("2022-02-03", tz="UTC")   # last day of the paper's data
START_HOUR = 22                                     # buy at 22:00 UTC
HOLD_HOURS = 2                                      # sell at 00:00 UTC
COSTS_BP = [0, 1, 2, 4]                             # spread + slippage per side
COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
OUT = os.path.join(config.RESULTS_DIR, "hour_check_1_9.json")


def window_pnl(ret, funding, start_hour, hold=HOLD_HOURS, cost_bp=0.0):
    """Daily profit of 'long from start_hour for `hold` hours', one coin, 1x size.
    Our hourly rows are stamped with the hour's START (Binance open time), and ret[t]
    is that hour's move, so the 22:00 to 23:00 move is the row stamped 22:00.
    Returns a daily series (one number per day the window was traded)."""
    hours = [(start_hour + k) % 24 for k in range(hold)]       # rows that hold the moves
    inside = ret.index.hour.isin(hours)
    r = ret.where(inside)
    f = funding.where(inside).fillna(0.0)
    pnl_h = (r - f).dropna()
    # group the hours of one trade together: label each by the day the trade started
    trade_day = (pnl_h.index - pd.Timedelta(hours=start_hour)).floor("1D")
    daily = pnl_h.groupby(trade_day).sum()
    return daily - 2 * cost_bp / 10000.0                       # pay the cost in and out


def stats(daily):
    """Plain numbers for one daily profit series."""
    n = len(daily)
    if n < 30:
        return None
    mu, sd = daily.mean(), daily.std()
    sharpe = mu / sd * math.sqrt(365) if sd > 0 else 0.0
    eq = (1 + daily).cumprod()
    return {"days": n,
            "yearly_return_pct": round(((eq.iloc[-1]) ** (365 / n) - 1) * 100, 2),
            "sharpe": round(sharpe, 2),
            "t_stat": round(mu / sd * math.sqrt(n), 2) if sd > 0 else 0.0,
            "worst_drop_pct": round((eq / eq.cummax() - 1).min() * 100, 2),
            "days_up_pct": round((daily > 0).mean() * 100, 1)}


def check_coin(h, coin):
    ret, fund = h["ret"][coin], h["funding"][coin]
    if ret.dropna().empty:
        return None
    end = ret.dropna().index[-1]
    periods = {"paper years (to Feb 2022)": (None, PAPER_END),
               "after the paper": (PAPER_END, None),
               "last 12 months": (end - pd.Timedelta(days=365), None)}
    out = {"periods": {}}
    for cost in COSTS_BP:
        d = window_pnl(ret, fund, START_HOUR, cost_bp=cost)
        for name, (a, b) in periods.items():
            part = d
            if a is not None:
                part = part[part.index > a]
            if b is not None:
                part = part[part.index <= b]
            out["periods"].setdefault(name, {})[f"{cost}bp"] = stats(part)
    # rank of 22:00 among all 24 start hours, after the paper, at 2 bp
    rank = {}
    for hr in range(24):
        d = window_pnl(ret, fund, hr, cost_bp=2)
        s = stats(d[d.index > PAPER_END])
        if s:
            rank[hr] = s["sharpe"]
    order = sorted(rank, key=rank.get, reverse=True)
    out["after_paper_sharpe_by_start_hour"] = {f"{k:02d}:00": rank[k] for k in order}
    out["rank_of_22h"] = (order.index(START_HOUR) + 1) if START_HOUR in order else None
    return out


def verdict(res):
    after = res["periods"]["after the paper"].get("2bp")
    last = res["periods"]["last 12 months"].get("2bp")
    if not after or not last:
        return "not enough data after Feb 2022"
    ok = (after["sharpe"] >= 0.8 and after["t_stat"] >= 2 and last["sharpe"] > 0
          and res["rank_of_22h"] is not None and res["rank_of_22h"] <= 3)
    return "PASS: still works after the paper" if ok else "FADED: does not pass after the paper"


def synthetic():
    """Fake BTC/ETH/SOL with a +3 bp drift in the 22:00 and 23:00 hours until Feb 2022,
    and nothing after. A working script must find it before and call it FADED."""
    h = panel.synthetic_hourly(n_coins=3, years=7, seed=7, start="2019-01-01")
    for c in h["ret"].columns:
        r = h["ret"][c]
        plant = r.index.hour.isin([22, 23]) & (r.index <= PAPER_END)
        h["ret"].loc[plant, c] = r[plant] + 0.0003
    h["ret"].columns = COINS[:len(h["ret"].columns)]
    h["funding"].columns = h["ret"].columns
    return h


def main():
    if "--synthetic" in sys.argv:
        h = synthetic()
        print("FAKE DATA: checks the script only.")
    else:
        h = panel.load_hourly([c for c in COINS])
    report = {"rule": "long 22:00-00:00 UTC daily, 1x, published Feb 2022",
              "pass_rule": "after-paper Sharpe at 2 bp >= 0.8, t >= 2, last 12 months > 0, 22:00 in top 3 of 24",
              "coins": {}}
    for c in COINS:
        if c not in h["ret"].columns:
            continue
        res = check_coin(h, c)
        if res is None:
            continue
        res["verdict"] = verdict(res)
        report["coins"][c] = res
        print(f"\n{c}: {res['verdict']}")
        for name, by_cost in res["periods"].items():
            s0, s2 = by_cost.get("0bp"), by_cost.get("2bp")
            if s0 and s2:
                print(f"  {name:26s} Sharpe {s0['sharpe']:5.2f} (no cost)  {s2['sharpe']:5.2f} (2 bp)"
                      f"  t {s2['t_stat']:5.2f}  {s2['yearly_return_pct']:6.1f}%/yr  worst {s2['worst_drop_pct']:6.1f}%")
        top = list(res["after_paper_sharpe_by_start_hour"].items())[:3]
        print(f"  22:00 ranks {res['rank_of_22h']} of 24 after the paper; best: "
              + ", ".join(f"{k} ({v})" for k, v in top))
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(report, f, indent=1)
    print(f"\nSaved {OUT}")
    print("A best hour picked AFTER looking (like the 'best' list above) is not a result:"
          " only the rule fixed in 2022 is being tested.")


if __name__ == "__main__":
    main()
