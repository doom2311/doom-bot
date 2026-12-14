"""
service.py  -  Doom Bot 2.0 on a cloud server (paper trading only).

    DOOM_DASHBOARD_PASSWORD=... DOOM_DATA_DIR=/data python service.py

It is the same as "python app.py", made for a server that nobody watches:
  1. Opens the dashboard on DOOM_HOST (default 0.0.0.0) and PORT (default 8050).
     The page asks for DOOM_DASHBOARD_PASSWORD first; without a password it refuses to start.
  2. Starts every automatic job (autorun.py): the paper tests (they catch up on hours
     the server was off and restart themselves a minute after any error), the 1.9 paper
     test every hour, the order-book recorder, and the nightly re-test. On the 1st of
     each month the nightly re-test also writes the monthly report.
  3. Never opens a browser window.

All files go to DOOM_DATA_DIR, so a new version of the code can replace this one and
carry on with the same history. This file never sends an order and never reads an
exchange key.
"""
import os
import sys
from datetime import datetime, timezone

os.environ.setdefault("DOOM_HOST", "0.0.0.0")

import app        # noqa: E402  (must come after DOOM_HOST is set)
import autorun    # noqa: E402
import config     # noqa: E402


def say(text):
    print(f"[service {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC] {text}", flush=True)


def main():
    if not os.environ.get("DOOM_DATA_DIR"):
        say("DOOM_DATA_DIR is not set: files go next to the code and may be lost when the code is updated.")
    os.makedirs(config.RESULTS_DIR, exist_ok=True)
    os.makedirs(config.DATA_DIR, exist_ok=True)
    server = app.serve(open_browser=False)        # also starts every automatic job
    say(f"{config.BOT_NAME} {config.VERSION} service up. Data folder: {config.HOME_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        autorun.stop()
        server.server_close()
        say("service stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
