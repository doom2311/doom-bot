"""
test_backtester.py  -  checks that the backtester counts money correctly.

    python test_backtester.py

Each test builds a tiny price history where we know the right answer
by hand, then checks the backtester gets the same answer.
"""
import os

import numpy as np
import pandas as pd

import config
from backtester import backtest, cost_per_side, choose_leverage
from synthetic import random_walk, trending
from walkforward import walk_forward


def candles(opens, closes=None, funding=None):
    closes = closes or opens[1:] + [opens[-1]]
    n = len(opens)
    return pd.DataFrame({
        "time": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"),
        "open": opens, "high": [max(o, c) for o, c in zip(opens, closes)],
        "low": [min(o, c) for o, c in zip(opens, closes)], "close": closes,
        "volume": 1.0, "funding_rate": funding or [0.0] * n})


def no_costs():
    config.HALF_SPREAD_BPS = config.SLIPPAGE_BPS = config.TAKER_FEE = 0.0
    config.LATENCY_SECONDS = 0.0


def test_long_profit_without_costs():
    """Signal on candle 0 -> buy at candle 1 open (100) -> sell at candle 3 open (110)."""
    no_costs()
    df = candles([100, 100, 105, 110, 110])
    sig = pd.Series([1, 1, 0, 0, 0])
    r = backtest(df, sig, start_equity=1000, leverage=1)
    assert abs(r["equity"].iloc[-1] - 1100) < 1e-6, r["equity"].iloc[-1]
    assert len(r["trades"]) == 1


def test_short_profit_without_costs():
    no_costs()
    df = candles([100, 100, 95, 90, 90])
    sig = pd.Series([-1, -1, 0, 0, 0])
    r = backtest(df, sig, start_equity=1000, leverage=1)
    assert abs(r["equity"].iloc[-1] - 1100) < 1e-6, r["equity"].iloc[-1]


def test_no_lookahead():
    """A signal that appears on the LAST candle must not earn the move into that candle."""
    no_costs()
    df = candles([100, 100, 200, 200])
    sig = pd.Series([0, 1, 1, 1])        # decided at close of candle 1 (=200), buys at 200
    r = backtest(df, sig, start_equity=1000, leverage=1)
    assert abs(r["equity"].iloc[-1] - 1000) < 1e-6, r["equity"].iloc[-1]


def test_costs_are_charged():
    """Round trip with no price change must lose exactly 2 x cost per side."""
    config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS = 0.5, 1.0
    config.TAKER_FEE, config.LATENCY_SECONDS = 0.0, 0.0
    df = candles([100] * 6)
    sig = pd.Series([1, 1, 0, 0, 0, 0])
    r = backtest(df, sig, start_equity=1000, leverage=1)
    slip = 1.5 / 10_000
    expected = 1000 * (1 - slip) / (1 + slip)     # buy high, sell low
    assert abs(r["equity"].iloc[-1] - expected) < 1e-6, (r["equity"].iloc[-1], expected)


def test_funding_long_pays():
    """Holding long through a +0.1 % funding payment costs 0.1 % of position."""
    no_costs()
    df = candles([100] * 5, funding=[0, 0, 0.001, 0, 0])
    sig = pd.Series([1, 1, 1, 1, 1])
    r = backtest(df, sig, start_equity=1000, leverage=1)
    assert abs(r["equity"].iloc[-1] - 999) < 1e-6, r["equity"].iloc[-1]


def test_stop_loss_fills_at_stop():
    no_costs()
    df = pd.DataFrame({
        "time": pd.date_range("2024-01-01", periods=30, freq="1h", tz="UTC"),
        "open": [100.0] * 30, "high": [101.0] * 30, "low": [99.0] * 30,
        "close": [100.0] * 30, "volume": 1.0, "funding_rate": 0.0})
    df.loc[25, "low"] = 80.0                    # crash candle
    sig = pd.Series([1] * 30)
    r = backtest(df, sig, stop_atr=3, start_equity=1000, leverage=1)
    stops = r["trades"][r["trades"]["reason"] == "stop_loss"]
    assert len(stops) == 1
    # ATR of these candles is about 2, so stop is about 100 - 3*2 = 94
    assert 93 < stops["exit_price"].iloc[0] < 95, stops["exit_price"].iloc[0]


def test_random_walk_has_no_edge():
    """On random prices, no strategy should make a lot of money after costs."""
    config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS, config.LATENCY_SECONDS = 0.5, 1.0, 0.3
    df = random_walk(years=3, seed=1)
    from strategies import STRATEGIES
    for name in STRATEGIES:
        s = walk_forward(df, name)["stats"]
        assert s["sharpe"] < 1.0, (name, s)


def test_trend_is_found_when_it_exists():
    """On data with real trends, the trend rule must make money (else the engine is broken)."""
    config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS, config.LATENCY_SECONDS = 0.5, 1.0, 0.3
    df = trending(years=3, seed=1)
    s = walk_forward(df, "ema_trend")["stats"]
    assert s["net_return_pct"] > 50 and s["sharpe"] > 1, s


def test_buy_and_hold_rising_market_with_funding():
    """Steadily rising prices + realistic funding (0.01 % every 8 h): buy and hold must end up."""
    config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS, config.LATENCY_SECONDS = 0.5, 1.0, 0.3
    n = 24 * 365 * 3                                     # 3 years of hourly candles
    close = 10_000 * np.exp(np.linspace(0, np.log(5), n))  # price x5
    times = pd.date_range("2021-01-01", periods=n, freq="1h", tz="UTC")
    df = pd.DataFrame({"time": times, "open": np.r_[close[0], close[:-1]],
                       "high": close * 1.001, "low": close * 0.999, "close": close,
                       "volume": 1.0,
                       "funding_rate": np.where(times.hour % 8 == 0, 0.0001, 0.0)})
    from strategies import buy_and_hold
    r = backtest(df, buy_and_hold(df), start_equity=1000, leverage=1)
    # price x5 = +4000 USD; funding ~11 % a year of a growing position costs well under that
    assert r["equity"].iloc[-1] > 3000, r["equity"].iloc[-1]
    assert r["stats"]["funding_paid"] > 0


def test_liquidation_at_high_leverage():
    """20x long, price falls 6 %: Lighter liquidates (1.2 % maintenance margin), account gone."""
    no_costs()
    opens = [100.0] * 10 + [94.0] * 10
    df = candles(opens)
    r = backtest(df, pd.Series([1] * 20), start_equity=1000, leverage=20)
    assert r["stats"]["liquidations"] == 1, r["trades"]
    assert r["equity"].iloc[-1] == 0


def test_no_liquidation_at_low_leverage():
    no_costs()
    opens = [100.0] * 10 + [94.0] * 10
    r = backtest(candles(opens), pd.Series([1] * 20), start_equity=1000, leverage=2)
    assert r["stats"]["liquidations"] == 0
    assert abs(r["equity"].iloc[-1] - 880) < 1           # 2x of -6 % = -12 %


def test_risk_sizing_picks_leverage():
    lev, _ = choose_leverage(0.02, "risk", risk_pct=1, max_leverage=5)
    assert abs(lev - 0.5) < 1e-9                         # 1 % risk / 2 % stop
    lev, _ = choose_leverage(0.001, "risk", risk_pct=1, max_leverage=5)
    assert lev == 5                                      # capped
    lev, _ = choose_leverage(0.05, "risk", risk_pct=100, max_leverage=50)
    assert 1 / lev - config.MAINTENANCE_MARGIN > 0.05    # liquidation beyond the stop
    _, danger = choose_leverage(0.05, "fixed", leverage=20)
    assert danger                                        # 20x: liquidation before a 5 % stop


def test_risk_sizing_loses_about_risk_pct_on_a_stop():
    no_costs()
    df = pd.DataFrame({
        "time": pd.date_range("2024-01-01", periods=30, freq="1h", tz="UTC"),
        "open": [100.0] * 30, "high": [101.0] * 30, "low": [99.0] * 30,
        "close": [100.0] * 30, "volume": 1.0, "funding_rate": 0.0})
    df.loc[25, "low"] = 80.0
    r = backtest(df, pd.Series([1] * 30), stop_atr=3, sizing="risk",
                 risk_pct=1, max_leverage=5, start_equity=1000)
    assert abs(r["equity"].iloc[-1] - 990) < 1, r["equity"].iloc[-1]


def test_trailing_stop_locks_in_profit():
    no_costs()
    up = list(np.linspace(100, 130, 40))
    df = pd.DataFrame({
        "time": pd.date_range("2024-01-01", periods=60, freq="1h", tz="UTC"),
        "open": up + [130.0] * 20, "high": [p + 0.5 for p in up] + [130.5] * 20,
        "low": [p - 0.5 for p in up] + [129.5] * 20, "close": up + [130.0] * 20,
        "volume": 1.0, "funding_rate": 0.0})
    df.loc[50, "low"] = 90.0                             # sharp drop late on
    sig = pd.Series([1] * 60)
    trail = backtest(df, sig, stop_atr=3, trail=True, start_equity=1000, leverage=1)
    fixed = backtest(df, sig, stop_atr=3, trail=False, start_equity=1000, leverage=1)
    assert trail["equity"].iloc[-1] > 1200, trail["equity"].iloc[-1]
    assert fixed["equity"].iloc[-1] < trail["equity"].iloc[-1]


def test_strategies_do_not_look_ahead():
    """A signal must be the same whether or not later candles exist."""
    from strategies import STRATEGIES
    df = random_walk(years=1, seed=5)
    cut = len(df) - 500
    for name, (func, grid) in STRATEGIES.items():
        if getattr(func, "trained", False):
            continue
        p = grid[0]
        full = func(df, **p).iloc[:cut].values
        part = func(df.iloc[:cut].reset_index(drop=True), **p).values
        assert (full == part).all(), name


def test_wiped_out_account_never_looks_good():
    """After a liquidation the Sharpe must be negative, even if earlier bars were great."""
    no_costs()
    opens = [100.0, 101, 102, 103, 104, 105, 106, 107, 108, 109] + [97.0] * 10
    r = backtest(candles(opens), pd.Series([1] * 20), start_equity=1000, leverage=20)
    assert r["equity"].iloc[-1] == 0
    assert r["stats"]["sharpe"] < 0, r["stats"]["sharpe"]


def test_dashboard_settings_are_checked():
    """The dashboard can't save a leverage cap above 20x or text in a number box."""
    import paper_trader
    path = paper_trader.USER_SETTINGS
    old = open(path).read() if os.path.exists(path) else None
    try:
        assert not paper_trader.save_user_sizing({"max_leverage": 50})[0]
        assert not paper_trader.save_user_sizing({"risk_pct": "abc"})[0]
        assert not paper_trader.save_user_sizing({"sizing": "yolo"})[0]
        assert paper_trader.save_user_sizing({"risk_pct": "1.5"})[0]
        assert paper_trader.user_sizing()["risk_pct"] == 1.5
    finally:
        if old is None:
            os.remove(path)
        else:
            open(path, "w").write(old)


