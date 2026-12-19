"""
test_live_cloud.py  -  self-tests for the 2.2 GitHub live runner (fake exchange, no internet, no key).

  python test_live_cloud.py

The workflow runs these before every daily step. If one fails, the run stops before any order.
"""
import io
import contextlib
from datetime import datetime, timedelta, timezone

import live_cloud
from live_bot import settings
from live_bot.exchange import Market, PaperExchange

PASS = []
T0 = datetime(2026, 12, 19, 0, 25, tzinfo=timezone.utc)
FAKE_KEY = "deadbeef" * 10
FAKE_ACCT = "918273645"


def ok(cond, what):
    if not cond:
        raise AssertionError("FAIL: " + what)
    PASS.append(what)
    print("PASS", what)


def markets():
    return {"BTC": Market("BTC", 1, 0.0001, 10.0, 5, 1, 100000.0)}     # smallest order 0.0001 BTC = $10


def signal(on):
    def f(cfg, today=None, say=print, units=None):
        day = (today - timedelta(days=1)).strftime("%Y-%m-%d")
        return ({"BTC": 0.5} if on else {}), day, "fraction", ""
    return f


class FakeLive(PaperExchange):
    """Stands in for the real exchange in live mode: records what it was asked to send."""
    name = "fake lighter"


def live_env(**kw):
    e = {"DOOM_LIVE": "on", "GITHUB_EVENT_NAME": "schedule", "LIGHTER_API_KEY_INDEX": "4",
         "LIGHTER_ACCOUNT_INDEX": FAKE_ACCT, "LIGHTER_API_PRIVATE_KEY": FAKE_KEY}
    e.update(kw)
    return e


def run(env, sig=True, account=None, built=None):
    acc = account or {"cash": 15.0, "positions": {}, "entry": {}, "stops": {}}
    holder = {}

    def make_live(keys, cfg):
        ex = FakeLive(markets(), None)
        ex.s = {k: (dict(v) if isinstance(v, dict) else v) for k, v in acc.items()}
        holder["ex"], holder["keys"] = ex, keys
        if built is not None:
            built.append(keys)
        return ex

    def reader(a):
        ex = PaperExchange(markets(), None)
        ex.s = {k: (dict(v) if isinstance(v, dict) else v) for k, v in acc.items()}
        return ex.account()

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code, md = live_cloud.run(env, make_live=make_live, markets_fn=lambda coins: markets(),
                                  reader=reader, weights_fn=signal(sig), today=T0)
    return code, md, holder.get("ex"), buf.getvalue()


