"""
autorun.py  -  Doom Bot 2.0: everything that runs by itself while app.py is open.

No Start button any more. When the dashboard starts, three background jobs start too:

  1. Paper tests of mix_funding and smc_trendline (the 1.7 tests, at 1, 2 and 3 % risk).
     They first catch up on any hours the laptop was off, then follow live prices.
     If they ever stop because of an error, they start again a minute later.
  2. Small timed jobs (side_jobs.py): the 1.9 paper test every hour, CoinGecko ranks.
     The Crypto.com order-book recorder runs every minute (orderbook.py).
  3. The nightly re-test (nightly.py): once a day after the daily candle closes
     (00:40 UTC = 6:10 AM in India), or at start-up if the last one is over 20 hours
     old. It runs in its own process, so the dashboard never freezes while it works.
     The "Run tests now" button starts the same thing.

The old 1.2 and 1.5 forward tests are not run here any more (they failed or were
replaced). Their files stay in results\\; python forward_test.py still runs them.

Nothing here sends an order or uses a key. Fake money only.
"""
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

import config

HERE = os.path.dirname(os.path.abspath(__file__))
NIGHTLY_JSON = os.path.join(config.RESULTS_DIR, "nightly_2_0.json")
NIGHTLY_LOG = os.path.join(config.RESULTS_DIR, "nightly_2_0_log.txt")
NIGHTLY_AT_UTC = (0, 40)          # after Binance's daily candle has closed
NIGHTLY_MAX_AGE_HOURS = 20

status = {"paper": {"state": "not started", "note": ""},
          "nightly": {"state": "idle", "started": None, "note": ""}}
_stop = threading.Event()
_nightly_lock = threading.Lock()


def live_tracks():
    import forward_test
    return [t for t in forward_test.TRACKS if t.startswith("1.7 ")]


# ---------------------------------------------------------------
# 1. The 1.7 paper tests
# ---------------------------------------------------------------
def _paper_loop(say):
    import forward_test
    forward_test.ForwardTests.HEATMAP = False
    while not _stop.is_set():
        try:
            status["paper"] = {"state": "catching up", "note": "replaying hours the laptop was off"}
            fts = forward_test.ForwardTests(say=say, tracks=live_tracks())
            fts.start_new()
            status["paper"] = {"state": "running", "note": f"{len(fts.tests)} paper tests, fake money"}
            fts.run(_stop)
        except Exception as e:
            status["paper"] = {"state": "error", "note": f"{type(e).__name__}: {e}"[:200] + "; retrying in a minute"}
            say(f"paper tests stopped by an error ({type(e).__name__}: {e}); starting again in a minute")
            _stop.wait(60)


# ---------------------------------------------------------------
# 3. Nightly re-test
# ---------------------------------------------------------------
def last_nightly():
    try:
        with open(NIGHTLY_JSON, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def nightly_due(now=None):
    now = now or datetime.now(timezone.utc)
    last = last_nightly()
    if not last or not last.get("finished"):
        return True
    age_h = (now - datetime.fromisoformat(last["finished"])).total_seconds() / 3600
    if age_h >= NIGHTLY_MAX_AGE_HOURS:
        return True
    # once a day after 00:40 UTC
    today_slot = now.replace(hour=NIGHTLY_AT_UTC[0], minute=NIGHTLY_AT_UTC[1], second=0, microsecond=0)
    return now >= today_slot and datetime.fromisoformat(last["finished"]) < today_slot


def run_nightly(say=print, wait=False, extra_args=()):
    """Start nightly.py in its own process. Returns (started?, message)."""
    if not _nightly_lock.acquire(blocking=False):
        return False, "A test run is already going; it shows here when it finishes."

    def work():
        status["nightly"] = {"state": "running", "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "note": "re-testing on the newest data (usually a few minutes)"}
        say("automatic re-test started (nightly.py); the dashboard keeps working meanwhile")
        try:
            with open(NIGHTLY_LOG, "w", encoding="utf-8") as log:
                low = {}
                if os.name == "nt":                 # Windows: run at low priority so the laptop stays quick
                    low["creationflags"] = 0x00004000   # BELOW_NORMAL_PRIORITY_CLASS
                # The log file is UTF-8, so ask the child Python to print UTF-8 too.
                # (On Windows a redirected print otherwise uses the old cp1252 code page
                # and can crash on a character like the arrow in a warning.)
                env = dict(os.environ, PYTHONIOENCODING="utf-8")
                code = subprocess.call([sys.executable, os.path.join(HERE, "nightly.py"), *extra_args],
                                       cwd=HERE, stdout=log, stderr=subprocess.STDOUT, env=env, **low)
            ok = code == 0
            status["nightly"] = {"state": "idle", "started": None,
                                 "note": "last run finished" if ok else
                                 f"last run failed (code {code}); see results\\nightly_2_0_log.txt"}
            say("automatic re-test finished" if ok else f"automatic re-test failed (code {code}); "
                "see results/nightly_2_0_log.txt")
        except Exception as e:
            status["nightly"] = {"state": "idle", "started": None, "note": f"could not start: {e}"}
        finally:
            _nightly_lock.release()

    if wait:
        work()
    else:
        threading.Thread(target=work, name="doom-nightly", daemon=True).start()
    return True, "Started. Results show here in a few minutes."


def _nightly_loop(say):
    _stop.wait(90)                         # let the dashboard and paper tests start first
    while not _stop.is_set():
        try:
            if nightly_due():
                run_nightly(say)
        except Exception as e:
            say(f"nightly scheduler problem (carrying on): {e}")
        _stop.wait(300)


# ---------------------------------------------------------------
def start(say=print):
    """Start every background job once (app.py calls this)."""
    import side_jobs
    import orderbook
    side_jobs.start_background(say=say)
    orderbook.start_background(say=say)
    for name, target in (("doom-paper", _paper_loop), ("doom-nightly-timer", _nightly_loop)):
        if not any(t.name == name for t in threading.enumerate()):
            threading.Thread(target=target, args=(say,), name=name, daemon=True).start()


def stop():
    _stop.set()