def test_lighter_paging_never_asks_for_less_than_one_candle():
    # Doom Bot 1.0 asked Lighter for a 15-minute window of 1h candles and got 400 Bad Request
    import data
    import requests
    calls = []
    hour = 3_600_000
    end = 1_793_480_399_999

    def fake_get(path, **p):
        calls.append(p)
        if p["end_timestamp"] - p["start_timestamp"] < hour:
            raise requests.HTTPError("400 Bad Request")
        top = (p["end_timestamp"] // hour) * hour
        return {"c": [{"t": top - k * hour, "o": 1, "h": 1, "l": 1, "c": 1, "v": 1} for k in range(500)]}

    saved = data.lighter_get
    data.lighter_get = fake_get
    try:
        df = data.lighter_candles(1, "1h", end - 500 * hour - 15 * 60_000, end)
    finally:
        data.lighter_get = saved
    assert len(df) == 500, len(df)
    assert all(c["end_timestamp"] - c["start_timestamp"] >= hour for c in calls), calls


def test_regime_filter_does_not_look_ahead():
    from ensemble import trend_regime
    df = trending(years=2, seed=5)
    cut = len(df) - 500
    changed = df.copy()
    changed.loc[cut:, "close"] = changed.loc[cut:, "close"] * 1.5      # rewrite the future
    a = trend_regime(df).iloc[:cut].values
    b = trend_regime(changed).iloc[:cut].values
    assert (a == b).all(), "the regime used future prices"


def test_portfolio_of_random_markets_has_no_edge():
    # three coin-flip markets: spreading across them must not create an edge out of nothing
    import portfolio
    markets = {name: random_walk(years=4, seed=k)
               for name, k in (("BTCUSDT", 1), ("ETHUSDT", 2), ("SOLUSDT", 4))}
    r = portfolio.run(markets=markets, quiet=True)
    assert r["verdict"] == "NO EDGE", r["portfolio"]


def test_forward_test_trades_like_the_backtest():
    # Doom Bot 1.2: the live forward test must give the same signal, candle by candle,
    # as the backtest would with the same frozen settings and the same training year
    from strategies import STRATEGIES
    func = STRATEGIES["doom_mix_news"][0]
    p = STRATEGIES["doom_mix_news"][1][0]
    df = trending(years=2, seed=7)
    b = len(df) - 48
    a = b - 365 * 24
    backtest_sig = func(df, a, b, b, len(df), **p).values
    for k in range(b + 1, len(df) + 1, 6):             # the candles as they arrive live
        live = func(df.iloc[:k], a, b, k - 1, k, **p).iloc[-1]
        assert live == backtest_sig[k - 1 - b], (k, live, backtest_sig[k - 1 - b])


def _minutes(rows):
    """Tiny 1-minute market from (open, high, low, close) rows, for the scalp tests."""
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df["time"] = pd.date_range("2025-01-01", periods=len(df), freq="1min", tz="UTC")
    return df


def _one_order(df, limit, tp, stop, hold=10, life=2):
    import scalp
    m = scalp.prepare(df)
    n = len(df)
    side = np.zeros(n, dtype=int)
    side[0] = 1                                    # one buy order, decided at minute 0's close
    full = lambda v: np.full(n, float(v))
    return scalp.simulate(m, side, full(limit), full(tp), full(stop), hold, order_life=life)


def test_limit_order_needs_price_to_trade_through():
    # Doom Bot 1.3: touching our bid is not a fill; trading 2 bp below it is
    touch = _minutes([(100, 100, 100, 100), (100.2, 100.3, 100.0, 100.1), (100.1, 100.2, 100.0, 100.1),
                      (100.1, 100.2, 100.1, 100.1)] + [(100.1, 100.2, 100.0, 100.1)] * 5)
    assert len(_one_order(touch, limit=100.0, tp=101, stop=99)) == 0, "a touch counted as a fill"
    through = _minutes([(100, 100, 100, 100), (100.2, 100.3, 99.97, 100.1)] + [(100.1, 100.2, 100.0, 100.1)] * 8)
    tr = _one_order(through, limit=100.0, tp=101, stop=99)
    assert len(tr) == 1 and tr["entry_price"].iloc[0] == 100.0


def test_cancel_delay_can_still_fill():
    # the order lives 2 minutes; the cancel takes 300 ms, so a gap down at the next open fills it
    df = _minutes([(100, 100, 100, 100), (100.2, 100.3, 100.1, 100.2), (100.2, 100.3, 100.1, 100.2),
                   (99.5, 99.6, 99.4, 99.5)] + [(99.5, 99.6, 99.4, 99.5)] * 6)
    tr = _one_order(df, limit=100.0, tp=101, stop=98)
    assert len(tr) == 1, "cancelled order should still fill on a gap through it"


def test_stop_comes_first_when_both_are_touched():
    # filled in minute 1; minute 2 touches both target and stop: we must assume the stop
    df = _minutes([(100, 100, 100, 100), (100.1, 100.1, 99.95, 100.0), (100.0, 101.5, 98.5, 100.0)]
                  + [(100.0, 100.1, 99.9, 100.0)] * 7)
    tr = _one_order(df, limit=100.0, tp=101, stop=99)
    assert tr["reason"].iloc[0] == "stop_loss", tr["reason"].iloc[0]
    assert tr["r"].iloc[0] < 0


def test_fast_limit_rules_find_no_edge_in_random_prices():
    import scalp_research
    from synthetic import random_walk_1m
    res = scalp_research.run(markets={"BTCUSDT": random_walk_1m(days=460, seed=21)}, say=lambda *a: None)
    assert res["passed"] == [], res["message"]


def test_fast_limit_rules_find_a_planted_edge():
    # prices that really do snap back: the reversion rule must find it, so the strictness isn't hiding everything
    import scalp_research
    from synthetic import random_walk_1m
    res = scalp_research.run(markets={"BTCUSDT": random_walk_1m(days=460, seed=22, revert_strength=0.6)},
                             say=lambda *a: None)
    assert res["results"]["scalp_reversion"]["BTCUSDT"]["verdict"] == "EDGE"


# ---------------- Doom Bot 1.4: partial booking, fund guard, intraday ideas ----------------

def _flat_then(path):
    """30 quiet candles at 100 (each 2 wide, so ATR = 2), then the given (open, high, low, close)."""
    rows = [(100, 101, 99, 100)] * 30 + path
    n = len(rows)
    return pd.DataFrame({"time": pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"),
                         "open": [r[0] for r in rows], "high": [r[1] for r in rows],
                         "low": [r[2] for r in rows], "close": [r[3] for r in rows],
                         "volume": 1.0, "funding_rate": 0.0})


def test_partial_booking_makes_the_stopped_remainder_break_even():
    """Buy 100, stop 98 (1 ATR = R = 2). At 102 (1R) book half; the rest stops at 98: net 0."""
    no_costs()
    df = _flat_then([(100, 101, 99, 100), (100, 102.5, 99.5, 101), (101, 101, 97, 97), (97, 97, 97, 97)])
    sig = pd.Series([0] * 29 + [1] * 5)
    r = backtest(df, sig, stop_atr=1, book_at_r=1, start_equity=1000, leverage=1)
    t = r["trades"].iloc[0]
    assert t["reason"] == "stop_loss", t["reason"]
    assert abs(t["booked_fraction"] - 0.5) < 1e-9, t["booked_fraction"]
    assert abs(r["equity"].iloc[-1] - 1000) < 1e-6, r["equity"].iloc[-1]
    plain = backtest(df, sig, stop_atr=1, start_equity=1000, leverage=1)
    assert plain["equity"].iloc[-1] < 1000                  # without booking it loses


def test_partial_booking_at_2r_books_a_third():
    no_costs()
    df = _flat_then([(100, 101, 99, 100), (100, 104.5, 99.5, 104), (104, 104, 97, 97), (97, 97, 97, 97)])
    sig = pd.Series([0] * 29 + [1] * 5)
    r = backtest(df, sig, stop_atr=1, book_at_r=2, start_equity=1000, leverage=1)
    assert abs(r["trades"].iloc[0]["booked_fraction"] - 1 / 3) < 1e-3
    assert abs(r["equity"].iloc[-1] - 1000) < 1e-6, r["equity"].iloc[-1]


def test_fund_guard_rules_hold_on_every_trade():
    """On noisy synthetic data with funding: no entry pays funding at once, none after a
    3 % day or inside a losing-streak pause, none in a news window."""
    from events import blackout_mask
    df = random_walk(years=2, seed=7)
    rng = np.random.default_rng(3)
    df["funding_rate"] = np.where(df["time"].dt.hour % 8 == 0, rng.normal(0, 0.0003, len(df)), 0.0)
    sig = pd.Series(rng.choice([-1, 0, 1], len(df), p=[0.05, 0.9, 0.05])).replace(0, np.nan).ffill().fillna(0)
    r = backtest(df, sig, stop_atr=1.5, sizing="risk", risk_pct=2, max_leverage=5, guard=True)
    tr, eq = r["trades"], r["equity"]
    assert len(tr) > 50, len(tr)
    pos = {t: k for k, t in enumerate(df["time"])}
    news = blackout_mask(df).values
    day_start = eq.groupby(eq.index.floor("D")).transform("first").shift(-0)
    streak, paused_until = 0, None
    for _, t in tr.iterrows():
        j = pos[t["entry_time"]]
        assert df["funding_rate"].iloc[j] * t["side"] <= 0, "entered right before paying funding"
        assert not news[j - 1], "entered in a news window"
        assert paused_until is None or t["entry_time"] >= paused_until, "entered during a pause"
        # day start = account value at the close before the day's first candle
        first = df.index[df["time"].dt.floor("D") == df["time"].iloc[j].floor("D")][0]
        start = eq.iloc[max(first - 1, 0)]
        assert eq.iloc[j - 1] > start * 0.97, "entered after a 3 % losing day"
        streak = streak + 1 if t["pnl"] < 0 else 0
        if streak >= 4:
            paused_until, streak = t["exit_time"] + pd.Timedelta(hours=24), 0
    off = backtest(df, sig, stop_atr=1.5, sizing="risk", risk_pct=2, max_leverage=5)
    assert len(off["trades"]) > len(tr)                       # the guard really skipped some


def test_fund_guard_refuses_stops_too_close_to_liquidation():
    """At 50x a 3 ATR stop is beyond liquidation: the guard opens nothing."""
    df = trending(years=1, seed=2)
    sig = pd.Series(np.where(np.arange(len(df)) % 48 < 24, 1, -1))
    wild = dict(stop_atr=3, sizing="risk", risk_pct=50, max_leverage=50)
    assert len(backtest(df, sig, **wild)["trades"]) > 0
    assert len(backtest(df, sig, guard=True, **wild)["trades"]) == 0


def test_cap_hold_never_holds_past_24_hours():
    import intraday
    df = trending(years=1, seed=4)
    sig = pd.Series(np.where(np.arange(len(df)) % 200 < 100, 1, -1))   # 100-hour positions
    capped = intraday.cap_hold(sig, 24)
    r = backtest(df, capped, stop_atr=3)
    hours = (pd.to_datetime(r["trades"]["exit_time"]) - pd.to_datetime(r["trades"]["entry_time"])).dt.total_seconds() / 3600
    assert len(hours) > 5 and hours.max() <= 24, hours.max()


def test_24h_review_keeps_only_trades_that_reached_the_booking_point():
    """Hard close: out after 24 h. Review: a trade that reached 1R stays, cut to 3x; one that didn't is closed."""
    no_costs()
    up = [(100 + k * 0.5, 101 + k * 0.5 + 0.6, 99 + k * 0.5, 100.5 + k * 0.5) for k in range(60)]
    df = _flat_then(up)
    sig = pd.Series([0] * 29 + [1] * (len(df) - 29))
    kw = dict(stop_atr=1, sizing="risk", risk_pct=10, max_leverage=5)       # 5x at the start
    hard = backtest(df, sig, max_hold_hours=24, **kw)["trades"].iloc[0]
    assert hard["reason"] == "max_hold", hard["reason"]
    rev = backtest(df, sig, max_hold_hours=24, review=True, **kw)
    t = rev["trades"].iloc[0]
    assert t["reason"] != "max_hold" and bool(t.get("reviewed")), t.to_dict()
    held = (pd.Timestamp(t["exit_time"]) - pd.Timestamp(t["entry_time"])).total_seconds() / 3600
    assert held > 24, held
    flat = _flat_then([(100, 101, 99, 100)] * 40)                           # never reaches 1R
    sig2 = pd.Series([0] * 29 + [1] * (len(flat) - 29))
    t2 = backtest(flat, sig2, max_hold_hours=24, review=True, **kw)["trades"].iloc[0]
    assert t2["reason"] == "max_hold", t2["reason"]


def _15m(days=200, seed=0):
    from synthetic import random_walk_1m
    m = random_walk_1m(days=days, seed=seed).set_index("time")
    out = m.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
    return out.dropna().reset_index().assign(volume=1.0, funding_rate=0.0)


def test_intraday_ideas_do_not_look_ahead():
    """Each idea's signal on the first part of the data equals its signal on all of it."""
    import intraday
    h = random_walk(years=2, seed=5)
    h["funding_rate"] = np.where(h["time"].dt.hour % 8 == 0, 0.0001 + 0.0002 * np.sin(np.arange(len(h))), 0.0)
    q = _15m()
    for idea, func in intraday.FUNCS.items():
        if idea == "doom_mix":
            continue                                           # trained: checked by its own fit windows
        df = q if intraday.TIMEFRAMES[idea] == "15m" else h
        cut = int(len(df) * 0.6)
        for p in intraday.GRIDS[idea]:
            full = func(df, **p).iloc[:cut].reset_index(drop=True)
            part = func(df.iloc[:cut].reset_index(drop=True), **p)
            assert (full.values == part.values).all(), (idea, p)


def test_intraday_ideas_find_no_edge_in_random_prices_and_hold_at_most_a_day():
    import intraday
    intraday.register()
    df = random_walk(years=4, seed=11)
    for idea in ("intraday_momentum", "time_of_day"):
        wf = walk_forward(df, intraday.variant(idea, "book at 1R", "guard on"))
        assert wf["stats"]["sharpe"] < 0.8, (idea, wf["stats"]["sharpe"])
        tr = wf["trades"]
        hours = (pd.to_datetime(tr["exit_time"]) - pd.to_datetime(tr["entry_time"])).dt.total_seconds() / 3600
        assert hours.max() <= 24, (idea, hours.max())


# ---------------------------------------------------------------
# Doom Bot 1.7: zones, leverage limits, your edits, the news rule
# ---------------------------------------------------------------
def _zone_data(days=60, seed=11):
    from synthetic import random_walk_1m
    m1 = random_walk_1m(days, seed=seed, start="2025-01-01")
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    h = m1.set_index("time").resample("1h").agg(agg).dropna().reset_index()
    f = m1.set_index("time").resample("15min").agg(agg).dropna().reset_index()
    h["funding_rate"] = 0.0
    return h, f


def test_zones_do_not_look_ahead():
    import zones
    h, _ = _zone_data()
    full = zones.find_zones(h)
    cut = h["time"].iloc[len(h) * 2 // 3]
    part = zones.find_zones(h[h["time"] < cut].reset_index(drop=True))
    known = {(z["id"], round(z["bottom"], 6), round(z["top"], 6)) for z in full if z["born"] < cut - pd.Timedelta(hours=4)}
    got = {(z["id"], round(z["bottom"], 6), round(z["top"], 6)) for z in part}
    assert known <= got, f"zones changed when later candles were added: {known - got}"


def test_leverage_is_skipped_under_5x_and_capped_at_30x():
    import zones
    assert zones.leverage_for(0.01, risk_pct=2.0) == 0          # 2% risk / 1% stop = 2x: skip
    lev = zones.leverage_for(0.004, risk_pct=2.0)               # = 5x: allowed
    assert 4.9 < lev <= 5.0, lev
    assert zones.leverage_for(0.0001, risk_pct=3.0) <= 30.0      # never above 30x


def test_your_deletes_switch_and_agents_stop_new_zone_trades():
    import zones
    h, f = _zone_data(seed=12)
    zs = zones.find_zones(f, minutes=15)
    _, tr, _ = zones.simulate(zs, f, h, risk_pct=3.0, minutes=15)
    assert len(tr) > 3, "test needs some trades"
    first = tr["entry_time"].iloc[0]
    vers = {z["id"]: [(z["born"], None, None)] for z in zs}          # you deleted every zone at once
    _, tr2, info = zones.simulate(zs, f, h, risk_pct=3.0, minutes=15, versions=vers)
    assert len(tr2) == 0 and info["deleted_by_you"] > 0
    _, tr3, _ = zones.simulate(zs, f, h, risk_pct=3.0, minutes=15, off_times=[(first - pd.Timedelta(days=999), None)])
    assert len(tr3) == 0
    _, tr4, info4 = zones.simulate(zs, f, h, risk_pct=3.0, minutes=15,
                                   risk_scale=[(first - pd.Timedelta(days=999), None, 0.0)])
    assert len(tr4) == 0 and info4["agents_stand_aside"] > 0


def test_news_rule_waits_for_the_first_hour():
    import event_rule
    t = event_rule.event_table()
    ev = t[t["kind"] == "FOMC"]["time"].iloc[-5]
    assert event_rule.state_now(ev + pd.Timedelta(minutes=20))[0] == "wait"
    assert event_rule.state_now(ev + pd.Timedelta(minutes=90))[0] == "follow"
    assert event_rule.state_now(ev + pd.Timedelta(days=3))[0] in ("quiet", "wait", "follow")


def test_keys_are_never_in_a_url():
    import td_heatmap, agents, inspect
    for mod in (td_heatmap, agents):
        src = inspect.getsource(mod)
        assert "api_key=" not in src.replace("api_key=config.env", ""), mod.__name__
        assert "?key=" not in src and "&key=" not in src, mod.__name__


def test_every_forward_test_rule_runs_with_its_settings():
    """1.7.1: each forward test calls its rule the way the backtest does, with every
    setting it can pick (the trendline tests crashed with 'multiple values for k')."""
    import forward_test as ft
    df = trending(years=2, seed=3)
    n = len(df)
    fit_from, fit_to = 0, n - 500
    seen = set()
    for track, info in ft.TRACKS.items():
        name = info["strategy"]
        if name in seen:
            continue
        seen.add(name)
        func, grid = ft.strategy_entry(name)
        trader = object.__new__(ft.SleeveTrader)          # no downloads, no files
        trader.func = func
        trader.trained = getattr(func, "trained", False)
        # plain rules are cheap: try every setting; learning rules: the first two
        for settings in (grid if not trader.trained else grid[:2]):
            trader.settings = dict(settings)
            try:
                last = trader.rule_signal(df, fit_from, fit_to, n - 1, n)
                many = trader.rule_signal(df, fit_from, fit_to, n - 200, n)
            except Exception as e:
                raise AssertionError(f"{track} ({name}) {settings}: {e}")
            assert set(np.unique(np.asarray(last))) <= {-1, 0, 1}, (track, settings)
            assert set(np.unique(np.asarray(many))) <= {-1, 0, 1}, (track, settings)


# ------------------------------------------------------------------ 1.8 portfolio research
def _small_panels(seed=3, **kw):
    import panel
    import portfolio_lab as L
    h = panel.synthetic_hourly(n_coins=6, years=2, seed=seed, **kw)
    return panel.to_daily(h), L.hourly_panel(h)


def _cut(P, t):
    return {k: (v.loc[:t] if hasattr(v, "loc") else v) for k, v in P.items()}


def test_18_families_do_not_look_ahead():
    """Weights up to a day must be the same whether or not later prices exist."""
    import portfolio_lab as L
    D, H = _small_panels()
    for name, (func, grid, freq, _) in L.FAMILIES.items():
        P = D if freq == "daily" else H
        if func(P, **grid[0]) is None:
            continue                                         # needs data the fake panel lacks (open interest)
        t = P["ret"].index[int(len(P["ret"]) * 0.7)]
        full = func(P, **grid[0]).loc[:t]
        part = func(_cut(P, t), **grid[0])
        safe = full.index[:-2]          # rules set one row early for clock-based holds; last rows are allowed to differ
        diff = (full.loc[safe] - part.loc[safe]).abs().max().max()
        assert diff < 1e-9, f"{name} changes past weights when future data is added ({diff})"


def test_18_holdout_does_not_change_the_earlier_results():
    """Scrambling the last 12 months must not change anything before them."""
    import portfolio_lab as L
    import panel
    D = panel.synthetic_daily(n_coins=8, years=4, seed=5)
    D = {k: v.copy() if hasattr(v, "copy") else v for k, v in D.items()}
    start = D["ret"].index[-365]
    a = L.evaluate("xs_momentum", D, L.DAY, start, say=lambda *x: None)
    D["ret"].loc[start:] = D["ret"].loc[start:] * -3
    D["close"].loc[start:] = D["close"].loc[start:] * 2
    b = L.evaluate("xs_momentum", D, L.DAY, start, say=lambda *x: None)
    assert (a["oos_pnl"] - b["oos_pnl"]).abs().max() < 1e-12
    assert a["holdout_pick"] == b["holdout_pick"]


def test_18_planted_carry_is_found_and_random_markets_pass_nothing():
    import panel
    import portfolio_lab as L
    start = lambda P: P["ret"].index[-365]
    planted = panel.synthetic_daily(n_coins=14, years=5, seed=7, carry=1.0)
    res = L.evaluate("carry", planted, L.DAY, start(planted), say=lambda *x: None)
    assert L.gate(res)[0], f"carry was planted but not found: {res['oos']}"
    plain = panel.synthetic_daily(n_coins=14, years=5, seed=7)
    for name in ("carry", "xs_momentum", "ts_momentum", "reversal", "max_breakout"):
        r = L.evaluate(name, plain, L.DAY, start(plain), say=lambda *x: None)
        ok = L.gate(r)[0] and r["holdout"]["sharpe"] > 0
        assert not ok, f"{name} found an edge in random prices: {r['oos']}"


def test_18_liquidation_wipes_the_account():
    import portfolio_lab as L
    D, _ = _small_panels()
    D = dict(D)
    idx, cols = D["ret"].index, D["ret"].columns
    D["low_move"] = pd.DataFrame(-0.01, index=idx, columns=cols)
    D["high_move"] = pd.DataFrame(0.01, index=idx, columns=cols)
    D["low_move"].iloc[300, 0] = -0.5                    # a 50 % crash inside one day
    w = pd.DataFrame(0.0, index=idx, columns=cols)
    w.iloc[:, 0] = 1.0
    out = L.run(w, D, L.DAY, target_vol=None, max_gross=30)
    assert not out["wiped"]                              # 1x survives a 50 % wick
    w.iloc[:, 0] = 5.0
    out = L.run(w, D, L.DAY, target_vol=None, max_gross=30)
    assert out["wiped"] and out["equity"].iloc[-1] == 0


def test_18_monte_carlo_bigger_size_means_more_risk():
    import montecarlo as MC
    rng = np.random.default_rng(1)
    pnl = pd.Series(rng.normal(0.0008, 0.0126, 900))     # about 20 % yearly volatility
    a = MC.simulate(pnl, 1.0, paths=2000)
    b = MC.simulate(pnl, 3.0, paths=2000)
    assert b["p_dd30"] > a["p_dd30"] and b["worst5_pct"] < a["worst5_pct"]
    rows, best = MC.table(pnl, paths=2000)
    for r in rows:
        if r["vol"] == best:
            assert r["p_dd30"] < 5


def test_18_paper_test_waits_until_something_passes():
    import json
    import tempfile
    import forward_1_8 as F
    saved = (F.FOLDER, F.SUMMARY, F.PICKS)
    with tempfile.TemporaryDirectory() as tmp:
        F.FOLDER = os.path.join(tmp, "f")
        F.SUMMARY = os.path.join(F.FOLDER, "summary.json")
        F.PICKS = os.path.join(tmp, "picks.json")
        try:
            F.run(say=lambda *x: None)
            assert F.summary()["status"] == "waiting"
            with open(F.PICKS, "w") as f:                  # fake-data picks must be refused
                json.dump({"synthetic": True, "families": {"carry": {"settings": {}, "freq": "daily"}}}, f)
            F.run(say=lambda *x: None)
            assert F.summary()["status"] == "waiting"
        finally:
            F.FOLDER, F.SUMMARY, F.PICKS = saved


def test_19_families_do_not_look_ahead():
    """1.9 strategies: weights up to a day must not change when later prices are added."""
    import portfolio_lab as L
    D, _ = _small_panels()
    D = dict(D)
    rng = np.random.default_rng(7)
    D["oi_change"] = pd.DataFrame(rng.normal(0, 0.03, D["ret"].shape), index=D["ret"].index, columns=D["ret"].columns)
    for name, (func, grid, _, _, _) in L.FAMILIES_1_9.items():
        if func(D, **grid[0]) is None:
            continue
        t = D["ret"].index[int(len(D["ret"]) * 0.7)]
        full = func(D, **grid[0]).loc[:t]
        part = func(_cut(D, t), **grid[0])
        safe = full.index[:-2]
        diff = (full.loc[safe] - part.loc[safe]).abs().max().max()
        assert diff < 1e-9, f"{name} changes past weights when future data is added ({diff})"


def test_19_random_markets_give_no_edge_and_a_planted_trend_is_found():
    """On random prices the trend ensemble must not look great; on a planted trend it must."""
    import portfolio_lab as L
    import panel
    for seed in (1, 2):
        D = panel.synthetic_daily(n_coins=10, years=4, seed=seed)
        s = L.stats(L.run(L.trend_ensemble(D), D, L.DAY, None)["pnl"].iloc[300:])["sharpe"]
        assert s < 1.3, f"random prices gave trend_ensemble a Sharpe of {s}"
    D = panel.synthetic_daily(n_coins=10, years=4, seed=3, momentum=3)
    s = L.stats(L.run(L.trend_ensemble(D), D, L.DAY, None)["pnl"].iloc[300:])["sharpe"]
    assert s > 2, f"a planted trend was missed (Sharpe {s})"


def test_19_lighter_leverage_limit_is_respected():
    """The book never needs more margin than Lighter's per-coin maximum leverage allows."""
    import portfolio_lab as L
    import panel
    D = panel.synthetic_daily(n_coins=8, years=3, seed=4, momentum=2)
    w = L.ts_momentum(D, 20, False) * 40                     # ask for far too much
    W = L.run(w, D, L.DAY, None)["weights"]
    lev = pd.Series({c: L.max_lev(c) for c in W.columns})
    margin = W.abs().div(lev, axis=1).sum(axis=1)
    assert margin.max() <= L.MARGIN_USE + 1e-9, f"margin use {margin.max():.2f} is above {L.MARGIN_USE}"


def test_19_overfitting_checks_tell_noise_from_an_edge():
    """PBO is about a coin flip on pure noise and near 0 with a real edge; DSR agrees."""
    import overfit
    rng = np.random.default_rng(0)
    idx = pd.date_range("2020-01-01", periods=1600, freq="D")
    noise = pd.DataFrame(rng.normal(0, 0.01, (1600, 30)), index=idx)
    p = overfit.pbo(noise)["pbo"]
    assert 0.3 < p < 0.7, f"PBO on noise should be near 0.5, got {p}"
    edge = noise.copy()
    edge[0] = edge[0] + 0.003
    assert overfit.pbo(edge)["pbo"] < 0.1
    best = noise[noise.mean().idxmax()]
    assert overfit.deflated_sharpe(best, 938, 1 / 1600) < 0.5
    assert overfit.deflated_sharpe(edge[0], 938, 1 / 1600) > 0.95


def test_19_lighter_market_list_reads_tuples():
    """1.8 crashed reading Lighter's market list (it gives tuples, not dictionaries)."""
    import panel
    import data
    saved = data.lighter_markets
    try:
        data.lighter_markets = lambda: [("BTC", 1, "active"), ("ETH", 0, "active"), ("SOL", 2, "inactive")]
        got = panel.lighter_coins(say=lambda *x: None)
        assert got == ["BTCUSDT", "ETHUSDT"], got
        data.lighter_markets = lambda: (_ for _ in ()).throw(RuntimeError("no network"))
        assert panel.lighter_coins(say=lambda *x: None) is None
    finally:
        data.lighter_markets = saved


def test_19_paper_test_waits_and_refuses_fake_picks():
    import json
    import tempfile
    import forward_1_9 as F
    saved = (F.FOLDER, F.META, F.SUMMARY, F.PICKS)
    with tempfile.TemporaryDirectory() as tmp:
        F.FOLDER = os.path.join(tmp, "forward_1_9")
        F.META, F.SUMMARY = os.path.join(F.FOLDER, "meta.json"), os.path.join(F.FOLDER, "summary.json")
        F.PICKS = os.path.join(tmp, "picks_1_9.json")
        try:
            F.run(say=lambda *x: None)
            assert F.summary()["status"] == "waiting"
            with open(F.PICKS, "w") as f:
                json.dump({"synthetic": True, "families": {"x": {"family": "trend_ensemble", "settings": {}}}}, f)
            F.run(say=lambda *x: None)
            assert F.summary()["status"] == "waiting"
        finally:
            F.FOLDER, F.META, F.SUMMARY, F.PICKS = saved


def test_19_paper_test_shows_dollars_and_flags_orders_too_small_for_lighter():
    import json
    import tempfile
    import data
    import panel
    import forward_1_9 as F
    saved = (F.FOLDER, F.META, F.SUMMARY, F.PICKS, panel.top_up, panel.load_hourly,
             data.lighter_min_order_usd)
    with tempfile.TemporaryDirectory() as tmp:
        F.FOLDER = os.path.join(tmp, "forward_1_9")
        F.META, F.SUMMARY = os.path.join(F.FOLDER, "meta.json"), os.path.join(F.FOLDER, "summary.json")
        F.PICKS = os.path.join(tmp, "picks_1_9.json")
        fake = panel.synthetic_hourly(n_coins=6, years=2, seed=4, momentum=0.6, start="2024-06-01")
        panel.top_up = lambda *a, **k: []
        panel.load_hourly = lambda *a, **k: fake
        try:
            with open(F.PICKS, "w") as f:
                json.dump({"families": {"tsmom_28_5": {"family": "tsmom_28_5", "settings": {},
                                                       "target_vol": 0.2, "oos_sharpe": 0.8}},
                           "coins": list(panel.COINS[:6])}, f)
            # start the test 60 days before the fake data ends
            F.start_or_load()
            meta = json.load(open(F.META))
            assert meta["coins"] == list(panel.COINS[:6])     # paper test keeps the research coins
            meta["started"] = (fake["close"].index[-1] - pd.Timedelta(days=60)).floor("1D").isoformat()
            json.dump(meta, open(F.META, "w"))
            # Lighter offline -> assumed $10 minimum
            def offline():
                raise OSError("offline")
            data.lighter_min_order_usd = offline
            s = F.run(say=lambda *x: None)
            fam = s["families"]["tsmom_28_5"]
            assert s["min_order_source"].startswith("assumed")
            assert len(fam["normal_range"]) == 3 and fam["verdict"] not in ("", "too early to judge")
            assert set(fam["dollars"]) == set(fam["positions"])
            assert all(v >= 0 for v in fam["dollars"].values())
            # the account size that would let every position be placed (rounded up to $100)
            assert fam["account_needed"] > 0 and fam["account_needed"] % 100 == 0
            eq = fam["equity"]
            assert all(usd / eq * fam["account_needed"] >= 9.9 for usd in fam["dollars"].values())
            # a huge minimum makes every position too small to place
            data.lighter_min_order_usd = lambda: {c: 1e9 for c in fam["positions"]}
            s = F.run(say=lambda *x: None)
            fam = s["families"]["tsmom_28_5"]
            assert s["min_order_source"] == "Lighter's market list"
            assert sorted(fam["too_small"]) == sorted(fam["positions"])
            assert fam["account_needed"] >= 1e9
        finally:
            (F.FOLDER, F.META, F.SUMMARY, F.PICKS, panel.top_up, panel.load_hourly,
             data.lighter_min_order_usd) = saved


def test_19_monte_carlo_haircut_never_suggests_more_risk():
    import montecarlo as MC
    rng = np.random.default_rng(3)
    pnl = pd.Series(rng.normal(0.0012, 0.0105, 900))      # about Sharpe 1.8 at 20 % volatility
    rows, best = MC.table(pnl, paths=2000)
    rows_h, best_h = MC.table(pnl, paths=2000, haircut=0.5)
    assert best_h is None or (best is not None and best_h <= best)
    for a, b in zip(rows, rows_h):
        assert b["median_cut"] < a["median_pct"]           # a halved edge makes a worse median year
        assert b["p_dd30_cut"] >= a["p_dd30"]              # and a bigger chance of a 30 % drop
        assert b["median_pct"] == a["median_pct"]          # the measured row itself is unchanged
    text = "\n".join(MC.lines("x", rows_h, best_h))
    assert "only 50 % as good" in text


def test_19_profit_ladder_bigger_size_means_more_drop_and_the_pick_is_safe():
    """The profit ladder: the drop always grows with size, the marked size passes the
    'under 5 % chance of a 30 % drop if the edge halves' rule, and the next size up does not."""
    import montecarlo as MC
    rng = np.random.default_rng(5)
    pnl = pd.Series(rng.normal(0.0008, 0.0105, 900))
    rows, best = MC.ladder(pnl, paths=2000)
    drops = [r["dd_median_pct"] for r in rows]
    assert all(a > b for a, b in zip(drops, drops[1:]))          # bigger size, deeper typical drop
    assert all(r["dd_worst5_pct"] <= r["dd_median_pct"] for r in rows)
    assert best is not None
    i = [r["vol"] for r in rows].index(best)
    assert rows[i]["p_dd30_cut"] < 5
    if i + 1 < len(rows):
        assert rows[i + 1]["p_dd30_cut"] >= 5 or rows[i + 1]["p_ruin_cut"] > 0
    # % risk books get the same haircut rule
    rr, rb = MC.risk_table(pd.Series(rng.normal(0.0003, 0.004, 900)), haircut=0.5, paths=2000)
    assert all("per_month_cut" in r for r in rr) and rb in (None, 1.0, 2.0, 3.0)
    text = "\n".join(MC.ladder_lines([("combo", rows, best), ("one pot", rr, rb)]))
    assert "PROFIT LADDER" in text and "<-" in text


def test_19_order_book_numbers_from_a_crypto_com_answer():
    """orderbook.py reads Crypto.com's public answers without internet here (a saved example)."""
    import orderbook as OB
    book = {"code": 0, "result": {"instrument_name": "BTCUSD-PERP", "depth": 3, "data": [{
        "bids": [["99.9", "10", "1"], ["99.0", "100", "2"], ["99.8", "5", "1"]],
        "asks": [["100.1", "2", "1"], ["100.3", "3", "1"], ["101.0", "50", "1"]], "t": 1}]}}
    bids, asks = OB.parse_book(book)
    assert bids[0][0] == 99.9 and asks[0][0] == 100.1 and bids[1][0] == 99.8     # best first
    now = 1_000_000_000
    trades = OB.parse_trades({"code": 0, "result": {"data": [
        {"t": now - 1000, "p": "100", "q": "3", "s": "BUY"},
        {"t": now - 2000, "p": "100", "q": "1", "s": "SELL"},
        {"t": now - 10 * 60 * 1000, "p": "100", "q": "99", "s": "SELL"}]}})   # too old for the 5-minute flow
    f = OB.features(bids, asks, trades, now)
    assert abs(f["mid"] - 100.0) < 1e-9 and abs(f["spread_bps"] - 20.0) < 1e-6
    # within 0.5 % of 100: bids 99.9x10 + 99.8x5 (99.0 is too far), asks 100.1x2 + 100.3x3 (101 too far)
    assert f["bid_usd"] == round(99.9 * 10 + 99.8 * 5) and f["ask_usd"] == round(100.1 * 2 + 100.3 * 3)
    assert f["lean"] > 0.4                                  # about 3 times more waiting to buy than to sell
    assert abs(f["flow"] - 0.5) < 1e-9                      # 300 bought, 100 sold in the last 5 minutes
    assert OB.features([], asks, trades, now) is None


def test_19_book_filter_only_blocks_additions_against_the_book():
    """A buy is skipped when sellers dominate; a cut is never blocked; no snapshot = no change."""
    import forward_1_9 as F
    days = pd.date_range("2026-12-01", periods=5, freq="D", tz="UTC")
    w = pd.DataFrame({"BTCUSDT": [0.0, 0.5, 1.0, 0.2, 0.6], "ETHUSDT": [0.0, 0.5, 1.0, 0.2, 0.6]}, index=days)
    # BTC snapshots at each trade moment (the next day's 00:00), all leaning hard to the sell side
    snaps = pd.DataFrame({"lean": [-0.8] * 5}, index=days + pd.Timedelta(days=1, minutes=1))
    out, skipped = F.book_filter(w, {"BTC": snaps})
    assert list(out["BTCUSDT"]) == [0.0] * 5                # every buy is skipped, so it never goes long
    assert skipped == 4
    # a cut is never blocked: start long, then the signal cuts while sellers dominate
    cut, n_cut = F.book_filter(pd.DataFrame({"BTCUSDT": [1.0, 0.3, 0.0, 0.0, 0.0]}, index=days), {"BTC": snaps})
    assert n_cut == 0 and list(cut["BTCUSDT"]) == [1.0, 0.3, 0.0, 0.0, 0.0]
    assert list(out["ETHUSDT"]) == list(w["ETHUSDT"])       # no book recorded for ETH: unchanged
    # leaning the same way as the trade: nothing is skipped
    same, n = F.book_filter(w, {"BTC": snaps.assign(lean=0.8)})
    assert n == 0 and same.equals(w)
    # a snapshot more than 30 minutes from the trade does not count
    late, n2 = F.book_filter(w, {"BTC": snaps.set_index(snaps.index + pd.Timedelta(hours=3))})
    assert n2 == 0 and late.equals(w)


def test_19_order_book_check_finds_a_planted_signal_and_not_noise():
    """orderbook_check.py: a lean that really predicts the next hour passes; a random lean does not."""
    import orderbook_check as C
    rng = np.random.default_rng(7)
    t = pd.date_range("2026-12-14", periods=60 * 24 * 20, freq="1min", tz="UTC")   # 20 days, every minute
    lean = pd.Series(rng.uniform(-1, 1, len(t)), index=t)
    # the move over the next hour follows the lean at the start of each hour
    step = pd.Series(rng.normal(0, 0.0004, len(t)), index=t)
    hour_lean = lean.groupby(t.floor("1h")).transform("first")
    mid = 100 * (1 + step + 0.00004 * hour_lean).cumprod()
    good = C.check(pd.DataFrame({"lean": lean, "mid": mid}), "1 hour")
    assert good["n"] >= 300 and good["verdict"].startswith("points"), good
    noise = C.check(pd.DataFrame({"lean": pd.Series(rng.uniform(-1, 1, len(t)), index=t), "mid": mid}), "1 hour")
    assert noise["verdict"] == "no useful signal", noise
    short = C.check(pd.DataFrame({"lean": lean, "mid": mid}).iloc[:600], "1 hour")
    assert short["verdict"] == "not enough data yet"


def test_19_second_engine_agrees_with_the_main_engine():
    import panel
    import portfolio_lab as L
    P = panel.synthetic_daily(n_coins=6, years=3, seed=11, momentum=0.6)
    for name in ("trend_ensemble_ls", "carver_ewmac"):
        fn, kws, tv = L.FAMILIES_1_9[name][0], L.FAMILIES_1_9[name][1][0], L.FAMILIES_1_9[name][4]
        for cost in (1.0, 2.0):
            res = L.run(fn(P, **kws), P, L.DAY, tv, cost_mult=cost)
            a, b = res["pnl"], L.second_engine(res["weights"], P, cost_mult=cost)
            assert abs(L.stats(a)["sharpe"] - L.stats(b)["sharpe"]) < 0.05, name
            assert a.corr(b) > 0.999, name


def test_19_short_data_holes_are_bridged_and_long_ones_reported():
    """A 2-day archive hole must not erase the price move or blank the long
    averages; a 10-day hole is reported; a coin that stops is not carried on."""
    import panel
    h = panel.synthetic_hourly(n_coins=4, years=2, seed=3)
    coin, dead = h["close"].columns[0], h["close"].columns[1]
    idx = h["close"].index
    clean = panel.to_daily({k: v.copy() for k, v in h.items()})
    a, b = idx[24 * 300], idx[24 * 302 - 1]                  # 2 whole days missing
    c, d = idx[24 * 500], idx[24 * 510 - 1]                  # 10 whole days missing
    for k in ("close", "open", "high", "low", "volume", "ret"):
        h[k].loc[a:b, coin] = np.nan
        h[k].loc[c:d, coin] = np.nan
        h[k].loc[idx[24 * 600]:, dead] = np.nan               # coin stops trading
    D = panel.to_daily(h)
    day0, day_back = clean["close"].index[299], clean["close"].index[302]
    # the move from before the short hole to the day trading resumes is kept in full
    grown = float((1 + D["ret"][coin].loc[day0:day_back].iloc[1:]).prod())
    want = float(clean["close"][coin].loc[day_back] / clean["close"][coin].loc[day0])
    assert abs(grown - want) < 1e-9, (grown, want)
    # long rolling windows are not blanked by the short hole
    r = D["close"][coin].rolling(200, min_periods=200).mean()
    assert r.iloc[302:499].notna().all()
    holes = panel.gap_report(D)
    assert [(x[0], x[2]) for x in holes] == [(coin, 10 - panel.GAP_FILL_DAYS)], holes
    assert D["close"][dead].iloc[601:].isna().all()           # no fake prices after it stops


def test_19_paper_normal_range():
    """The paper card's normal range: a Sharpe-0.8 book at 20 % volatility is
    down after about 3 months roughly 1 time in 3, and the verdict follows."""
    import forward_1_9 as F
    lo, hi, p_down = F.normal_range(0.8, 0.20, 91)
    assert 30 <= p_down <= 38, p_down
    assert lo < 0 < hi and abs((lo + hi) / 2 - 0.8 * 0.20 * 91 / 365 * 100) < 0.2
    assert F.normal_range(None, 0.2, 30) is None and F.normal_range(0.8, 0.2, 0) is None
    assert F.range_verdict(-50.0, (lo, hi, p_down), 91).startswith("below")
    assert F.range_verdict(50.0, (lo, hi, p_down), 91).startswith("above")
    assert F.range_verdict(1.0, (lo, hi, p_down), 91) == "inside the normal range"
    assert F.range_verdict(-50.0, (lo, hi, p_down), 5) == "too early to judge"


def test_19_hour_check_finds_a_live_effect_and_a_faded_one():
    """The late-evening hours check: a planted 22:00-00:00 drift that lasts must PASS,
    one that stops at the paper's end must be called FADED, and no-cost hours line up."""
    import hour_check_1_9 as HC
    import panel
    # hour alignment: a +1 % move planted only in the row stamped 22:00 is caught at 22:00, not 21:00 or 23:00
    idx = pd.date_range("2023-01-01", periods=24 * 60, freq="1h", tz="UTC")
    r = pd.Series(0.0, index=idx)
    r[r.index.hour == 22] = 0.01
    zero = pd.Series(0.0, index=idx)
    assert abs(HC.window_pnl(r, zero, 22, hold=1).mean() - 0.01) < 1e-12
    assert HC.window_pnl(r, zero, 21, hold=1).abs().max() == 0
    assert abs(HC.window_pnl(r, zero, 22, hold=1, cost_bp=2).mean() - 0.0096) < 1e-12
    # a lasting effect passes, a faded one does not
    for lasting, want in ((True, "PASS"), (False, "FADED")):
        h = panel.synthetic_hourly(n_coins=1, years=7, seed=3, start="2019-01-01")
        c = h["ret"].columns[0]
        rr = h["ret"][c]
        plant = rr.index.hour.isin([22, 23])
        if not lasting:
            plant = plant & (rr.index <= HC.PAPER_END)
        h["ret"].loc[plant, c] = rr[plant] + 0.0006
        res = HC.check_coin(h, c)
        assert HC.verdict(res).startswith(want), (lasting, HC.verdict(res), res["rank_of_22h"])


def test_19_tsmom_sliced_is_the_average_of_the_five_check_days():
    import portfolio_lab as L
    import panel
    D = panel.synthetic_daily(n_coins=6, years=2, seed=5)
    parts = [L.tsmom_28_5(D, offset=k) for k in range(5)]
    sl = L.tsmom_28_5_sliced(D)
    assert np.allclose(sl.values, sum(parts).values / 5)
    # each slice changes on its own day, so the sliced book changes far more often than one slice
    one_changes = (parts[0].diff().abs().sum(axis=1) > 0).sum()
    all_changes = (sl.diff().abs().sum(axis=1) > 0).sum()
    assert all_changes > 3 * one_changes, (all_changes, one_changes)
    assert np.allclose(sl.abs().sum(axis=1).max(), 1.0) or sl.abs().sum(axis=1).max() <= 1.0 + 1e-9


def test_19_picks_pass_drop_only_half_and_max_breakout():
    """Paper-test picks: a pass goes in at full size; a test that failed ONLY the drop check
    goes in at half size; any other failure stays out; max_breakout always at 10 %."""
    import research_1_9 as R

    def row(name, passed, failed, tv=0.2):
        return {"name": name, "family": name, "pass": passed, "failed": failed, "target_vol": tv,
                "live_pick": {}, "oos": {"sharpe": 1.0}, "holdout": {"sharpe": 0.5},
                "dsr": 0.9, "real_vol": 20.0}
    rows = [row("good", True, []),
            row("too_big", False, ["worst drop under 30 %"]),
            row("weak", False, ["Sharpe >= 0.8"]),
            row("drop_and_holdout", False, ["worst drop under 30 %", "last 12 months (holdout) lost"]),
            row("max_breakout@20%", False, ["worst drop under 30 %"])]
    done = {"max_breakout@10%": row("max_breakout@10%", False, ["Sharpe >= 0.8"], 0.1)}
    fam = R.build_picks(rows, done, False, 0.3, [1.0, 1.3])["families"]
    assert set(fam) == {"good", "too_big_half", "max_breakout_half"}, set(fam)
    assert fam["good"]["target_vol"] == 0.2 and fam["too_big_half"]["target_vol"] == 0.1
    assert abs(fam["too_big_half"]["real_vol"] - 0.1) < 1e-12 and fam["max_breakout_half"]["target_vol"] == 0.10


def test_19_funding_gap_catches_percent_and_sign_and_shifts_longs_only():
    """funding_gap_1_9: Lighter numbers sent in percent and with the opposite sign must still
    give the right gap, and the shifted panel must charge exactly the gap on listed coins."""
    import funding_gap_1_9 as FG
    idx = pd.date_range("2025-01-01", periods=200, freq="D", tz="UTC")
    rng = np.random.default_rng(4)
    b = pd.DataFrame({"AAAUSDT": 0.0002 + rng.normal(0, 0.0001, 200)}, index=idx)
    light = {"AAAUSDT": -100 * (b["AAAUSDT"] + 0.05 / 365)}      # +5 %/yr, percent, sign flipped
    g = FG.measure_gap(light, b)["AAAUSDT"]
    assert abs(g["gap_pct_yr"] - 5.0) < 0.05, g
    assert "divided" in g["note"] and "flipped" in g["note"]
    D = {"ret": pd.DataFrame({"AAAUSDT": [np.nan] * 10 + [0.01] * 190}, index=idx), "funding": b.copy()}
    D2 = FG.shifted(D, 0.0365)
    extra = D2["funding"]["AAAUSDT"] - b["AAAUSDT"]
    assert (extra.iloc[:10] == 0).all() and abs(extra.iloc[-1] - 0.0001) < 1e-12


def test_19_survivor_check_fake_dead_coins_crash_and_stop():
    """survivor_check_1_9: the fake dead coins run up, lose about 95 % in a week, then stop
    trading (no price, no position possible), and the normal coins are untouched."""
    import survivor_check_1_9 as SC
    D, more, _ = SC.fake_inputs()
    dead = [c for c in more["ret"].columns if c.startswith("DEAD")]
    assert len(dead) == 2 and list(more["ret"].columns[:-2]) == list(D["ret"].columns)
    c = more["close"]["DEAD0USDT"]
    assert c.iloc[806] / c.iloc[799] < 0.06 and c.iloc[807:].isna().all()
    assert more["ret"]["DEAD0USDT"].iloc[:200].isna().all()
    assert D["ret"].equals(more["ret"][D["ret"].columns])


def test_19_paper_test_charges_lighter_funding_gap_when_measured():
    """forward_1_9: with no funding_gap_1_9.json the panel is unchanged; with one, every listed
    coin pays the measured gap and the note says so."""
    import json
    import tempfile
    import forward_1_9 as F
    saved = F.GAP_FILE
    import panel
    D = panel.synthetic_daily(n_coins=3, years=1, seed=2)
    with tempfile.TemporaryDirectory() as tmp:
        F.GAP_FILE = os.path.join(tmp, "gap.json")
        try:
            D1, note = F.lighter_funding(D)
            assert D1 is D and "run funding_gap" in note
            json.dump({"median_gap_pct_yr": 3.65}, open(F.GAP_FILE, "w"))
            D2, note = F.lighter_funding(D)
            extra = (D2["funding"] - D["funding"]).where(D["ret"].notna()).stack()
            assert abs(extra.mean() - 0.0001) < 1e-12 and "+3.6" in note
        finally:
            F.GAP_FILE = saved


def test_19_delay_check_catches_a_next_day_edge():
    """delay_check_1_9: a fake strategy that knows tomorrow's move is great on time and worthless
    one day late, so it is marked "depends on same-day trading"; the real families are put back."""
    import delay_check_1_9 as DC
    import portfolio_lab as L
    import panel
    import pandas as pd
    D = panel.synthetic_daily(n_coins=6, years=6, seed=4)
    peek = lambda P: (P["ret"].shift(-1) > 0).astype(float) * 2 - 1   # cheats: sees the next day
    peek = (lambda f: (lambda P: f(P).where(P["ret"].notna(), 0.0).fillna(0.0)))(peek)
    saved = dict(L.ALL_FAMILIES)
    L.ALL_FAMILIES["_peek"] = (peek, [{}], "daily", "PEEK")
    try:
        hold = D["ret"].index[-1].floor("1D") - pd.Timedelta(days=L.HOLDOUT_DAYS)
        a = L.evaluate("_peek", D, L.DAY, hold, lambda *x: None)
        b = DC.evaluate_late("_peek", D, hold, L.TARGET_VOL)
        assert a["oos"]["sharpe"] > 3 and abs(b["oos"]["sharpe"]) < 1.0
        assert DC.verdict(a, b) == "depends on same-day trading: paper only"
        assert L.ALL_FAMILIES["_peek"][0] is peek
    finally:
        L.ALL_FAMILIES.clear()
        L.ALL_FAMILIES.update(saved)


def test_19_verdict_applies_the_4b_rules():
    """verdict_1_9: a pass above the luck bar with DSR 0.95+ and every check fine is the only
    CANDIDATE; luck bar, DSR, PBO, check day and each optional check each make it paper only."""
    import verdict_1_9 as V
    base = {"luck_bar": [0.7, 1.3], "pbo": 0.2, "tsmom_days": [1.1, 1.0, 0.9, 1.2, 1.0]}
    good = {"pass": True, "failed": [], "sharpe": 1.6, "holdout": 0.9, "dsr": 0.97}
    ok_checks = {k: {"tests": {"x": {"verdict": "passes either way"}}} for k, _, _ in V.CHECKS}
    assert V.verdict("x", good, base, ok_checks)[0].startswith("CANDIDATE")
    assert V.verdict("x", good, base, ok_checks)[2] == []
    assert V.verdict("x", good, base, {})[0].startswith("CANDIDATE")          # checks only listed as not run
    assert len(V.verdict("x", good, base, {})[2]) == 3
    for change in ({"sharpe": 1.2}, {"dsr": 0.9}, {"dsr": None}):
        assert V.verdict("x", dict(good, **change), base, ok_checks)[0].startswith("paper only")
    assert V.verdict("x", good, dict(base, pbo=0.5), ok_checks)[0].startswith("paper only")
    assert V.verdict("tsmom_28_5", good, dict(base, tsmom_days=[1.2, 0.7, 1, 1, 1]), {})[0].startswith("paper only")
    for key, bad, _ in V.CHECKS:
        chk = dict(ok_checks, **{key: {"tests": {"x": {"verdict": bad + ": paper only"}}}})
        assert V.verdict("x", good, base, chk)[0].startswith("paper only")
    drop = dict(good, **{"pass": False, "failed": ["worst drop under 30 %"]})
    assert V.verdict("x", drop, base, {})[0].startswith("paper at half size")
    assert V.verdict("x", dict(drop, failed=["Sharpe 0.8+"]), base, {})[0] == "no edge"
    assert V.verdict("max_breakout@20%", good, base, {})[0].startswith("not used")
    assert V.verdict("tsmom_index_28_5", good, dict(base, index_days=[1.2, 0.6, 1, 1, 1]), {})[0].startswith("paper only")


def test_19_index_trend_is_long_or_cash_and_never_peeks():
    """H5b tsmom_index_28_5: the whole index or nothing, never short, a change only every 5 days,
    and the book up to a day does not change when later prices change."""
    import panel
    import portfolio_lab as L
    D = panel.synthetic_daily(n_coins=6, years=4, seed=3, momentum=0.6)
    w = L.tsmom_index_28_5(D)
    gross = w.sum(axis=1)
    assert (w >= 0).all().all()
    assert set(gross.round(6).unique()) <= {0.0, 1.0}
    assert 0 < (gross > 0).mean() < 1
    changed = (w.diff().abs().sum(axis=1) > 1e-12)
    pos = [i for i, c in enumerate(changed.values) if c and i > 0]
    assert all(i % 5 == 0 for i in pos)
    cut = len(w.index) - 200
    D2 = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in D.items()}
    for k in ("close", "ret"):
        if k in D2:
            D2[k].iloc[cut:] = D2[k].iloc[cut:] * (1.5 if k == "close" else -1.0)
    w2 = L.tsmom_index_28_5(D2)
    assert (w.iloc[:cut] - w2.iloc[:cut]).abs().max().max() < 1e-12


def test_19_coin_rank_drops_coins_outside_top_100():
    """CoinGecko ranks: the best-ranked token keeps a symbol; a coin outside the top 100 is not
    held from the first reading on; a day without a reading uses the last one; earlier days stay."""
    import pandas as pd
    import coin_rank
    ans = [{"symbol": "btc", "market_cap_rank": 1}, {"symbol": "BTC", "market_cap_rank": 900},
           {"symbol": "doge", "market_cap_rank": 140}, {"symbol": "eth", "market_cap_rank": None}]
    r = coin_rank.parse(ans)
    assert r == {"BTC": 1, "DOGE": 140}
    days = pd.date_range("2027-01-01", periods=6, freq="D", tz="UTC")
    w = pd.DataFrame({"BTCUSDT": 0.5, "DOGEUSDT": -0.3, "ETHUSDT": 0.2}, index=days)
    hist = {days[2]: {"BTC": 1, "DOGE": 140, "ETH": 2}, days[4]: {"BTC": 1, "DOGE": 80}}
    out, dropped = coin_rank.rank_filter(w, hist, top=100)
    assert (out.iloc[:2] == w.iloc[:2]).all().all()          # before the first reading: unchanged
    assert (out["BTCUSDT"] == 0.5).all()
    assert list(out["DOGEUSDT"]) == [-0.3, -0.3, 0.0, 0.0, -0.3, -0.3]   # day 3 carries day 2's reading
    assert list(out["ETHUSDT"]) == [0.2, 0.2, 0.2, 0.2, 0.0, 0.0]        # missing from the list = not held
    assert dropped == ["DOGE", "ETH"]
    same, none = coin_rank.rank_filter(w, {}, top=100)
    assert none == [] and same.equals(w)


# ---------------------------------------------------------------
# Doom Bot 2.0
# ---------------------------------------------------------------
def _daily20(seed=5, momentum=0.6, n_coins=8, years=4):
    import panel
    import research_2_0 as R
    D = panel.synthetic_daily(n_coins=n_coins, years=years, seed=seed, momentum=momentum)
    R.attach_dvol(D, synthetic=True, say=lambda *a: None)
    return D


def test_20_families_do_not_look_ahead():
    """2.0 strategies: weights up to a day must not change when later prices are added."""
    import research_2_0 as R
    D = _daily20()
    t = D["ret"].index[int(len(D["ret"]) * 0.8)]
    for name, func in R.FUNCS.items():
        full = func(D)
        if full is None:
            continue
        full = full.loc[:t]
        part = func(_cut(D, t))
        safe = full.index[:-2]
        diff = (full.loc[safe] - part.loc[safe]).abs().max().max()
        assert diff < 1e-9, f"{name} changes past weights when future data is added ({diff})"


def test_20_random_markets_give_no_edge():
    """On prices with no pattern at all, no 2.0 strategy may look good on average."""
    import portfolio_lab as L
    import research_2_0 as R
    sharpes = {n: [] for n in R.FUNCS}
    for seed in (21, 22, 23):
        D = _daily20(seed=seed, momentum=0.0, n_coins=10, years=5)
        for name, func in R.FUNCS.items():
            if name in R.HEDGED:                  # earns funding, not price moves: its own test below
                continue
            w = func(D)
            if w is None:
                continue
            sharpes[name].append(L.stats(L.run(w, D, L.DAY, L.TARGET_VOL)["pnl"].iloc[400:])["sharpe"])
    for name, s in sharpes.items():
        if s:
            avg = sum(s) / len(s)
            assert avg < 1.2, f"{name} found an 'edge' in random prices (average Sharpe {avg:.2f})"


def test_20_funding_harvest_earns_funding_and_ignores_price():
    """H9: the hedged book's result must not depend on price moves at all, must only
    hold coins whose funding pays, and must never use more than the account."""
    import portfolio_lab as L
    import research_2_0 as R
    D = _daily20(seed=9, momentum=0.0, n_coins=6, years=3)
    f = D["funding"].copy()
    f.iloc[:, 0] = -abs(f.iloc[:, 0])                     # coin 0: shorts always PAY funding
    f.iloc[:, 1] = 0.0                                    # coin 1: no funding at all
    D["funding"] = f
    w = R.funding_harvest(D)
    assert (w.iloc[:, 0] == 0).all() and (w.iloc[:, 1] == 0).all(), "held a coin whose funding doesn't pay"
    assert (w <= 1e-12).all().all(), "a hedged book only shorts the perp"
    assert w.abs().sum(axis=1).max() <= R.HEDGE_USE + 1e-9, "used more than the account"
    a = L.run(w, R.hedged_panel(D), L.DAY, None)["pnl"]
    D2 = dict(D)
    D2["ret"] = D["ret"] * -3 + 0.01                      # wildly different prices, same trading days
    b = L.run(w, R.hedged_panel(D2), L.DAY, None)["pnl"]
    assert (a - b).abs().max() < 1e-12, "price moves leaked into the hedged result"
    no_cost = (w.shift(1).fillna(0) * -D["funding"]).sum(axis=1)
    assert (a <= no_cost + 1e-12).all(), "costs must only take away"


def test_20_trend_bar_reads_up_down_and_waits_for_history():
    import signals
    idx = pd.date_range("2024-01-01", periods=200, freq="D", tz="UTC")
    close = pd.DataFrame({"UP": np.linspace(100, 300, 200), "DOWN": np.linspace(300, 100, 200)}, index=idx)
    s = signals.trend_score(close)
    assert s["UP"].iloc[:112].isna().all(), "the bar must wait for 112 days of history"
    assert s["UP"].iloc[-1] == 1.0 and s["DOWN"].iloc[-1] == 0.0
    snap = signals.snapshot({"close": close})["coins"]
    assert snap["UP"]["strength_pct"] == 100 and snap["DOWN"]["strength_pct"] == 0


def test_20_similar_days_finds_no_skill_in_noise():
    """The 1000-possibilities forecast must NOT claim skill on prices with no pattern,
    so the dashboard would not show its P(up)."""
    import signals
    D = _daily20(seed=31, momentum=0.0, n_coins=8, years=5)
    hold = D["close"].index[-1] - pd.Timedelta(days=365)
    r = signals.calibration(D, hold, say=lambda *a: None, every=6)
    assert r["status"] == "tested"
    assert not r["has_skill"], f"noise passed the skill check ({r['before']['skill_pct']}, {r['last_12_months']['skill_pct']})"
    # its 80 % range should hold roughly 80 % of the time even on noise
    assert 70 <= r["before"]["range_held_pct"] <= 90


def test_20_verdict_applies_the_2_0_rules():
    import research_2_0 as R
    base = {"pass": True, "failed": [], "oos": {"sharpe": 2.0}, "holdout": {"sharpe": 1.0}, "dsr": 0.99}
    assert R.verdict(base, 1.4, 0.2)[0].startswith("CANDIDATE")
    assert R.verdict(dict(base, dsr=0.5), 1.4, 0.2)[0] == "paper at half size"
    assert R.verdict(base, 1.4, 0.9)[0] == "paper at half size"              # same trade as a 1.9 book
    assert R.verdict(dict(base, oos={"sharpe": 1.2}), 1.4, 0.2)[0] == "paper at half size"
    drop = dict(base, **{"pass": False, "failed": R.DROP_ONLY})
    assert R.verdict(drop, 1.4, 0.2)[0].startswith("paper at half size (failed only the drop")
    assert R.verdict(dict(drop, holdout={"sharpe": -0.1}), 1.4, 0.2)[0] == "no edge"
    assert R.verdict(dict(base, **{"pass": False, "failed": ["Sharpe at least 0.8"]}), 1.4, 0.2)[0] == "no edge"


def test_20_dvol_download_pages_and_saves():
    """DVOL pages are joined, saved, and the next call only asks for new days."""
    import json as _json
    import shutil
    import tempfile
    import research_2_0 as R
    day = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp() * 1000)
    pages = [{"data": [[day("2024-01-03"), 1, 1, 1, 53.0], [day("2024-01-04"), 1, 1, 1, 54.0]],
              "continuation": day("2024-01-03")},
             {"data": [[day("2024-01-01"), 1, 1, 1, 51.0], [day("2024-01-02"), 1, 1, 1, 52.0]],
              "continuation": None}]
    asked = []

    class Answer:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_open(req, timeout=0):
        asked.append(req.full_url)
        return Answer(_json.dumps({"result": pages.pop(0) if pages else {"data": []}}).encode())

    tmp, saved_dir, saved_open = tempfile.mkdtemp(), config.DATA_DIR, R.urllib.request.urlopen
    try:
        config.DATA_DIR = tmp
        R.urllib.request.urlopen = fake_open
        s = R.download_dvol("BTC", say=lambda *a: None)
        assert list(s.values) == [51.0, 52.0, 53.0, 54.0]
        assert "end_timestamp=" + str(day("2024-01-03")) in asked[1], "second page must continue from the first"
        R.download_dvol("BTC", say=lambda *a: None)          # second call: from 3 days before the last saved day
        assert "start_timestamp=" + str(day("2024-01-01")) in asked[-1]
    finally:
        config.DATA_DIR, R.urllib.request.urlopen = saved_dir, saved_open
        shutil.rmtree(tmp, ignore_errors=True)


