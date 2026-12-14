"""
backtester.py  -  replays history candle by candle and pretends to trade.

How one candle is handled (candle number i):
  1. Look at the strategy's answer from the PREVIOUS candle (i-1).
     If it wants a different position, trade at this candle's OPEN.
     (We never trade at a price we could only know later.)
  2. Liquidation: if the worst price inside the candle pushes the account
     below Lighter's maintenance margin, the position is liquidated and we
     assume the whole account is lost. Checked BEFORE the stop-loss
     (pessimistic: in a crash, stops can fill far away).
  3. Stop-loss / take-profit / trailing stop, using the candle's high and low.
     If stop and take-profit could both be hit, we assume the stop came first.
  4. Pay or receive funding for holding a perpetual.
  5. Write down the account value at the close.

Position size (how much leverage):
  sizing="fixed": position = account x leverage (for example 1x or 20x).
  sizing="risk" : each trade risks risk_pct % of the account between entry
                  and stop-loss. Tight stop -> more leverage, wide stop -> less.
                  Never above max_leverage, and always lowered so the
                  liquidation price sits beyond the stop-loss.
  sizing="vol"  : volatility targeting. Size so the position moves about
                  vol_target_pct % a year: calm market -> more leverage,
                  wild market -> less. Capped by max_leverage.

Costs on every buy or sell:
  half the spread + slippage + the 300 ms delay (typical move in 300 ms)
  + exchange fee (0 on Lighter Standard).
"""
import math
import numpy as np
import pandas as pd

import config
from indicators import atr as calc_atr


BAR_SECONDS = {"1m": 60, "5m": 300, "15m": 900, "30m": 1800,
               "1h": 3600, "4h": 14400, "1d": 86400}


def cost_per_side(df, timeframe, cost_multiplier=1.0):
    """Fraction of the price we lose each time we buy or sell (fee not included)."""
    spread_and_slip = (config.HALF_SPREAD_BPS + config.SLIPPAGE_BPS) / 10_000
    # Price moves grow with the square root of time, so scale the candle's
    # volatility down from one candle to 0.3 seconds.
    bar_vol = np.log(df["close"]).diff().dropna().std()
    vol_in_latency = bar_vol * math.sqrt(config.LATENCY_SECONDS / BAR_SECONDS[timeframe])
    latency_cost = 0.8 * vol_in_latency          # 0.8 = average size of a normal move
    return (spread_and_slip + latency_cost) * cost_multiplier


def choose_leverage(stop_fraction, sizing="risk", leverage=1.0,
                    risk_pct=None, max_leverage=None, yearly_vol=None, vol_target_pct=None):
    """
    Decide how big a position is, as a multiple of the account.
    stop_fraction: distance to the stop-loss as a fraction of price (0.02 = 2 %).
    Returns (leverage, liquidation_comes_before_stop)
    Used by both the backtester and the paper trader, so they size the same way.
    """
    risk_pct = risk_pct or config.RISK_PER_TRADE_PCT
    max_leverage = max_leverage or config.MAX_LEVERAGE
    if sizing == "vol" and yearly_vol:
        # volatility targeting: calm market -> bigger position, wild market -> smaller
        target = (vol_target_pct or config.VOL_TARGET_PCT) / 100
        lev = min(target / yearly_vol, max_leverage)
        if stop_fraction > 0:
            lev = min(lev, 1 / (stop_fraction * 1.2 + config.MAINTENANCE_MARGIN))
        return lev, False
    if sizing == "risk" and stop_fraction > 0:
        lev = min((risk_pct / 100) / stop_fraction, max_leverage)
        # Liquidation is about (1/leverage - maintenance margin) away from entry.
        # Keep it at least 20 % further away than the stop-loss.
        safe = 1 / (stop_fraction * 1.2 + config.MAINTENANCE_MARGIN)
        return min(lev, safe), False
    liq_distance = 1 / leverage - config.MAINTENANCE_MARGIN
    return leverage, bool(stop_fraction and liq_distance <= stop_fraction)


