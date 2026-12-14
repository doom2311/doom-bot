"""
forward_1_9.py  -  Doom Bot 1.9 paper test (fake money).

After research_1_9.py, results/picks_1_9.json lists what passed, with frozen
settings and the size each was tested at. Each one gets its own $1,000 of fake
money here, so you can see them one by one. max_breakout always runs at half
size (10 % yearly volatility), as agreed after 1.8, even though it did not pass.

    python forward_1_9.py            update once and print where it stands
    (the dashboard also updates it, about once an hour)

mix_funding at 2 % risk is NOT repeated here: it already runs in the 1.7
paper tests (results/forward_1_7_*), and the dashboard shows it next to these.

Catch-up is free: every strategy only looks at candles that already closed, so
recomputing from the start day gives exactly what a bot running all along
would have done. A laptop that was off for a week loses nothing.

Settings freeze on the first run (results/forward_1_9/meta.json). Delete that
folder to start again with new picks.

Nothing here sends an order or uses a key. Prices: Binance public data.
"""
import math
import json
import os

import pandas as pd

import config
import data
import panel
import portfolio_lab as L

FOLDER = os.path.join(config.RESULTS_DIR, "forward_1_9")
META = os.path.join(FOLDER, "meta.json")
SUMMARY = os.path.join(FOLDER, "summary.json")
PICKS = os.path.join(config.RESULTS_DIR, "picks_1_9.json")
START_CASH = 1000.0
ASSUMED_MIN_ORDER = 10.0     # dollars, used only if Lighter's list can't be read


def min_orders(say=print):
    """Lighter's smallest order per coin in dollars, and where the numbers came from."""
    try:
        mins = data.lighter_min_order_usd()
        if mins:
            return mins, "Lighter's market list"
    except Exception as e:
        say(f"paper test: could not read Lighter's order minimums ({type(e).__name__}); assuming ${ASSUMED_MIN_ORDER:.0f}")
    return {}, f"assumed ${ASSUMED_MIN_ORDER:.0f}"


def _read(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)


def start_or_load():
    meta = _read(META)
    if meta:
        return meta
    picks = _read(PICKS)
    if not picks or not picks.get("families") or picks.get("synthetic"):
        return None
    meta = {"started": pd.Timestamp.now(tz="UTC").floor("1D").isoformat(),
            "families": picks["families"], "start_cash": START_CASH,
            "coins": picks.get("coins")}
    _write(META, meta)
    return meta


def normal_range(sharpe, vol, days):
    """Where a paper result should land after `days` if the backtest is right.
    sharpe and vol (yearly, e.g. 0.20) come from the backtest before the holdout.
    Returns (low %, high %, chance of being down %): 90 % of the time the result
    is between low and high. A short test lands below zero surprisingly often:
    a Sharpe-0.8 book at 20 % volatility is down after 3 months about 1 time in 3."""
    if not sharpe or not vol or days < 1:
        return None
    t = days / 365.0
    mu = sharpe * vol * t                      # expected return so far
    sd = vol * math.sqrt(t)                    # how much it normally wanders
    p_down = 0.5 * math.erfc(mu / sd / math.sqrt(2))
    return round((mu - 1.645 * sd) * 100, 1), round((mu + 1.645 * sd) * 100, 1), round(p_down * 100)


def range_verdict(ret_pct, rng, days):
    """One plain line comparing a paper result with its normal range."""
    if rng is None:
        return ""
    if days < 14:
        return "too early to judge"
    lo, hi, _ = rng
    if ret_pct < lo:
        return "below the normal range: worth checking"
    if ret_pct > hi:
        return "above the normal range: likely luck, don't raise size"
    return "inside the normal range"


GAP_FILE = os.path.join(config.RESULTS_DIR, "funding_gap_1_9.json")


def lighter_funding(D):
    """Prices come from Binance, but the trades would be on Lighter, where longs pay more
    funding. If funding_gap_1_9.py has measured the gap, charge it here too (longs pay it,
    shorts earn it). Returns the panel and a note for the dashboard."""
    gap = (_read(GAP_FILE) or {}).get("median_gap_pct_yr")
    if gap is None:
        return D, "Binance funding (run funding_gap_1_9.py to use Lighter's)"
    import funding_gap_1_9 as FG
    return FG.shifted(D, gap / 100.0), f"Binance funding {gap:+.1f} % a year (Lighter's measured gap)"


def family_pnl(info, D, transform=None):
    """Daily fake-money results of one family, and what it holds right now.
    transform (optional) changes the family's raw daily positions before sizing (the book filter)."""
    func = L.ALL_FAMILIES[info["family"]][0]
    if info["family"] == "tsmom_28_5":
        func = L.tsmom_28_5_sliced          # all 5 check days at once (decided before the run)
    if info["family"] == "tsmom_index_28_5":
        func = L.tsmom_index_28_5_sliced    # the same for H5b
    w = func(D, **(info.get("settings") or {}))
    if w is None:
        raise RuntimeError("not enough data for this one yet")
    if transform is not None:
        w = transform(w)
    r = L.run(w, D, L.DAY, info.get("target_vol"))
    return r["pnl"], r["weights"].iloc[-1]