def test_20_nightly_runs_once_a_day_after_0040_utc():
    import autorun
    from datetime import datetime, timezone
    saved = autorun.last_nightly
    try:
        autorun.last_nightly = lambda: None
        assert autorun.nightly_due(), "never run -> due"
        autorun.last_nightly = lambda: {"finished": "2026-12-14T00:45:00+00:00"}
        assert not autorun.nightly_due(datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))
        assert autorun.nightly_due(datetime(2026, 12, 15, 0, 41, tzinfo=timezone.utc))
        assert not autorun.nightly_due(datetime(2026, 12, 14, 20, 0, tzinfo=timezone.utc))
        autorun.last_nightly = lambda: {"finished": "2026-12-13T00:50:00+00:00"}
        assert not autorun.nightly_due(datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc))
        assert autorun.nightly_due(datetime(2026, 12, 13, 21, 0, tzinfo=timezone.utc)), "older than 20 hours -> due"
    finally:
        autorun.last_nightly = saved


def test_20_nightly_keeps_old_results_when_download_fails():
    import json as _json
    import shutil
    import sys
    import tempfile
    import nightly
    tmp = tempfile.mkdtemp()
    out = os.path.join(tmp, "nightly_2_0.json")
    with open(out, "w") as f:
        _json.dump({"finished": "x", "signals": {"day": "2026-12-01"}, "steps": {}}, f)
    saved = (nightly.OUT, nightly.get_data, sys.argv)
    try:
        nightly.OUT = out
        nightly.get_data = lambda s: (_ for _ in ()).throw(RuntimeError("no internet"))
        sys.argv = ["nightly.py"]
        assert nightly.main() == 1
        with open(out) as f:
            got = _json.load(f)
        assert got["signals"] == {"day": "2026-12-01"}, "yesterday's signals must stay on the page"
        assert got["steps"]["data"]["ok"] is False
    finally:
        nightly.OUT, nightly.get_data, sys.argv = saved
        shutil.rmtree(tmp, ignore_errors=True)


