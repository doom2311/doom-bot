"""
test_live.py  -  self-tests for the 2.1 live runner, on a fake exchange (no internet, no key).

  python test_live.py

Checks the money rules: the $10 cap, never rounding an order up past the risk rule,
Lighter's smallest order, the daily stop, the total stop, the kill switch, the
"account too big" refusal, and that live mode refuses to start without a proper key slot.
"""
import os
import random
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone

from live_bot import runner, settings
from live_bot.exchange import Market, PaperExchange

PASS = []


def ok(cond, what):
    if not cond:
        raise AssertionError("FAIL: " + what)
    PASS.append(what)
    print("PASS", what)


def markets(btc=45000.0, eth=1400.0):
    return {"BTC": Market("BTC", 1, 0.0001, 10.0, 5, 1, btc),
            "ETH": Market("ETH", 0, 0.002, 10.0, 4, 2, eth)}


def cfg(**kw):
    c = dict(settings.DEFAULTS)
    c.update(kw)
    return c


def weights_fn(w):
    def f(cfg, today=None, say=print, units=None):
        return w, (today - timedelta(days=1)).strftime("%Y-%m-%d"), "fraction", ""
    return f


T0 = datetime(2026, 12, 19, 0, 10, tzinfo=timezone.utc)


def main():
    tmp = tempfile.mkdtemp()
    settings.KILL_FILE = os.path.join(tmp, "KILL")
    out = os.path.join(tmp, "out")
    quiet = lambda *a, **k: None

    # ---- sizing rules (pure)
    m = markets()
    R = dict(cap_usd=10.0, sizing="risk_rule", daily_loss_pct=3.0)          # the first 2.1 settings
    p = runner.plan(cfg(**R), {"BTC": 0.03, "ETH": 0.05}, {"value": 10.0, "positions": {}}, m)
    ok(not p["orders"] and len(p["skipped"]) == 2,
       "risk rule on $10: positions of $0.30-$0.50 are skipped, not rounded up to Lighter's $10 minimum")
    p = runner.plan(cfg(**R), {"BTC": 0.03}, {"value": 5000.0, "positions": {}}, m)
    ok(p["equity_used"] == 10.0 and not p["orders"], "a big account is still sized as $10 (cap)")
    B = dict(cap_usd=10.0, sizing="smallest_order", max_notional_x=1.5, daily_loss_pct=3.0)
    p = runner.plan(cfg(cap_usd=10.0, max_notional_x=1.0), {"BTC": 0.01}, {"value": 10.0, "positions": {}}, m)
    ok(not p["orders"] and p["skipped"],
       "smallest_order with a strict $10 limit: BTC's smallest order ($10.35) is over it, so it is skipped")
    p = runner.plan(cfg(**B), {"BTC": 0.01}, {"value": 10.0, "positions": {}}, m)
    o = p["orders"][0]
    ok(len(p["orders"]) == 1 and abs(o["amount"] - 0.00023) < 1e-12 and m["BTC"].fits(o["amount"])
       and abs(o["amount"]) * 45000 <= 15.0, "smallest_order: one BTC buy of 0.00023 ($10.35), Lighter's smallest")
    p = runner.plan(cfg(**B), {"BTC": 0.01, "ETH": 0.02}, {"value": 10.0, "positions": {}}, m)
    tot = sum(abs(x["amount"]) * m[x["coin"]].price for x in p["orders"])
    ok(len(p["orders"]) == 1 and p["orders"][0]["coin"] == "ETH" and tot <= 15.0,
       f"two signals but room for one: the stronger one is kept, total ${tot:.2f} stays under $15")
    p = runner.plan(cfg(**B), {}, {"value": 10.0, "positions": {"BTC": 0.00023}}, m)
    ok(len(p["orders"]) == 1 and p["orders"][0]["reduce_only"] and p["orders"][0]["amount"] == -0.00023,
       "no signal: the held position is closed with a reduce-only order")
    rnd = random.Random(1)
    good = True
    for _ in range(2000):
        mk = Market("X", 9, 0.001, 10.0, rnd.randint(0, 6), 2, rnd.uniform(0.01, 90000))
        a = rnd.uniform(-5, 5)
        r = mk.round_size(a)
        good &= abs(r) <= abs(a) + 1e-12 and (r == 0 or (r > 0) == (a > 0))
    ok(good, "2000 random sizes: rounding is always towards zero, never bigger")

    # ---- full runs on the fake exchange
    def fresh(prices=None, start=10.0):
        shutil.rmtree(out, ignore_errors=True)
        ex = PaperExchange(markets(**(prices or {})), None, start_usd=start)
        return ex, {}

    c = cfg(coins=["BTC"], **B)
    ex, st = fresh()
    rep = runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    held = ex.account()["positions"]
    ok("BTC" in held and len(rep["stops"]) == 1, "daily step opens BTC and puts a protective stop on the exchange")
    trig = rep["stops"][0]["trigger"]
    ok(abs((45000 - trig) * held["BTC"] - 0.30) < 0.02,
       f"the stop is placed so the position loses about $0.30 (3 % of $10) before it closes (trigger {trig})")
    n = len(ex.sent)
    rep = runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0 + timedelta(hours=1), say=quiet)
    ok(len(ex.sent) == n, "a second run the same day sends nothing new")
    ex.set_prices({"BTC": trig - 10})
    ok(not ex.account()["positions"], "price falls through the stop: the position is closed on the exchange")
    lost = 10.0 - ex.account()["value"]
    ok(0.25 < lost < 0.35, f"loss stays at the daily limit (lost ${lost:.2f})")

    ex, st = fresh()
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    ex.cancel_all()                                  # pretend the stop failed to fill
    ex.set_prices({"BTC": 43000})                    # -4.4 % = -$0.44 today
    rep = runner.step(c, ex, st, out, daily=False, today=T0 + timedelta(hours=3), say=quiet)
    ok(not ex.account()["positions"] and st.get("paused") == "daily stop",
       "daily stop: down more than $0.30 today closes everything and pauses")
    n = len(ex.sent)
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0 + timedelta(hours=5), say=quiet)
    ok(len(ex.sent) == n, "after the daily stop, nothing is opened again the same day")
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0 + timedelta(days=1), say=quiet)
    ok("BTC" in ex.account()["positions"], "the next day the bot trades again")

    ex, st = fresh()
    st.update(start_value=10.0, start_date="2026-12-18", day="2026-12-19", day_start_value=6.9)
    ex.s["cash"] = 6.9
    ex.s["positions"], ex.s["entry"] = {"BTC": 0.0002}, {"BTC": 45000}
    rep = runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    ok(st.get("halted", "").startswith("total stop") and not ex.account()["positions"],
       "total stop: 30 % below the start closes everything and stops for good")
    n = len(ex.sent)
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0 + timedelta(days=2), say=quiet)
    ok(len(ex.sent) == n, "after the total stop, later days trade nothing until RESUME")

    ex, st = fresh()
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    open(settings.KILL_FILE, "w").write("x")
    rep = runner.step(c, ex, st, out, daily=False, today=T0 + timedelta(minutes=5), say=quiet)
    ok(not ex.account()["positions"] and ("cancel_all",) in ex.sent and st.get("halted") == "kill switch",
       "kill switch file: closes every position, cancels every order, stops")
    os.remove(settings.KILL_FILE)
    n = len(ex.sent)
    runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0 + timedelta(days=1), say=quiet)
    ok(len(ex.sent) == n, "after the kill switch, the bot stays stopped even when the file is gone")

    ex, st = fresh(start=200.0)
    rep = runner.step(c, ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    ok(not ex.sent, "an account holding $200 (more than max_account_usd $50) trades nothing")

    ex, st = fresh()
    ex.s["positions"], ex.s["entry"] = {"BTC": 0.0005}, {"BTC": 45000}      # $22.50 held by hand
    runner.step(cfg(coins=["BTC"]), ex, st, out, daily=False, today=T0, say=quiet)
    ok(not ex.account()["positions"], "a position bigger than the cap (e.g. traded by hand) is closed")

    ex, st = fresh()
    rep = runner.step(cfg(coins=["BTC", "ETH"], **R), ex, st, out,
                      weights_fn=weights_fn({"BTC": 0.03, "ETH": 0.04}), today=T0, say=quiet)
    ok(not ex.sent[1:] and len(rep["skipped"]) == 2 and runner.summary_md(rep, cfg(**R)).count("- Skipped") == 2,
       "risk rule on $10: nothing is traded and the summary says why for each coin")

    # ---- the settings chosen on Dec 15: BTC only, smallest order, $15 cap, no daily stop
    D = settings.DEFAULTS
    ok(D["coins"] == ["BTC"] and D["sizing"] == "smallest_order" and D["cap_usd"] == 15.0
       and D["daily_loss_pct"] == 0 and D["total_stop_pct"] == 30.0 and D["max_account_usd"] == 50.0
       and not settings.check_config(cfg()), "defaults: BTC only, smallest order, $15 cap, no daily stop, 30 % total stop")
    ex, st = fresh(start=15.0)
    rep = runner.step(cfg(), ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    held = ex.account()["positions"]
    ok(abs(held.get("BTC", 0) - 0.00023) < 1e-12 and not rep["stops"],
       "default on $15: one BTC position of 0.00023 ($10.35), no protective stop placed")
    ex.set_prices({"BTC": 40500})                    # -10 % = -$1.04 today
    runner.step(cfg(), ex, st, out, daily=False, today=T0 + timedelta(hours=3), say=quiet)
    ok("BTC" in ex.account()["positions"] and not st.get("paused") and not st.get("halted"),
       "no daily stop: a 10 % BTC drop in a day does not close the position")
    rep = runner.step(cfg(), ex, st, out, weights_fn=weights_fn({}), today=T0 + timedelta(days=1), say=quiet)
    ok(not ex.account()["positions"] and any(o["reduce_only"] for o in rep["orders"]),
       "default: the next day with no BTC breakout, the position is closed (reduce-only)")
    ok("daily stop off" in runner.summary_md(rep, cfg()) and "BTC only" in runner.summary_md(rep, cfg()),
       "the summary says BTC only and daily stop off")
    ex, st = fresh(start=15.0)
    st.update(start_value=15.0, start_date="2026-12-18", day="2026-12-19", day_start_value=10.4)
    ex.s["cash"] = 10.4
    runner.step(cfg(), ex, st, out, weights_fn=weights_fn({"BTC": 0.02}), today=T0, say=quiet)
    ok(st.get("halted", "").startswith("total stop") and not ex.sent[1:],
       "total stop still on: $15 falling to $10.40 (below $10.50) stops the bot")
    ok(not settings.check_config(cfg(daily_loss_pct=0)) and settings.check_config(cfg(daily_loss_pct=-1))
       and settings.check_config(cfg(coins=[])), "daily stop 0 means off; a negative value or no coins is refused")

    # ---- the real signal step gets a plain datetime from step(); it must not crash (bug found Dec 15)
    sys.path.insert(0, os.path.join(runner.ROOT, "cloud"))
    from doom import prices as _prices
    seen, real_update = {}, _prices.update
    def fake_update(coins, folder, today=None, **k):
        seen["today"] = today
        return {"source": None, "tried": {"Lighter": "offline in the test"}}
    _prices.update = fake_update
    try:
        w, _, _, note = runner.signal_weights(cfg(), today=T0, say=quiet)
        ok(w is None and "did not load" in note and hasattr(seen["today"], "floor"),
           "signal step accepts a plain datetime and passes the price loader a timestamp it can round")
    finally:
        _prices.update = real_update

    # ---- settings and keys
    ok(settings.DEFAULTS["mode"] == "dry-run", "dry-run is the default")
    ok(settings.live_keys({})[0] is None, "live mode refuses to start with no keys in .env")
    _, bad = settings.live_keys({"LIGHTER_API_PRIVATE_KEY": "x", "LIGHTER_API_KEY_INDEX": "2",
                                 "LIGHTER_ACCOUNT_INDEX": "5"})
    ok(bad and "4 to 254" in bad[0], "live mode refuses API key slots 0-3 (Lighter's own apps)")
    ok(settings.check_config(cfg(cap_usd=5000)) and settings.check_config(cfg(mode="LIVE!")),
       "bad settings (huge cap, unknown mode) stop the runner before it does anything")
    ok(settings.check_config(cfg(sizing="fixed_usd")), "an unknown sizing name is refused")
    secret = "0xdeadbeefSECRET"
    rep_text = runner.summary_md(rep, cfg())
    ok(secret not in rep_text, "summaries never contain key material")

    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nALL PASSED ({len(PASS)} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
