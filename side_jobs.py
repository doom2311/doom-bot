"""
side_jobs.py  -  small timed jobs (Doom Bot 2.0)

While the dashboard (app.py) or the cloud service is running, one background
thread does these on a timer:
    every hour       : the 1.9 paper test       (forward_1_9.py, once research_1_9.py has run)
    every hour       : the 2.0 automatic paper tests (forward_2_0.py; it only recomputes once a
                       day, and only once a 2.0 idea has passed the nightly research)
    every 6 hours    : CoinGecko coin ranks     (coin_rank.py, saved once a day)

2.0 removed the agents, the zone test, the tradingdigits heatmap and the 1.8 test
from here (all failed or were replaced). Their code is in the archive folder.
One failing job never stops the others. Nothing here sends an order.
"""
import threading
import time

JOBS = [("coin ranks", 6 * 60 * 60), ("1.9 test", 60 * 60), ("2.0 test", 60 * 60)]
_last = {}
_lock = threading.Lock()
_thread = None
status = {}           # job -> {"last": time text, "ok": bool, "note": str}


def _run(name, say):
    if name == "coin ranks":
        import coin_rank
        coin_rank.run(say=say)
    elif name == "1.9 test":
        import forward_1_9
        forward_1_9.run(say=say)
    elif name == "2.0 test":
        import forward_2_0
        forward_2_0.run(say=say)


def tick(say=print, force=False):
    """Run every job whose time has come. Safe to call often and from several threads."""
    if not _lock.acquire(blocking=False):
        return
    try:
        for name, every in JOBS:
            if not force and time.time() - _last.get(name, 0) < every:
                continue
            _last[name] = time.time()
            try:
                _run(name, say)
                status[name] = {"last": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "ok": True, "note": ""}
            except Exception as e:
                status[name] = {"last": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "ok": False,
                                "note": f"{type(e).__name__}: {e}"[:200]}
                say(f"{name}: failed this time ({type(e).__name__}: {e})")
    finally:
        _lock.release()


def run_all_once(say=print):
    tick(say=say, force=True)


def start_background(say=print):
    """Start the timer thread once (the dashboard calls this)."""
    global _thread
    if _thread and _thread.is_alive():
        return _thread

    def loop():
        time.sleep(5)                      # let the dashboard come up first
        while True:
            tick(say)
            time.sleep(30)

    _thread = threading.Thread(target=loop, name="doom-side-jobs", daemon=True)
    _thread.start()
    return _thread