def _fake_1_9_results(folder):
    import json as _json
    os.makedirs(os.path.join(folder, "forward_1_9"), exist_ok=True)
    fam = {"equity": 1006.0, "return_pct": 0.6, "positions": {"BTC": 0.35, "DOGE": -0.1},
           "dollars": {"BTC": 350.0, "DOGE": 100.0}, "ref_prices": {"BTC": 100000.0, "DOGE": 0.30},
           "too_small": ["DOGE"], "gross_leverage": 0.45}
    with open(os.path.join(folder, "forward_1_9", "summary.json"), "w") as f:
        _json.dump({"status": "running", "start_cash": 1000.0, "as_of": "2026-12-13", "days": 1,
                    "families": {"max_breakout_half": fam}}, f)


def test_20_live_positions_show_the_right_profit():
    import shutil
    import tempfile
    import live
    tmp = tempfile.mkdtemp()
    saved = live.RES
    try:
        live.RES = tmp
        _fake_1_9_results(tmp)
        rows, accounts, status = live.positions_1_9({"BTC": 101000.0, "DOGE": 0.27})
        btc = [r for r in rows if r["coin"] == "BTC"][0]
        doge = [r for r in rows if r["coin"] == "DOGE"][0]
        assert btc["side"] == "long" and abs(btc["pnl_usd"] - 3.5) < 1e-9 and btc["pnl_pct"] == 1.0
        assert doge["side"] == "short" and abs(doge["pnl_usd"] - 10.0) < 1e-6, "a short gains when price falls"
        assert doge["too_small"], "orders under Lighter's minimum must be flagged"
        assert accounts[0]["start"] == 1000.0 and status["status"] == "running"
        rows, _, _ = live.positions_1_9({})                  # no live prices: no made-up profit
        assert all(r["pnl_usd"] is None for r in rows)
    finally:
        live.RES = saved
        shutil.rmtree(tmp, ignore_errors=True)


