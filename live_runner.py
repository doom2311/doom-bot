"""
live_runner.py  -  Doom Bot 2.1: the breakout champion on Lighter with a small capped balance.

Starts in DRY-RUN: it reads Lighter's real prices and market rules, and trades a pretend
$15 account. No key needed, nothing is sent. Real orders only after YOU set
"mode": "live" in live_config.json and fill .env (see LIVE_2_1.md).

  python live_runner.py            one run now (daily step if not done today, else safety check)
  python live_runner.py --watch    keep running: safety check every 5 minutes, daily step after 00:05 UTC
  python live_runner.py --check    show what the account can and can't trade on Lighter today (sends nothing)
  python live_runner.py --kill     close every position, cancel every order, stop
  python live_runner.py --resume   start again after a kill switch or total stop
  python live_runner.py --status   print the last summary
"""
import argparse
import os
import sys
import time
import traceback

from live_bot import runner, settings
from live_bot.exchange import LighterExchange, PaperExchange, lighter_markets


def make_exchange(cfg, say=print):
    if cfg["mode"] == "live":
        keys, bad = settings.live_keys(settings.read_env())
        if bad:
            raise SystemExit("Live mode can't start: " + "; ".join(bad) + ". Nothing was sent.")
        return LighterExchange(keys, cfg["coins"], float(cfg["max_slippage_pct"]) / 100)
    markets = lighter_markets(cfg["coins"])
    return PaperExchange(markets, os.path.join(settings.OUT, "paper_account.json"), start_usd=float(cfg["cap_usd"]))


def state_path(cfg):
    return os.path.join(settings.OUT, f"state_{cfg['mode'].replace('-', '')}.json")


def one_run(cfg, daily=True, say=print):
    ex = make_exchange(cfg, say)
    path = state_path(cfg)
    state = runner.read_json(path, {}) or {}
    try:
        rep = runner.step(cfg, ex, state, settings.OUT, daily=daily, say=say)
    finally:
        runner.write_json(path, state)
        ex.close()
    md = runner.save_report(rep, cfg, settings.OUT)
    return rep, md


def check(cfg):
    """What can cap_usd trade? Reads Lighter's public market list only."""
    m = lighter_markets(cfg["coins"])
    cap = float(cfg["cap_usd"])
    print(f"Lighter's smallest order per coin vs a ${cap:.0f} account (read now):\n")
    limit = cap * float(cfg["max_notional_x"])
    print(f"{'Coin':6} {'Price':>12} {'Smallest order':>15}  Fits the ${limit:.2f} limit?")
    for c in cfg["coins"]:
        if c not in m:
            print(f"{c:6} {'':>12} {'not listed':>15}")
            continue
        mo = m[c].smallest_size() * m[c].price
        print(f"{c:6} {m[c].price:>12,.4f} {('$%.2f' % mo):>15}  {'yes' if mo <= limit + 1e-9 else 'no'}")
    print(f"\nSizing is '{cfg['sizing']}'. With 'smallest_order' the bot holds one position at the smallest\n"
          "order above when the coin closes at its 20-day high, and closes it when the signal ends.\n"
          "If a coin says 'no', its smallest order is over the limit and the bot will skip it.")


def main():
    ap = argparse.ArgumentParser(description="Doom Bot 2.1 live runner")
    g = ap.add_mutually_exclusive_group()
    for a in ("--watch", "--check", "--kill", "--resume", "--status"):
        g.add_argument(a, action="store_true")
    args = ap.parse_args()

    cfg = settings.load_config()
    bad = settings.check_config(cfg)
    if bad:
        print("live_config.json has problems, nothing done:\n- " + "\n- ".join(bad))
        return 1
    os.makedirs(settings.OUT, exist_ok=True)

    if args.status:
        p = os.path.join(settings.OUT, "daily_summary.md")
        print(open(p, encoding="utf-8").read() if os.path.exists(p) else "No run yet.")
        return 0
    if args.check:
        check(cfg)
        return 0
    if args.resume:
        if input("Type RESUME to let the bot trade again: ").strip() != "RESUME":
            print("Not resumed.")
            return 1
        if os.path.exists(settings.KILL_FILE):
            os.remove(settings.KILL_FILE)
        st = runner.read_json(state_path(cfg), {}) or {}
        st.pop("halted", None)
        st.pop("kill_now", None)
        runner.write_json(state_path(cfg), st)
        print("Resumed. The next run trades again.")
        return 0
    if args.kill:
        open(settings.KILL_FILE, "w").write("created by live_runner.py --kill\n")
        rep, md = one_run(cfg, daily=False)
        print(md)
        return 0

    print(f"Mode: {cfg['mode'].upper()}" + ("  (REAL MONEY)" if cfg["mode"] == "live" else "  (no real orders)"))
    if not args.watch:
        rep, md = one_run(cfg)
        print(md)
        return 0
    last_daily = None
    while True:
        try:
            now = runner.now_utc()
            due = (now.hour, now.minute) >= (int(cfg["run_hour_utc"]), 5)
            today = now.strftime("%Y-%m-%d")
            rep, md = one_run(cfg, daily=due and last_daily != today)
            if due:
                last_daily = today
            print(md)
            if rep["state"].get("halted"):
                print("Stopped. Run RESUME.bat to start again.")
                return 0
        except SystemExit:
            raise
        except Exception:
            traceback.print_exc()
            runner.log_event(settings.OUT, "error", text=traceback.format_exc()[-1500:])
        time.sleep(300)


if __name__ == "__main__":
    sys.exit(main())