def backtest(df, signal, stop_atr=0, tp_atr=0, trail=False, timeframe=None,
             cost_multiplier=1.0, start_equity=None, leverage=None,
             sizing="fixed", risk_pct=None, max_leverage=None, vol_target_pct=None,
             book_at_r=0, guard=False, max_hold_hours=0, review=False, **_):
    """
    df      : candles with columns time, open, high, low, close, funding_rate
    signal  : pandas Series of +1 / 0 / -1, one value per candle
    stop_atr: stop-loss distance in ATRs (0 = none). trail=True makes it a trailing stop.
    book_at_r: partial profit booking (Doom Bot 1.4). 0 = none. k = when the
              price is k x R in our favour (R = the first stop distance), close
              just enough of the position that the booked profit pays for what
              the rest would lose at the ORIGINAL stop, plus costs:
                  fraction = (1 + c) / (k + 1),  c = round-trip costs in R
              (about half at 1R, a third at 2R). The stop is never moved. The
              partial close is a market order: spread, slippage, 300 ms delay.
    guard   : the fund guard (Doom Bot 1.4, values in config.py, fixed in advance):
              (1) down 3 % today: no new trades until the next UTC day
              (2) 4 losses in a row: no new trades for 24 hours
              (3) more than 15 % below the peak: half size until back within 7.5 %
              (4) refuse an entry whose liquidation is not 3x farther than its stop
              (5) don't open a trade that would pay a funding payment right away
                  (on 15m/1h candles the entry is AT the payment, which is inside
                  the 15 minute window; we wait for the next candle)
              (6) no position around big US news (same blackout as doom_mix_news)
    max_hold_hours: 0 = no time limit. Otherwise, when a trade has been open this
              long (checked at a candle's open):
              review=False -> close it (the hard one-day close)
              review=True  -> the "24h review": if the trade never reached its
                  booking point (book_at_r R, or 1R without booking) close it;
                  if it did (it caught the move early), keep it, but cut the
                  size to at most config.REVIEW_MAX_LEVERAGE x the account,
                  leave the stop where it is, and exit by the normal rules.
    returns : dict with 'equity' (Series), 'trades' (DataFrame), 'stats' (dict)
    """
    timeframe = timeframe or config.TIMEFRAME
    start_equity = start_equity or config.START_EQUITY
    leverage = leverage or config.LEVERAGE
    if sizing == "risk" and not stop_atr:
        stop_atr = config.RISK_STOP_ATR          # risk sizing needs a stop
    slip = cost_per_side(df, timeframe, cost_multiplier)
    fee = config.TAKER_FEE * cost_multiplier

    o, h, lo, c = (df[k].values for k in ("open", "high", "low", "close"))
    funding = df["funding_rate"].values if "funding_rate" in df else np.zeros(len(df))
    atr_values = calc_atr(df).values
    bars_per_year = 365 * 86400 / BAR_SECONDS[timeframe]
    yearly_vol = (np.log(df["close"]).diff().rolling(720, min_periods=48).std()
                  * math.sqrt(bars_per_year)).values
    sig = signal.values

    cash = start_equity          # money in the account, excluding open profit/loss
    side = 0                     # +1 long, -1 short, 0 flat
    units = 0.0                  # how many coins we hold
    entry_fill = 0.0
    stop_price = tp_price = None
    stop_distance = 0.0          # used by the trailing stop
    first_risk = 0.0             # R: the stop distance when the trade opened
    booked = False               # partial profit already booked on this trade
    reached = False              # price reached the booking point (or 1R)
    reviewed = False             # the 24h review already kept this trade
    max_hold = pd.Timedelta(hours=max_hold_hours) if max_hold_hours else None
    trade = None                 # details of the open trade
    blocked_signal = None        # after a stop, wait until the signal changes

    # fund guard state
    times = df["time"]
    days = times.dt.floor("D").values
    news = _news_mask(df) if guard and config.GUARD_NEWS else None
    day_now, day_start_equity = None, start_equity
    peak, throttled = start_equity, False
    loss_streak, paused_until = 0, None

    equity_curve = np.full(len(df), start_equity, dtype=float)
    position_log = np.zeros(len(df))       # which side we held at each close
    trades = []
    wiped_out = False

    def open_trade(i, new_side, mid_price):
        nonlocal cash, side, units, entry_fill, stop_price, tp_price, stop_distance, trade
        nonlocal first_risk, booked, reached, reviewed
        distance = atr_values[i - 1]
        if not np.isfinite(distance):
            distance = 0.0
        stop_distance = stop_atr * distance
        first_risk, booked, reached, reviewed = stop_distance, False, False, False
        vol = yearly_vol[i - 1] if np.isfinite(yearly_vol[i - 1]) else None
        lev, liq_first = choose_leverage(stop_distance / mid_price, sizing, leverage,
                                         risk_pct, max_leverage, vol, vol_target_pct)
        if guard:
            if throttled:                                  # (3) half size in a deep drawdown
                lev *= 0.5
            liq_distance = 1 / lev - config.MAINTENANCE_MARGIN   # rough, as a fraction of price
            stop_fraction = stop_distance / mid_price
            if (stop_fraction == 0 and lev > 1) or stop_fraction * config.GUARD_LIQ_BUFFER > liq_distance:
                return False                               # (4) stop too close to liquidation
        fill = mid_price * (1 + new_side * slip)          # we pay a bit worse than mid
        notional = cash * lev
        units = notional / fill
        fee_paid = notional * fee
        cash -= fee_paid
        side, entry_fill = new_side, fill
        stop_price = mid_price - side * stop_distance if stop_distance else None
        tp_price = mid_price + side * tp_atr * distance if tp_atr and distance else None
        trade = {"entry_time": df["time"].iloc[i], "side": side,
                 "leverage": round(lev, 2), "liq_before_stop": liq_first,
                 "entry_price": fill, "fees": fee_paid, "funding": 0.0,
                 "spread_cost": units * mid_price * slip}
        return True

    def close_trade(i, mid_price, reason):
        nonlocal cash, side, units, trade, stop_price, tp_price, loss_streak, paused_until
        fill = mid_price * (1 - side * slip)
        fee_paid = units * fill * fee
        pnl = side * units * (fill - entry_fill)
        cash += pnl - fee_paid
        trade.update({"exit_time": df["time"].iloc[i], "exit_price": fill,
                      "reason": reason})
        trade["fees"] += fee_paid
        trade["spread_cost"] += units * mid_price * slip
        # net = price profit - all fees - funding (funding already taken from cash)
        trade["pnl"] = pnl + trade.get("partial_pnl", 0.0) - trade["fees"] - trade["funding"]
        trades.append(trade)
        if guard:                                          # (2) losing streak
            loss_streak = loss_streak + 1 if trade["pnl"] < 0 else 0
            if loss_streak >= config.GUARD_LOSS_STREAK:
                paused_until = trade["exit_time"] + pd.Timedelta(hours=config.GUARD_PAUSE_HOURS)
                loss_streak = 0
        side, units, trade, stop_price, tp_price = 0, 0.0, None, None, None

    def guard_says_no(i, new_side):
        """Fund guard: True if a NEW trade must not start at candle i."""
        equity_now = equity_curve[i - 1]
        if equity_now <= day_start_equity * (1 - config.GUARD_DAILY_LOSS_PCT / 100):
            return True                                    # (1) daily loss limit
        if paused_until is not None and times.iloc[i] < paused_until:
            return True                                    # (2) losing-streak pause
        if funding[i] != 0 and new_side * funding[i] > 0:
            return True                                    # (5) would pay funding at once
        return False

    for i in range(1, len(df)):
        wanted = int(sig[i - 1])

        if guard:
            if days[i] != day_now:                         # new UTC day
                day_now, day_start_equity = days[i], equity_curve[i - 1]
            peak = max(peak, equity_curve[i - 1])          # (3) drawdown throttle
            if equity_curve[i - 1] < peak * (1 - config.GUARD_THROTTLE_DD_PCT / 100):
                throttled = True
            elif equity_curve[i - 1] >= peak * (1 - config.GUARD_RESTORE_DD_PCT / 100):
                throttled = False
            if news is not None and news[i - 1]:           # (6) news blackout
                wanted = 0

        # 0. One-day limit, checked at the open (hard close or the 24h review)
        if side != 0 and max_hold is not None and not reviewed \
                and times.iloc[i] - trade["entry_time"] >= max_hold:
            if review and reached:
                reviewed = True                  # caught the move: keep it, smaller
                trade["reviewed"] = True
                eq = cash + side * units * (o[i] * (1 - side * slip) - entry_fill)
                keep = config.REVIEW_MAX_LEVERAGE * max(eq, 0) / o[i]
                if units > keep:
                    part = units - keep
                    fill = o[i] * (1 - side * slip)
                    fee_paid = part * fill * fee
                    pnl = side * part * (fill - entry_fill)
                    cash += pnl - fee_paid
                    units = keep
                    trade["fees"] += fee_paid
                    trade["spread_cost"] += part * o[i] * slip
                    trade["partial_pnl"] = trade.get("partial_pnl", 0.0) + pnl
            else:
                blocked_signal = side            # don't re-open on the same old signal
                close_trade(i, o[i], "max_hold")

        # After a stop-loss, don't jump straight back in on the same signal.
        if blocked_signal is not None:
            if wanted != blocked_signal:
                blocked_signal = None
            else:
                wanted = 0

        # 1. Trade at the open if the strategy changed its mind
        if wanted != side:
            if side != 0:
                close_trade(i, o[i], "signal")
            if wanted != 0 and cash > 0 and not (guard and guard_says_no(i, wanted)):
                open_trade(i, wanted, o[i])

        # 2. Liquidation at the worst price inside the candle
        if side != 0:
            worst = lo[i] if side == 1 else h[i]
            worst_equity = cash + side * units * (worst - entry_fill)
            if worst_equity < config.MAINTENANCE_MARGIN * units * worst:
                trade.update({"exit_time": df["time"].iloc[i], "exit_price": worst,
                              "reason": "liquidated", "pnl": -cash})
                trades.append(trade)
                equity_curve[i:] = 0
                position_log[i:] = 0
                side, trade, wiped_out = 0, None, True
                break

        # 3. Stop-loss / take-profit inside the candle
        if side != 0:
            if side == 1:
                hit_stop = stop_price is not None and lo[i] <= stop_price
                hit_tp = tp_price is not None and h[i] >= tp_price
            else:
                hit_stop = stop_price is not None and h[i] >= stop_price
                hit_tp = tp_price is not None and lo[i] <= tp_price
            if hit_stop:
                # if the candle opened beyond the stop, we get the (worse) open
                price = min(o[i], stop_price) if side == 1 else max(o[i], stop_price)
                blocked_signal = side
                close_trade(i, price, "stop_loss")
            elif hit_tp:
                price = max(o[i], tp_price) if side == 1 else min(o[i], tp_price)
                close_trade(i, price, "take_profit")
            elif trail and stop_price is not None:
                # trailing stop: follow the price, never move backwards
                if side == 1:
                    stop_price = max(stop_price, h[i] - stop_distance)
                else:
                    stop_price = min(stop_price, lo[i] + stop_distance)

        # 3a. Did the price reach the booking point (1R without booking)? Used by the 24h review.
        if side != 0 and not reached and first_risk > 0:
            point = entry_fill + side * (book_at_r or 1) * first_risk
            reached = bool(h[i] >= point) if side == 1 else bool(lo[i] <= point)

        # 3b. Partial profit booking at k x R (the stop stays where it is)
        if side != 0 and book_at_r and not booked and first_risk > 0:
            target = entry_fill + side * book_at_r * first_risk
            if (side == 1 and h[i] >= target) or (side == -1 and lo[i] <= target):
                px = max(o[i], target) if side == 1 else min(o[i], target)
                fill = px * (1 - side * slip)
                c_in_r = 2 * slip * entry_fill / first_risk + 2 * fee * entry_fill / first_risk
                part = min(0.9, (1 + c_in_r) / (book_at_r + 1)) * units
                fee_paid = part * fill * fee
                pnl = side * part * (fill - entry_fill)
                cash += pnl - fee_paid
                units -= part
                trade["fees"] += fee_paid
                trade["spread_cost"] += part * px * slip
                trade["partial_pnl"] = trade.get("partial_pnl", 0.0) + pnl
                trade["booked_fraction"] = round(part / (part + units), 3)
                booked = True

        # 4. Funding: positive rate means longs pay shorts
        if side != 0 and funding[i] != 0:
            payment = side * units * c[i] * funding[i]
            cash -= payment
            trade["funding"] += payment

        # 5. Account value at the close (as if we sold now, including the exit cost)
        open_pnl = side * units * (c[i] * (1 - side * slip) - entry_fill) if side else 0.0
        equity_curve[i] = cash + open_pnl
        position_log[i] = side
        if equity_curve[i] <= 0:                 # account wiped out
            equity_curve[i:] = 0
            wiped_out = True
            if trade is not None:
                trade.update({"exit_time": df["time"].iloc[i], "exit_price": c[i],
                              "reason": "wiped_out", "pnl": -cash})
                trades.append(trade)
            side, trade = 0, None
            break

    if side != 0 and not wiped_out:              # close whatever is open at the end
        close_trade(len(df) - 1, c[-1], "end_of_data")
        equity_curve[-1] = cash

    equity = pd.Series(equity_curve, index=df["time"])
    trades_df = pd.DataFrame(trades)
    return {"equity": equity, "trades": trades_df,
            "stats": stats(equity, trades_df, timeframe, position_log)}