def test_20_dashboard_answers_and_guards_its_button():
    import json as _json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    import app
    import live
    saved = live.live_prices
    live.live_prices = lambda max_age=5: {"at": 0, "px": {}, "ok": False, "note": "test"}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        for path in ("/", "/doom.js", "/doom.css", "/healthz"):
            assert urllib.request.urlopen(base + path, timeout=10).status == 200, path
        data = _json.loads(urllib.request.urlopen(base + "/api/live", timeout=30).read())
        for key in ("positions", "accounts", "signals", "autotest", "feeds"):
            assert key in data, key
        for path, method, code in (("/api/run_tests_now", "POST", 403), ("/../config.py", "GET", 404)):
            try:
                urllib.request.urlopen(urllib.request.Request(base + path, method=method, data=b"" if method == "POST" else None), timeout=10)
                assert False, f"{path} should have been refused"
            except urllib.error.HTTPError as e:
                assert e.code == code, (path, e.code)
    finally:
        live.live_prices = saved
        srv.shutdown()
        srv.server_close()


def test_20_monthly_report_writes_and_compares():
    import shutil
    import tempfile
    import live
    import monthly_report as M
    tmp = tempfile.mkdtemp()
    saved = (M.RESULTS, M.HISTORY, live.RES, live.live_prices)
    try:
        M.RESULTS, M.HISTORY, live.RES = tmp, os.path.join(tmp, "history"), tmp
        live.live_prices = lambda max_age=5: {"at": 0, "px": {"BTC": 101000.0}, "ok": True, "note": ""}
        _fake_1_9_results(tmp)
        os.makedirs(M.HISTORY)
        with open(os.path.join(M.HISTORY, "monthly_2_0_2000-01-01.json"), "w") as f:
            f.write('{"accounts": {"New-high buyer, half size": -1.0}, "checks": {}}')
        path = M.main_2_0()
        text = open(path, encoding="utf-8").read()
        assert "Paper accounts" in text and "New-high buyer" in text
        assert "-1.0 % last report -> 0.6 % now" in text, "the change since last month must be shown"
    finally:
        M.RESULTS, M.HISTORY, live.RES, live.live_prices = saved
        shutil.rmtree(tmp, ignore_errors=True)