def main():
    settings.KILL_FILE = "/nonexistent/doom-bot-KILL"

    # ---- the switch
    ok(live_cloud.read_mode({})[0] == "dry-run", "no DOOM_LIVE setting means dry run")
    ok(live_cloud.read_mode({"DOOM_LIVE": "off"})[0] == "dry-run", "DOOM_LIVE off means dry run")
    ok(live_cloud.read_mode({"DOOM_LIVE": "yes"})[0] == "dry-run", "any word but on or close means dry run")
    ok(live_cloud.read_mode({"DOOM_LIVE": " On "})[0] == "live", "DOOM_LIVE on means real orders")
    ok(live_cloud.read_mode({"DOOM_LIVE": "close"})[0] == "close", "DOOM_LIVE close is the kill switch")

    # ---- dry run never builds the real exchange
    built = []
    code, md, ex, _ = run({"GITHUB_EVENT_NAME": "schedule"}, built=built)
    ok(not built and code == 0 and "Would send: market BTC +0.0003" in md and "size 2x" in md,
       "dry run, pretend $15 account: would buy 2x ($30 of BTC), nothing real built")
    code, md, ex, _ = run({"GITHUB_EVENT_NAME": "schedule", "LIGHTER_ACCOUNT_INDEX": FAKE_ACCT,
                           "LIGHTER_API_PRIVATE_KEY": FAKE_KEY}, sig=False,
                          account={"cash": 15.0, "positions": {"BTC": 0.0001}, "entry": {"BTC": 100000.0},
                                   "stops": {}}, built=built)
    ok(not built and "Would send: market BTC -0.0001" in md and "read from Lighter" in md,
       "dry run on the real account: reads the held position, would close it, sends nothing")

    # ---- live mode refuses without proper settings
    for env, why in ((live_env(LIGHTER_API_PRIVATE_KEY=""), "no key"),
                     (live_env(LIGHTER_ACCOUNT_INDEX=""), "no account number"),
                     (live_env(LIGHTER_API_KEY_INDEX="2"), "key slot below 4"),
                     (live_env(LIGHTER_API_KEY_INDEX=""), "no key slot"),
                     (live_env(GITHUB_EVENT_NAME="pull_request"), "a pull request event"),
                     (live_env(GITHUB_EVENT_NAME="push"), "a push event")):
        built = []
        code, md, ex, _ = run(env, built=built)
        ok(code == 1 and not built and "Nothing was sent" in md, f"live refuses with {why}, sends nothing")

    # ---- live trading
    code, md, ex, _ = run(live_env())
    ok(code == 0 and ex.account()["positions"] == {"BTC": 0.0003}, "live, signal on: opens 2x the $15 account ($30)")
    held = {"cash": 15.0, "positions": {"BTC": 0.0003}, "entry": {"BTC": 100000.0}, "stops": {}}
    code, md, ex, _ = run(live_env(), account=held)
    ok([s for s in ex.sent if s[0] == "market"] == [], "a second run the same day adds nothing (reads the position)")
    code, md, ex, _ = run(live_env(), sig=False, account=held)
    ok(ex.account()["positions"] == {} and ("market", "BTC", -0.0003, True) in ex.sent,
       "live, signal off: closes the held position with a reduce-only order")

    # ---- 2x sizing details
    code, md, ex, _ = run(live_env(), account={"cash": 12.0, "positions": {}, "entry": {}, "stops": {}})
    ok(ex.account()["positions"] == {"BTC": 0.00024}, "2x of a $12 account: $24 of BTC, rounded down")
    code, md, ex, _ = run(live_env(), account={"cash": 40.0, "positions": {}, "entry": {}, "stops": {}})
    ok(ex.account()["positions"] == {"BTC": 0.0003}, "2x is counted on at most $15: a $40 account still opens $30")
    code, md, ex, _ = run(live_env(), account={"cash": 4.9, "positions": {}, "entry": {}, "stops": {}})
    ok(not [s for s in ex.sent if s[0] == "market"], "2x below Lighter's $10 minimum: opens nothing")
    up = {"cash": 15.0, "positions": {"BTC": 0.0003}, "entry": {"BTC": 70000.0}, "stops": {}}
    code, md, ex, _ = run(live_env(), account=up)
    ok(not [s for s in ex.sent if s[0] == "market"],
       "a held 2x position that grew with the price is kept as it is, not trimmed")
    m0 = markets()
    from live_bot import runner
    p = runner.plan(dict(settings.DEFAULTS, sizing="leverage", leverage=2.0, max_notional_x=2.0),
                    {"BTC": 0.5}, {"value": 15.0, "positions": {}}, m0)
    ok(abs(p["orders"][0]["amount"] - 0.0003) < 1e-12 and p["orders"][0]["amount"] * 100000.0 >= m0["BTC"].min_order_usd(),
       "the 2x order clears Lighter's minimum")
    ok(not settings.check_config(dict(settings.DEFAULTS, sizing="leverage", leverage=2.0, max_notional_x=2.0))
       and settings.check_config(dict(settings.DEFAULTS, sizing="leverage", leverage=4.0, max_notional_x=4.0)),
       "settings check: 2x is allowed, more than 3x is refused")

    # ---- kill switch, total stop, too big
    code, md, ex, _ = run(live_env(DOOM_LIVE="close"), sig=True, account=held)
    ok(ex.account()["positions"] == {} and not [s for s in ex.sent if s[0] == "market" and s[2] > 0],
       "close: closes everything and opens nothing even with the signal on")
    fell = {"cash": 15.0, "positions": {"BTC": 0.0003}, "entry": {"BTC": 115000.0}, "stops": {}}   # down $4.50
    code, md, ex, _ = run(live_env(), sig=True, account=fell)
    ok("Total stop" in md and ex.account()["positions"] == {} and ("market", "BTC", -0.0003, True) in ex.sent,
       "total stop with a 2x position: $10.50 reached, closes the position, opens nothing")
    low = {"cash": 10.0, "positions": {}, "entry": {}, "stops": {}}
    code, md, ex, _ = run(live_env(), sig=True, account=low)
    ok("Total stop" in md and not [s for s in ex.sent if s[0] == "market"],
       "total stop: an account at $10 (30 % below $15) opens nothing")
    big = {"cash": 80.0, "positions": {}, "entry": {}, "stops": {}}
    code, md, ex, _ = run(live_env(), sig=True, account=big)
    ok("more than max_account_usd" in md and not [s for s in ex.sent if s[0] == "market"],
       "an account above $50 trades nothing")

    # ---- nothing secret is ever printed
    for env in (live_env(), live_env(DOOM_LIVE="off"), live_env(DOOM_LIVE="close"), live_env(LIGHTER_API_KEY_INDEX="1")):
        code, md, ex, out = run(env, account=held)
        ok(FAKE_KEY not in md + out and FAKE_ACCT not in md + out,
           f"DOOM_LIVE={env['DOOM_LIVE']}, slot {env['LIGHTER_API_KEY_INDEX']}: key and account number never printed")

    print(f"\nALL {len(PASS)} PASSED")


if __name__ == "__main__":
    main()
