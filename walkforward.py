"""
walkforward.py  -  the honest test.

Why: if you try 30 settings on the same data and keep the best one,
it will look great on that data even if it has no real edge. That's
overfitting. A walk-forward test avoids it:

    |---- train (tune) ----|-- test --|
               |---- train (tune) ----|-- test --|
                          |---- train (tune) ----|-- test --|

For every window we pick the best settings on the TRAIN part, then
trade the TEST part with them. Only the test parts are joined into the
final result, so every result comes from data the tuning never saw.

This is also how the bot "re-learns": re-run this every month and
adopt new settings only if they keep passing. No live self-rewriting.
"""
import pandas as pd

import config
from backtester import backtest, stats, BAR_SECONDS
from strategies import STRATEGIES, buy_and_hold

SIGNAL_KEYS = ("stop_atr", "tp_atr", "trail", "book_at_r", "guard", "max_hold_hours", "review")   # settings the backtester uses, not the signal


def _signal_key(params):
    return tuple(sorted((k, v) for k, v in params.items() if k not in SIGNAL_KEYS))


def windows(df):
    """List of (train_start, train_end, test_end) row numbers."""
    times = df["time"]
    out = []
    start = times.iloc[0]
    train = pd.Timedelta(days=config.TRAIN_DAYS)
    test = pd.Timedelta(days=config.TEST_DAYS)
    while start + train + test <= times.iloc[-1] + pd.Timedelta(hours=1):
        a = times.searchsorted(start)
        b = times.searchsorted(start + train)
        c = times.searchsorted(start + train + test)
        out.append((a, b, c))
        start += test
    return out


def _trained_signal(func, df, p, fit_from, fit_to, pred_from, pred_to):
    """Signal for a strategy that learns (ML): trained only on rows before pred_from."""
    horizon = getattr(func, "horizon", 0)      # ML labels look `horizon` candles ahead
    fit_to = min(fit_to, pred_from - horizon)  # so they must be known by then
    return func(df, fit_from, fit_to, pred_from, pred_to, **p).reset_index(drop=True)


def walk_forward(df, name, timeframe=None, cost_multiplier=1.0, chosen=None, **sizing):
    """
    Run the walk-forward test for one strategy.
    chosen : settings already picked per window (used to re-run the same
             choices with different costs or leverage).
    sizing : sizing="fixed"/"risk", leverage, risk_pct, max_leverage for the TEST
             windows. Settings are always picked at plain 1x, no leverage.
    """
    timeframe = timeframe or config.TIMEFRAME
    func, grid = STRATEGIES[name]
    trained = getattr(func, "trained", False)
    val_bars = int(config.VALIDATION_DAYS * 86400 / BAR_SECONDS[timeframe])

    # Ordinary indicators only look backwards, so compute signals once on all data.
    signals = {}
    if not trained:
        for p in grid:
            key = _signal_key(p)
            if key not in signals:
                signals[key] = func(df, **p)

    test_parts, picks, rows = [], [], []
    equity_start = config.START_EQUITY
    for n, (a, b, c) in enumerate(windows(df)):
        test_df = df.iloc[b:c].reset_index(drop=True)

        if chosen is None:
            # ML is judged on the last 90 days of the training part, using a model
            # trained on the days before that. Other rules are judged on the whole
            # training part.
            sel_from = b - val_bars if trained else a
            sel_df = df.iloc[sel_from:b].reset_index(drop=True)
            best, best_sharpe, best_train = None, -1e9, None
            for p in grid:
                if trained:
                    sig = _trained_signal(func, df, p, a, sel_from, sel_from, b)
                else:
                    sig = signals[_signal_key(p)].iloc[sel_from:b].reset_index(drop=True)
                s = backtest(sel_df, sig, timeframe=timeframe, **p)["stats"]
                enough = config.MIN_TRADES_TO_TRUST * (0.5 if trained else 1)
                if s["trades"] >= enough and s["sharpe"] > best_sharpe:
                    best, best_sharpe, best_train = p, s["sharpe"], s
            if best is None:                     # nothing traded enough: stay out
                best, best_train = None, {"sharpe": 0.0}
        else:
            best, best_train = chosen[n], {"sharpe": None}
        picks.append(best)

        if best is None:
            sig = pd.Series(0, index=test_df.index)
            params = {}
        elif trained:
            sig = _trained_signal(func, df, best, a, b, b, c)
            params = best
        else:
            sig = signals[_signal_key(best)].iloc[b:c].reset_index(drop=True)
            params = best
        result = backtest(test_df, sig, timeframe=timeframe,
                          cost_multiplier=cost_multiplier,
                          start_equity=equity_start, **{**params, **sizing})
        equity_start = result["equity"].iloc[-1]
        test_parts.append(result)
        rows.append({
            "test_from": str(test_df["time"].iloc[0].date()),
            "test_to": str(test_df["time"].iloc[-1].date()),
            "settings": dict(params) if params else "stayed out",
            "train_sharpe": best_train["sharpe"],
            "test_sharpe": result["stats"]["sharpe"],
            "test_return_pct": result["stats"]["net_return_pct"],
            "test_trades": result["stats"]["trades"],
        })
        if equity_start <= 0:
            break

    equity = pd.concat([r["equity"] for r in test_parts])
    equity = equity[~equity.index.duplicated()]
    trades = pd.concat([r["trades"] for r in test_parts], ignore_index=True)
    overall = stats(equity, trades, timeframe)
    overall["time_in_market_pct"] = round(
        sum(r["stats"]["time_in_market_pct"] * len(r["equity"]) for r in test_parts)
        / max(sum(len(r["equity"]) for r in test_parts), 1), 1)
    return {"equity": equity, "trades": trades, "stats": overall,
            "windows": rows, "picks": picks}


def latest_pick(df, name, timeframe=None):
    """
    Settings to use from today on: picked on the most recent training period,
    exactly the way each walk-forward window picks them. Used by the paper trader
    and the monthly re-tune.
    """
    timeframe = timeframe or config.TIMEFRAME
    func, grid = STRATEGIES[name]
    trained = getattr(func, "trained", False)
    train_bars = int(config.TRAIN_DAYS * 86400 / BAR_SECONDS[timeframe])
    val_bars = int(config.VALIDATION_DAYS * 86400 / BAR_SECONDS[timeframe])
    b = len(df)
    a = max(0, b - train_bars)
    sel_from = b - val_bars if trained else a
    sel_df = df.iloc[sel_from:b].reset_index(drop=True)
    best, best_sharpe = None, -1e9
    for p in grid:
        if trained:
            sig = _trained_signal(func, df, p, a, sel_from, sel_from, b)
        else:
            sig = func(df, **p).iloc[sel_from:b].reset_index(drop=True)
        s = backtest(sel_df, sig, timeframe=timeframe, **p)["stats"]
        if s["trades"] >= config.MIN_TRADES_TO_TRUST * (0.5 if trained else 1) and s["sharpe"] > best_sharpe:
            best, best_sharpe = p, s["sharpe"]
    return best


def benchmark(df, timeframe=None):
    """Buy and hold over exactly the same test periods."""
    w = windows(df)
    if not w:
        return None
    b, c = w[0][1], w[-1][2]
    part = df.iloc[b:c].reset_index(drop=True)
    return backtest(part, buy_and_hold(part), timeframe=timeframe or config.TIMEFRAME)