def test_20_tidy_moves_old_copies_and_never_deletes():
    import shutil
    import tempfile
    import tidy_2_0 as T
    tmp = tempfile.mkdtemp()
    saved = (T.HERE, T.ARCHIVE, T.WEB)
    try:
        T.HERE, T.ARCHIVE, T.WEB = tmp, os.path.join(tmp, "archive"), os.path.join(tmp, "web")
        os.makedirs(T.ARCHIVE)
        os.makedirs(T.WEB)
        os.makedirs(os.path.join(tmp, "results"))
        for p in ("archive/zones.py", "zones.py", "app.py", "web/index.html", "web/app.js", "results/zones.py"):
            with open(os.path.join(tmp, p), "w") as f:
                f.write("x")
        moved = T.tidy(say=lambda *a: None)
        assert {m[0] for m in moved} == {"zones.py", "web/app.js"}
        for p in ("archive/zones.py", "archive/old_copies/zones.py", "archive/web_old/app.js",
                  "app.py", "web/index.html", "results/zones.py"):
            assert os.path.exists(os.path.join(tmp, p)), p
        assert T.tidy(say=lambda *a: None) == []
    finally:
        T.HERE, T.ARCHIVE, T.WEB = saved
        shutil.rmtree(tmp, ignore_errors=True)