_news_cache = {}


def _news_mask(df):
    """News blackout candles (cached: the walk-forward asks many times)."""
    key = (df["time"].iloc[0], df["time"].iloc[-1], len(df))
    if key not in _news_cache:
        from events import blackout_mask
        if len(_news_cache) > 64:
            _news_cache.clear()
        _news_cache[key] = blackout_mask(df).values
    return _news_cache[key]


def stats(equity, trades, timeframe, positions=None):
    """The numbers that tell you if a strategy is any good."""
    bars_per_year = 365 * 86400 / BAR_SECONDS[timeframe]   # crypto trades 24/7
    returns = equity.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    days = max((equity.index[-1] - equity.index[0]).total_seconds() / 86400, 1)

    peak = equity.cummax()
    drawdown = (equity / peak.replace(0, np.nan) - 1).min()
    if equity.iloc[-1] <= 0:
        drawdown = -1.0
    sharpe = (returns.mean() / returns.std() * math.sqrt(bars_per_year)
              if returns.std() > 0 else 0.0)
    if equity.iloc[-1] <= 0:
        sharpe = min(sharpe, -1.0)      # a wiped-out account must never look good

    n = len(trades)
    has_pnl = bool(n) and "pnl" in trades
    col = lambda name: bool(n) and name in trades
    wins = int((trades["pnl"] > 0).sum()) if has_pnl else 0
    gross_win = trades.loc[trades["pnl"] > 0, "pnl"].sum() if has_pnl else 0
    gross_loss = -trades.loc[trades["pnl"] < 0, "pnl"].sum() if has_pnl else 0

    return {
        "net_return_pct": round((equity.iloc[-1] / equity.iloc[0] - 1) * 100, 2),
        "max_drawdown_pct": round(float(drawdown) * 100, 2) if pd.notna(drawdown) else 0.0,
        "sharpe": round(float(sharpe), 2),
        "trades": int(n),
        "trades_per_day": round(n / days, 2),
        "win_rate_pct": round(wins / n * 100, 1) if n else 0.0,
        "profit_factor": round(float(gross_win / gross_loss), 2) if gross_loss else None,
        "costs_paid": round(float(trades["spread_cost"].sum() + trades["fees"].sum()), 2) if n else 0.0,
        "funding_paid": round(float(trades["funding"].sum()), 2) if n else 0.0,
        "liquidations": int((trades["reason"] == "liquidated").sum()) if col("reason") else 0,
        "avg_leverage": round(float(trades["leverage"].mean()), 2) if col("leverage") else 0.0,
        "max_leverage_used": round(float(trades["leverage"].max()), 2) if col("leverage") else 0.0,
        "liq_before_stop_trades": int(trades["liq_before_stop"].sum()) if col("liq_before_stop") else 0,
        "time_in_market_pct": round(float(np.mean(np.abs(positions) > 0) * 100), 1)
                              if positions is not None else None,
    }
