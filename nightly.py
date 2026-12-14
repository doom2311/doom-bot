"""
nightly.py  -  Doom Bot 2.0: the automatic re-test (you don't have to run anything).

app.py starts this by itself once a day (00:40 UTC = 6:10 AM in India), at start-up
if the last run is over 20 hours old, and when you press "Run tests now".
You can also run it by hand:

    python nightly.py              normal run
    python nightly.py --synthetic  fake data, only to check that it works
    python nightly.py --full       also redo the slow weekly part now
    python nightly.py --monthly    also write the monthly report now (it writes itself on the 1st)

Every night (a few minutes):
  1. Adds the newest days of prices and funding for our coins (Binance public data).
  2. Signal strength per coin (signals.py) and whether strong readings did better before.
  3. The "1000 similar days" forecast for every coin, and its calibration test.
     Plus event_odds.py: how BTC moved after past CPI, Fed and jobs-report days.
  4. The 2.0 research tests (research_2_0.py) that have not run yet.
Once a week (or with --full; slower):
  5. research_1_9.py --fresh, then verdict_1_9.py: every 1.9 test again on the newest
     data, with the last 12 months as the never-tuned check. The paper tests are NOT
     changed by this: their settings stay frozen. A new pick only ever comes from you.
  6. research_2_0.py again from scratch on the newest data.
On the 1st of each month:
  7. The monthly report (monthly_report.py), results/doom_bot_report_<date>.md.

Writes results/nightly_2_0.json (the dashboard reads it). Nothing here trades or uses a key.
"""
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone

import pandas as pd

import config
import panel
import signals

HERE = os.path.dirname(os.path.abspath(__file__))
RES = config.RESULTS_DIR
OUT = os.path.join(RES, "nightly_2_0.json")
WEEKLY_DAYS = 7


def say(*a):
    print(*a, flush=True)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)   # first run: results\ may not exist yet
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)


def coins_to_use():
    """The coins of the 1.9 paper test (only coins Lighter lists), else Lighter's list, else all."""
    meta = read(os.path.join(RES, "forward_1_9", "meta.json")) or {}
    return meta.get("coins") or panel.lighter_coins(say) or list(panel.COINS)


def get_data(synthetic):
    if synthetic:
        say("FAKE data (only to check the script works).")
        return panel.synthetic_daily(n_coins=14, years=6, seed=11, momentum=0.6)
    coins = coins_to_use()
    say(f"Adding the newest days for {len(coins)} coins...")
    panel.download_all(coins, say)
    return panel.load_daily(coins)


def run_script(args):
    """Run another research script in its own process; returns its exit code."""
    say(f"\n--- python {' '.join(args)} ---")
    return subprocess.call([sys.executable, *args], cwd=HERE)


def main():
    synthetic = "--synthetic" in sys.argv
    out_path = OUT.replace(".json", "_synthetic.json") if synthetic else OUT
    started = now_iso()
    t0 = time.time()
    old = read(out_path) or {}
    report = {"started": started, "synthetic": synthetic, "steps": {}}

    def step(name, fn):
        t = time.time()
        try:
            report[name] = fn()
            report["steps"][name] = {"ok": True, "seconds": round(time.time() - t)}
        except Exception as e:
            say(f"{name} failed: {type(e).__name__}: {e}")
            traceback.print_exc()
            report["steps"][name] = {"ok": False, "note": f"{type(e).__name__}: {e}"[:200]}
            report[name] = old.get(name)          # keep yesterday's answer on the page

    try:
        D = get_data(synthetic)
    except Exception as e:                        # no internet or no history: keep yesterday's page
        say(f"Could not get the coin history: {type(e).__name__}: {e}")
        traceback.print_exc()
        kept = dict(old)
        kept["steps"] = dict(old.get("steps") or {})
        kept["steps"]["data"] = {"ok": False, "note": f"coin history not available: {type(e).__name__}"[:200]}
        kept["finished"] = now_iso()
        write(out_path, kept)
        say("Nightly re-test stopped: no data. Yesterday's results stay on the dashboard.")
        return 1
    end = D["close"].index[-1]
    holdout_start = end - pd.Timedelta(days=365)
    report["data_to"] = f"{end:%Y-%m-%d}"
    report["holdout_from"] = f"{holdout_start:%Y-%m-%d}"
    say(f"Data: {D['close'].shape[1]} coins to {end:%Y-%m-%d}; last 12 months from {holdout_start:%Y-%m-%d}.")

    step("signals", lambda: signals.snapshot(D))
    step("strength_check", lambda: signals.strength_check(D, holdout_start))
    say("Similar-days forecast for today...")
    step("forecast_today", lambda: signals.today(D))
    say("Similar-days calibration test (every 3rd day since 2022)...")
    step("forecast_check", lambda: signals.calibration(D, holdout_start, say))
    say("Past reactions to big US news (CPI, Fed, jobs report)...")
    import event_odds
    step("event_odds", lambda: event_odds.compute(event_odds.btc_hourly(synthetic)))

    # weekly: the full research again on the newest data
    last_full = old.get("last_full_research")
    full_due = ("--full" in sys.argv or not last_full or
                (datetime.now(timezone.utc) - datetime.fromisoformat(last_full)).days >= WEEKLY_DAYS)
    extra = ["--synthetic"] if synthetic else []
    if full_due:
        code = run_script(["research_1_9.py", "--fresh", *extra])
        code2 = run_script(["verdict_1_9.py", *extra])
        report["steps"]["research_1_9"] = {"ok": code == 0 and code2 == 0}
        if code == 0:
            report["last_full_research"] = now_iso()
    else:
        report["last_full_research"] = last_full
    if os.path.exists(os.path.join(HERE, "research_2_0.py")):
        code = run_script(["research_2_0.py", *extra] + (["--fresh"] if full_due else []))
        report["steps"]["research_2_0"] = {"ok": code == 0}
    report["last_full_research"] = report.get("last_full_research") or last_full

    report["finished"] = now_iso()
    report["minutes"] = round((time.time() - t0) / 60, 1)
    write(out_path, report)

    # On the 1st of the month the monthly report writes itself (after the results above are saved).
    today = datetime.now(timezone.utc)
    report_path = os.path.join(RES, f"doom_bot_report_{today:%Y-%m-%d}.md")
    if not synthetic and (today.day == 1 or "--monthly" in sys.argv) and not os.path.exists(report_path):
        import monthly_report
        step("monthly_report", monthly_report.main_2_0)
        write(out_path, report)
    bad = [k for k, v in report["steps"].items() if not v.get("ok")]
    say(f"\nNightly re-test done in {report['minutes']} minutes."
        + (f" Steps that failed: {', '.join(bad)}." if bad else " Every step worked."))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