def test_20_auto_paper_starts_only_real_passes_and_freezes():
    """A 2.0 idea that passes gets a paper account by itself; fake-data results never start one;
    at most 4; and a later research run never changes a running account."""
    import json as _json
    import shutil
    import tempfile
    import forward_2_0 as F
    import research_2_0 as R
    tmp = tempfile.mkdtemp()
    saved = (F.FOLDER, F.META, F.SUMMARY, F.RESEARCH)
    try:
        F.FOLDER, F.META, F.SUMMARY = tmp, os.path.join(tmp, "meta.json"), os.path.join(tmp, "summary.json")
        F.RESEARCH = os.path.join(tmp, "research.json")
        rows = [{"name": n, "title": n, "status": "paper at half size", "sharpe": 1.0} for n in R.TESTS]
        with open(F.RESEARCH, "w") as f:
            _json.dump({"synthetic": True, "rows": rows}, f)
        meta, added = F.update_meta(pd.Timestamp("2026-12-14", tz="UTC"), say=lambda *a: None)
        assert added == [], "fake-data results must never start a paper test"
        rows[0]["status"] = "CANDIDATE: paper test 3 months, then real money only on your yes"
        rows[1]["status"] = "no edge"
        with open(F.RESEARCH, "w") as f:
            _json.dump({"synthetic": False, "rows": rows}, f)
        meta, added = F.update_meta(pd.Timestamp("2026-12-14", tz="UTC"), say=lambda *a: None)
        assert len(added) == F.MAX_ACCOUNTS and rows[1]["name"] not in added
        assert meta["families"][rows[0]["name"]]["target_vol"] == 0.20
        assert meta["families"][rows[2]["name"]]["target_vol"] == 0.10
        rows[0]["status"] = "paper at half size"                  # research changes its mind later
        with open(F.RESEARCH, "w") as f:
            _json.dump({"synthetic": False, "rows": rows}, f)
        meta2, added2 = F.update_meta(pd.Timestamp("2026-12-20", tz="UTC"), say=lambda *a: None)
        assert added2 == [] and meta2["families"][rows[0]["name"]]["target_vol"] == 0.20
        assert meta2["families"][rows[0]["name"]]["started"].startswith("2026-12-14")
    finally:
        F.FOLDER, F.META, F.SUMMARY, F.RESEARCH = saved
        shutil.rmtree(tmp, ignore_errors=True)