# ---------------------------------------------------------------
# Order-book filter (1.9, paper only, never part of the backtest or the luck count)
# ---------------------------------------------------------------
# Rule, fixed before any data exists: when the daily rebalance would ADD to a position
# (a bigger long, a bigger short, or a flip), check Crypto.com's book for that coin at the
# moment of the trade (00:00 UTC, within 30 minutes). If the book leans against the trade
# by more than 0.3 (lean below -0.3 for a buy, above +0.3 for a sell), skip that addition
# and keep yesterday's position. Cutting a position is never blocked.
# No snapshot that day (laptop off, coin not recorded) = no filter, the same as the plain version.
BOOK_LEAN = 0.3
BOOK_WINDOW = pd.Timedelta(minutes=30)


def book_at(snaps, when):
    """The book's lean nearest to `when` (within 30 minutes), or None."""
    if snaps is None or len(snaps) == 0:
        return None
    i = snaps.index.get_indexer([when], method="nearest")[0]
    if i < 0 or abs(snaps.index[i] - when) > BOOK_WINDOW:
        return None
    return float(snaps["lean"].iloc[i])


def book_filter(w, books, lean=BOOK_LEAN):
    """w: raw daily positions (rows = days, columns like 'BTCUSDT'); books: coin -> snapshots.
    Returns (filtered positions, how many additions were skipped)."""
    out = w.copy()
    skipped = 0
    for col in w.columns:
        snaps = books.get(col.replace("USDT", ""))
        if snaps is None or len(snaps) == 0:
            continue
        for k in range(1, len(w)):
            prev, new = out[col].iloc[k - 1], w[col].iloc[k]
            when = w.index[k] + pd.Timedelta(days=1)       # the day's candle closes, then the trade
            buy, sell = new > prev and new > 0, new < prev and new < 0
            if not (buy or sell):
                continue
            b = book_at(snaps, when)
            if b is None:
                continue
            if (buy and b < -lean) or (sell and b > lean):
                out.iloc[k, out.columns.get_loc(col)] = prev
                skipped += 1
    return out, skipped


def book_filter_track(fams, D, start, say=print, universe=None):
    """Run the best paper strategy twice, plain and with the book filter, from the first recorded day."""
    import orderbook
    books = {c: orderbook.load(c) for c in orderbook.COINS}
    have = [b.index[0] for b in books.values() if len(b)]
    if not have:
        return {"status": "waiting", "note": "No order-book snapshots yet. They record while app.py runs"
                " (or run python orderbook.py)."}
    name = max(fams, key=lambda n: fams[n].get("oos_sharpe") or -9)
    since = max(start, min(have).floor("1D"))
    count = {}

    universe = universe or (lambda w: w)

    def filt(w):
        f, count["skipped"] = book_filter(universe(w), books)
        return f

    plain, _ = family_pnl(fams[name], D, transform=universe)
    filtered, _ = family_pnl(fams[name], D, transform=filt)
    a, b = plain.loc[plain.index >= since], filtered.loc[filtered.index >= since]
    days_with_book = len({t.floor("1D") for bk in books.values() for t in bk.index})
    return {"status": "running", "strategy": name, "since": since.strftime("%Y-%m-%d"),
            "days": int(len(a)), "days_with_book": days_with_book,
            "plain_pct": round(float(((1 + a).prod() - 1) * 100), 2),
            "filtered_pct": round(float(((1 + b).prod() - 1) * 100), 2),
            "skipped": int(count.get("skipped", 0)), "lean": BOOK_LEAN,
            "note": "Crypto.com's book, not Lighter's. Judge only after several weeks; paper only."}