def test_20_hedged_paper_account_shows_funding_not_price():
    """A passing funding harvest gets a 0.5x hedged paper account, and the dashboard shows its
    coins as hedged with no price profit (price moves cancel in that trade)."""
    import json as _json
    import shutil
    import tempfile
    import forward_2_0 as F
    import live
    tmp = tempfile.mkdtemp()
    saved = (F.FOLDER, F.META, F.SUMMARY, F.RESEARCH, F.F.min_orders, live.RES)
    try:
        F.FOLDER, F.META, F.SUMMARY = tmp, os.path.join(tmp, "meta.json"), os.path.join(tmp, "summary.json")
        F.RESEARCH = os.path.join(tmp, "research.json")
        F.F.min_orders = lambda say=print: ({}, "test")
        with open(F.RESEARCH, "w") as f:
            _json.dump({"synthetic": False, "rows": [{"name": "funding_harvest", "title": "harvest",
                        "status": "paper at half size", "sharpe": 3.0}]}, f)
        D = _daily20(seed=11, momentum=0.0, n_coins=6, years=3)
        F.F._write(F.META, {"families": {}, "start_cash": F.START_CASH})
        s = F.run(say=lambda *a: None, D=D)
        fam = s["families"]["funding_harvest"]
        assert fam["hedged"] and fam["size"] == "0.5x, price hedged", fam["size"]
        assert all(v < 0 for v in fam["positions"].values()), "the perp leg is always short"
        assert fam["gross_leverage"] <= 0.5 * 0.84
        live.RES = os.path.dirname(tmp)
        rows, accounts, _ = live.positions_1_9({c: 1.0 for c in fam["positions"]}, folder=os.path.basename(tmp))
        assert rows and all(r["side"] == "hedged" and r["pnl_usd"] is None for r in rows)
        assert "funding" in accounts[0]["about"]
    finally:
        F.FOLDER, F.META, F.SUMMARY, F.RESEARCH, F.F.min_orders, live.RES = saved
        shutil.rmtree(tmp, ignore_errors=True)


def _btc_hourly_walk(seed=3, years=7):
    import numpy as np
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2019-01-01", periods=int(years * 365 * 24), freq="1h", tz="UTC")
    steps = rng.normal(0, 0.006, len(idx))
    return pd.Series(30000 * np.exp(np.cumsum(steps)), index=idx)


def test_20_event_dates_are_the_official_ones():
    """CPI and jobs-report days come from the BLS lists, not a first-Friday guess."""
    import event_odds as E
    t = E.event_table()
    def has(kind, stamp):
        return ((t["kind"] == kind) & (t["time"] == pd.Timestamp(stamp, tz="UTC"))).any()
    assert has("CPI", "2023-03-14 12:30"), "CPI 14 Mar 2023, 8:30 New York (summer time) = 12:30 UTC"
    assert has("JOBS", "2023-03-10 13:30"), "jobs report 10 Mar 2023 (not the first Friday), winter time"
    assert not has("JOBS", "2023-03-03 13:30")
    assert has("FOMC", "2024-09-18 18:00")
    future = t[(t["kind"] == "JOBS") & (t["time"] > pd.Timestamp("2027-01-01", tz="UTC"))]
    assert len(future) and future["estimated"].all(), "jobs dates after the official list are marked estimated"
    assert not t[t["kind"] == "CPI"]["estimated"].any()


def test_20_event_odds_finds_nothing_in_noise_and_finds_a_planted_jump():
    """Random prices: event days look like normal days and no lean is claimed for most kinds.
    Prices that jump 4 % right after every CPI: the tool must see it (up, big, not a coin flip)."""
    import numpy as np
    import event_odds as E
    close = _btc_hourly_walk()
    now = close.index[-1] + pd.Timedelta(hours=1)
    rep = E.compute(close, now=now)
    flips = [rep["kinds"][k]["h24"]["coin_flip"] for k in ("CPI", "FOMC", "JOBS")]
    assert sum(flips) >= 2, flips
    for k in ("CPI", "FOMC", "JOBS"):
        b = rep["kinds"][k]["h24"]["bigger_than_normal"]
        assert 0.6 < b < 1.5, (k, b)
    # plant a +4 % jump in the hour after each CPI release
    logp = np.log(close)
    jump = pd.Series(0.0, index=close.index)
    for t in E.event_table().query("kind == 'CPI'")["time"]:
        h = t.floor("h")
        if h in jump.index:
            jump.loc[h] += 0.04
    planted = np.exp(logp + jump.cumsum())
    rep2 = E.compute(planted, now=now)
    c = rep2["kinds"]["CPI"]["h4"]
    assert not c["coin_flip"] and c["p_up"] > 90, c
    assert c["bigger_than_normal"] > 3, c


def test_20_event_odds_does_not_use_moves_after_now():
    """An event whose 24-hour outcome is not known yet must not be counted."""
    import event_odds as E
    close = _btc_hourly_walk()
    t = E.event_table()
    cpi = t[(t["kind"] == "CPI") & (t["time"] < close.index[-1])]["time"].iloc[-1]
    cut = close.loc[:cpi + pd.Timedelta(hours=10)]
    rep = E.compute(cut, now=cut.index[-1] + pd.Timedelta(hours=1))
    n_cut = rep["kinds"]["CPI"]["h24"]["past_events"]
    rep_full = E.compute(close.loc[:cpi + pd.Timedelta(days=3)],
                         now=cpi + pd.Timedelta(days=3))
    assert rep_full["kinds"]["CPI"]["h24"]["past_events"] == n_cut + 1


def test_20_news_card_counts_hours_from_now():
    """The dashboard works out 'in X hours' at view time, not at the nightly run."""
    import json as _json
    import shutil
    import tempfile
    import live
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    tmp = tempfile.mkdtemp()
    saved = live.RES
    try:
        live.RES = tmp
        soon = (_dt.now(_tz.utc) + _td(hours=30)).isoformat()
        gone = (_dt.now(_tz.utc) - _td(days=3)).isoformat()
        with open(os.path.join(tmp, "nightly_2_0.json"), "w") as f:
            _json.dump({"event_odds": {"made": gone, "kinds": {}, "next": [
                {"kind": "CPI", "name": "US inflation (CPI)", "time": gone, "estimated": False, "hours_away": 5},
                {"kind": "CPI", "name": "US inflation (CPI)", "time": soon, "estimated": False, "hours_away": 999}]}}, f)
        v = live.news_view()
        assert v["ready"] and len(v["next"]) == 1, v
        assert 29 < v["next"][0]["hours_away"] <= 30
        assert "in 30 h" in v["plain"] or "in 29 h" in v["plain"], v["plain"]
        live.RES = os.path.join(tmp, "nothing")
        assert live.news_view()["ready"] is False
    finally:
        live.RES = saved
        shutil.rmtree(tmp, ignore_errors=True)

def test_20_headline_bar_averages_every_coin():
    """The one headline bar is the average of the coin bars; 'strong' means 5 or 6 of 6 checks up."""
    import json as _json
    import shutil
    import tempfile
    import live
    tmp = tempfile.mkdtemp()
    saved = live.RES
    try:
        live.RES = tmp
        coins = {"BTC": {"strength_pct": 100, "checks": {}}, "ETH": {"strength_pct": 50, "checks": {}},
                 "SOL": {"strength_pct": 83, "checks": {}}}
        with open(os.path.join(tmp, "nightly_2_0.json"), "w") as f:
            _json.dump({"signals": {"day": "2026-12-13", "coins": coins}}, f)
        v = live.signals_view()
        assert v["overall_pct"] == 78, v["overall_pct"]
        assert v["strong_coins"] == ["BTC", "SOL"], v["strong_coins"]
        live.RES = os.path.join(tmp, "none")
        assert live.signals_view()["overall_pct"] is None
    finally:
        live.RES = saved
        shutil.rmtree(tmp, ignore_errors=True)

def test_20_dead_price_feed_is_not_asked_every_refresh():
    """After a failed price read the dashboard waits about 30 s before trying again,
    and it never waits for a slow feed."""
    import live
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise ConnectionError("feed down")
    saved_get, saved_prices = live.requests.get, dict(live._prices)
    try:
        live.requests.get = boom
        live._prices.update(at=0.0, ok=True, px={"BTC": 1.0}, note="")
        p = live.live_prices()
        assert p["ok"] is False and p["px"] == {"BTC": 1.0}   # old prices kept, marked stale
        for _ in range(5):
            live.live_prices()
        assert len(calls) == 1, len(calls)                    # no new try inside the wait
        live._prices["at"] = live.time.time() - 60            # pretend the wait is over
        live.live_prices(wait=True)
        assert len(calls) == 2, len(calls)

        # A hanging feed never makes the dashboard wait: stale prices come back at once.
        def slow(*a, **k):
            live.time.sleep(1.0)
            raise ConnectionError("slow")
        live.requests.get = slow
        live._prices["at"] = live.time.time() - 60
        t0 = live.time.time()
        live.live_prices()
        assert live.time.time() - t0 < 0.5, "the dashboard waited for the price feed"
        live.time.sleep(1.3)                                    # let the background read finish
    finally:
        live.requests.get = saved_get
        live._fetching = False
        live._prices.clear()
        live._prices.update(saved_prices)


def run_all():
    """Run every test. Returns how many failed (used by run_all.py)."""
    saved = (config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS, config.TAKER_FEE, config.LATENCY_SECONDS)
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS", name)
            except AssertionError as e:
                failed += 1
                print("FAIL", name, e)
            except Exception as e:             # a crash is a failure too, and the other tests still run
                failed += 1
                print("FAIL", name, f"crashed: {type(e).__name__}: {e}")
            finally:
                (config.HALF_SPREAD_BPS, config.SLIPPAGE_BPS,
                 config.TAKER_FEE, config.LATENCY_SECONDS) = saved
    print("all passed" if not failed else f"{failed} failed")
    return failed


if __name__ == "__main__":
    run_all()


def test_201_tidy_keeps_the_chart_library():
    """2.0.1: the chart file must survive tidy (2.0 moved it to archive, so no chart showed)."""
    import shutil
    import tempfile
    import tidy_2_0 as T
    tmp = tempfile.mkdtemp()
    saved = (T.HERE, T.ARCHIVE, T.WEB)
    try:
        T.HERE, T.ARCHIVE, T.WEB = tmp, os.path.join(tmp, "archive"), os.path.join(tmp, "web")
        os.makedirs(T.WEB)
        for name in ("index.html", "doom.js", "doom.css", "lightweight-charts.js"):
            with open(os.path.join(T.WEB, name), "w") as f:
                f.write("x")
        assert T.tidy(say=lambda *a: None) == []
        assert os.path.exists(os.path.join(T.WEB, "lightweight-charts.js"))
    finally:
        T.HERE, T.ARCHIVE, T.WEB = saved
        shutil.rmtree(tmp, ignore_errors=True)


def test_201_chart_candles_checks_its_inputs_and_falls_back():
    import pandas as pd
    import chart
    for bad in (("FAKE", "1h"), ("BTC", "7m")):
        try:
            chart.candles(*bad)
            assert False, bad
        except ValueError:
            pass
    saved = (chart._market_ids, chart._binance)
    t = pd.date_range(end="2026-12-14", periods=50, freq="1h", tz="UTC")
    try:
        chart._cache.clear()
        chart._market_ids = lambda: {}
        chart._binance = lambda coin, res, count: pd.DataFrame(
            {"time": t, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5}).tail(count)
        d = chart.candles("sol", "1h", 30)
        assert d["coin"] == "SOL" and d["source"] == "Binance" and len(d["candles"]) == 30
        assert d["candles"][-1]["time"] == int(t[-1].timestamp())
    finally:
        chart._market_ids, chart._binance = saved
        chart._cache.clear()


def test_201_page_has_the_chart():
    here = os.path.dirname(os.path.abspath(__file__))
    page = open(os.path.join(here, "web", "index.html"), encoding="utf-8").read()
    js = open(os.path.join(here, "web", "doom.js"), encoding="utf-8").read()
    assert 'id="chart"' in page and "/lightweight-charts.js" in page
    assert page.index("/lightweight-charts.js") < page.index("/doom.js")
    assert "renderChart" in js and os.path.exists(os.path.join(here, "web", "lightweight-charts.js"))