def run(say=print):
    meta = start_or_load()
    if not meta:
        _write(SUMMARY, {"status": "waiting",
                         "note": "Nothing to paper-test yet. Run python research_1_9.py first."})
        say("1.9 paper test: nothing to test yet (run research_1_9.py first).")
        return None
    fams = meta["families"]
    # Same coins as the research run (only those Lighter lists). Older picks files have no
    # coin list: then ask Lighter, and fall back to all 20 if its list can't be read.
    coins = meta.get("coins") or panel.lighter_coins(say) or list(panel.COINS)
    panel.top_up(coins, say)
    need_oi = any(v["family"] == "oi_aggressor" for v in fams.values())
    D = panel.to_daily(panel.load_hourly(coins, with_oi=need_oi, recent=True))
    today = pd.Timestamp.now(tz="UTC").floor("1D")
    D = {k: v.loc[v.index < today] for k, v in D.items()}            # whole days only
    start = pd.Timestamp(meta["started"])
    D, funding_note = lighter_funding(D)

    mins, min_source = min_orders(say)
    # coins that fell out of CoinGecko's top 100 are not held (from the first saved rank on)
    import coin_rank
    hist = coin_rank.history()
    dropped_all = set()

    def universe(w):
        f, gone = coin_rank.rank_filter(w, hist)
        dropped_all.update(gone)
        return f

    out, curves = {}, {}
    for name, info in fams.items():
        try:
            pnl, book = family_pnl(info, D, transform=universe)
        except Exception as e:
            say(f"1.9 paper test: {name} failed this time ({type(e).__name__}: {e})")
            continue
        p = pnl.loc[pnl.index >= start]
        eq = START_CASH * (1 + p).cumprod()
        st = L.stats(p) if len(p) > 2 else {"sharpe": None, "max_dd": 0.0}
        book = book[book.abs() > 0.001].sort_values()
        equity_now = float(eq.iloc[-1]) if len(eq) else START_CASH
        # a real account holds each position in dollars; Lighter refuses orders below its minimum
        dollars = {c.replace("USDT", ""): round(abs(float(x)) * equity_now, 2) for c, x in book.items()}
        too_small = [c for c, usd in dollars.items() if usd < mins.get(c, ASSUMED_MIN_ORDER)]
        # smallest account (rounded up to $100) at which every position held now is at least Lighter's minimum
        need = [mins.get(c.replace("USDT", ""), ASSUMED_MIN_ORDER) / abs(float(x)) for c, x in book.items()]
        account_needed = int(math.ceil(max(need) / 100.0) * 100) if need else 0
        ret_pct = round(float(((1 + p).prod() - 1) * 100), 2)
        vol = info.get("target_vol") or info.get("real_vol")
        rng = normal_range(info.get("oos_sharpe"), vol, len(p))
        out[name] = {"equity": round(float(eq.iloc[-1]), 2) if len(eq) else START_CASH,
                     "return_pct": ret_pct,
                     "normal_range": list(rng) if rng else None,
                     "verdict": range_verdict(ret_pct, rng, len(p)),
                     "sharpe": st.get("sharpe"), "max_dd_pct": st.get("max_dd"),
                     "size": f"{int(info['target_vol'] * 100)} % yearly volatility"
                             if info.get("target_vol") else "the paper's own sizing",
                     "positions": {c.replace("USDT", ""): round(float(x), 3) for c, x in book.items()},
                     "gross_leverage": round(float(book.abs().sum()), 2),
                     "dollars": dollars, "too_small": too_small, "account_needed": account_needed,
                     # 2.0: the price each position was (re)set at: the close of the last whole day
                     # (the paper test rebalances once a day at 00:00 UTC). The dashboard's live P&L
                     # is measured from here.
                     "ref_prices": {c.replace("USDT", ""): float(D["close"][c].iloc[-1]) for c in book.index},
                     "settings": info.get("settings")}
        curves[name] = eq
    if not out:
        return None
    eq_all = pd.concat(curves, axis=1).ffill().fillna(START_CASH).sum(axis=1)
    total = START_CASH * len(curves)
    summary = {"status": "running", "started": meta["started"],
               "updated": pd.Timestamp.now(tz="UTC").isoformat(),
               "days": int(len(eq_all)), "start_cash": total,
               "as_of": f"{D['close'].index[-1]:%Y-%m-%d}",
               "equity": round(float(eq_all.iloc[-1]), 2) if len(eq_all) else total,
               "return_pct": round(float((eq_all.iloc[-1] / total - 1) * 100), 2) if len(eq_all) else 0.0,
               "families": out, "min_order_source": min_source, "funding_note": funding_note,
               "book_filter": _safe_book(fams, D, start, say, universe),
               "rank_note": (f"CoinGecko top {coin_rank.TOP} rule since {min(hist):%Y-%m-%d}; coins it has kept out: "
                             f"{', '.join(sorted(dropped_all)) or 'none'}") if hist else
                            "CoinGecko ranks not read yet (they are read once a day)",
               "equity_curve": [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in eq_all.items()][-400:]}
    _write(SUMMARY, summary)
    say(f"1.9 paper test: {summary['days']} days, {len(out)} strategies, {summary['return_pct']} % in total.")
    return summary


def _safe_book(fams, D, start, say, universe=None):
    try:
        return book_filter_track(fams, D, start, say, universe)
    except Exception as e:
        return {"status": "error", "note": f"{type(e).__name__}: {e}"[:200]}


def summary():
    return _read(SUMMARY)


if __name__ == "__main__":
    s = run()
    if s:
        print(json.dumps({k: v for k, v in s.items() if k != "equity_curve"}, indent=1))
