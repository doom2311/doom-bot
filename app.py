"""
app.py  -  Doom Bot 2.0 dashboard.

    python app.py

Opens http://127.0.0.1:8050. Keep this window open: while it is open, everything
runs by itself (see autorun.py):
  - the paper tests (fake money, live prices) follow the market,
  - the 1.9 paper test updates every hour,
  - the nightly re-test runs once a day on the newest data.
There is no Start button any more.

The page shows, top to bottom:
  1. open paper positions with live profit or loss
  1b. a live price chart for any coin (2.0.1), with the paper entry prices on it
  2. the signal-strength bar for each coin
  3. each paper test's fake money so far
  4. the automatic re-test: what it found
  5. whether each data feed works, and the log

Only your own computer can open it (it listens on 127.0.0.1). On a cloud server
run python service.py instead (needs DOOM_DASHBOARD_PASSWORD; see DEPLOY.md).
Nothing here places orders or reads an exchange key. Close it with Ctrl+C.

The old 1.9 dashboard is kept in archive/app_1_9.py.
"""
import base64
import collections
import hmac
import json
import os
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import config

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
HOST = os.environ.get("DOOM_HOST", "127.0.0.1")              # 0.0.0.0 on a cloud server
PASSWORD = os.environ.get("DOOM_DASHBOARD_PASSWORD", "")     # required when not 127.0.0.1
PUSH_EVERY = 3                                               # seconds between live updates


# ---------------------------------------------------------------
# Live log: everything printed also goes to a list the page shows
# ---------------------------------------------------------------
LOG = collections.deque(maxlen=300)


class Tee:
    """Copies everything printed to the console AND to the page's log.
    Each thread keeps its own half-written line, so when two parts of the bot print at
    the same moment their words don't get mixed into one line (found in the 2.0 soak test)."""
    def __init__(self, stream):
        self.stream = stream
        self.local = threading.local()
        self.lock = threading.Lock()

    def write(self, text):
        lines = (getattr(self.local, "line", "") + text).split("\n")
        self.local.line = lines.pop()             # the unfinished end waits for its newline
        if lines:
            with self.lock:
                for one in lines:
                    try:
                        self.stream.write(one + "\n")
                    except Exception:
                        pass
                    if one.strip():
                        LOG.append(f"{time.strftime('%H:%M:%S')}  {one}")
        return len(text)

    def flush(self):
        try:
            self.stream.flush()
        except Exception:
            pass


# ---------------------------------------------------------------
# The page's data, built at most once every PUSH_EVERY seconds
# (so ten open tabs still cost one build)
# ---------------------------------------------------------------
_view = {"at": 0.0, "raw": b"{}"}
_view_lock = threading.Lock()


def live_view():
    with _view_lock:
        if time.time() - _view["at"] < PUSH_EVERY - 0.2:
            return _view["raw"]
        try:
            import live
            raw = json.dumps(live.view(LOG), default=str).encode()
        except Exception as e:
            print("dashboard data failed:\n" + traceback.format_exc())
            raw = json.dumps({"error": f"{type(e).__name__}: {e}"}).encode()
        _view.update(at=time.time(), raw=raw)
        return raw


# ---------------------------------------------------------------
# Web server
# ---------------------------------------------------------------
STATIC = {"/": ("index.html", "text/html; charset=utf-8"),
          "/doom.js": ("doom.js", "text/javascript; charset=utf-8"),
          "/doom.css": ("doom.css", "text/css; charset=utf-8"),
          "/lightweight-charts.js": ("lightweight-charts.js", "text/javascript; charset=utf-8")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):          # keep the console quiet
        pass

    def send(self, code, body, ctype="application/json"):
        raw = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):   # the browser left before the answer
            pass

    def allowed(self):
        """On your laptop (no password set) everything is allowed.
        On a server, the browser asks for the password once (any user name)."""
        if not PASSWORD:
            return True
        head = self.headers.get("Authorization") or ""
        if head.startswith("Basic "):
            try:
                given = base64.b64decode(head[6:]).decode("utf-8", "replace").split(":", 1)[-1]
            except Exception:
                given = ""
            if hmac.compare_digest(given.encode(), PASSWORD.encode()):
                return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Doom Bot", charset="UTF-8"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def stream(self):
        """One open connection that pushes new data every few seconds (Server-Sent Events)."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        last = b""
        beat = 0
        try:
            while True:
                raw = live_view()
                if raw != last:
                    last = raw
                    self.wfile.write(b"event: live\ndata: " + raw + b"\n\n")
                elif beat % 5 == 0:
                    self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
                beat += 1
                time.sleep(PUSH_EVERY)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            return                                     # the page was closed

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/healthz":                 # for a host's "is it alive?" check; shows nothing
            return self.send(200, {"ok": True})
        if not self.allowed():
            return
        try:
            if url.path in STATIC:
                name, ctype = STATIC[url.path]
                with open(os.path.join(WEB, name), "rb") as f:
                    return self.send(200, f.read(), ctype)
            if url.path == "/api/stream":
                return self.stream()
            if url.path == "/api/live":
                return self.send(200, live_view())
            if url.path == "/api/candles":                  # 2.0.1: the price chart is back
                import chart
                from urllib.parse import parse_qs
                q = {k: v[0] for k, v in parse_qs(url.query).items()}
                try:
                    return self.send(200, chart.candles(q.get("coin", "BTC"), q.get("res", "1h"),
                                                        q.get("count", 300)))
                except ValueError as e:
                    return self.send(400, {"error": str(e)})
            return self.send(404, {"error": "not found"})
        except Exception as e:
            return self.send(502, {"error": str(e)})

    def do_POST(self):
        # Only our own page sends this header; other websites can't, so they
        # can't press our button from your browser.
        if not self.allowed():
            return
        if self.headers.get("X-Doom-Bot") != "1":
            return self.send(403, {"ok": False, "message": "forbidden"})
        path = urlparse(self.path).path
        try:
            if path == "/api/run_tests_now":
                import autorun
                ok, msg = autorun.run_nightly(say=print)
            else:
                return self.send(404, {"ok": False, "message": "not found"})
        except Exception as e:
            print("button failed:\n" + traceback.format_exc())
            ok, msg = False, f"error: {e}"
        print(f"[button] {path}: {msg}")
        return self.send(200, {"ok": ok, "message": msg})


def serve(port=None, open_browser=True, host=None, background=True):
    """Start the web server (and, unless background=False, every automatic job)."""
    port = int(port or os.environ.get("PORT") or config.APP_PORT)
    host = host or HOST
    if host not in ("127.0.0.1", "localhost") and not PASSWORD:
        raise SystemExit("Refusing to open the dashboard to the internet without a password. "
                         "Set DOOM_DASHBOARD_PASSWORD first (see DEPLOY.md).")
    if not isinstance(sys.stdout, Tee):       # copy everything printed to the page's log
        sys.stdout, sys.stderr = Tee(sys.stdout), Tee(sys.stderr)
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    try:                                      # once: move old 1.x files into archive\ (never deletes)
        import tidy_2_0
        tidy_2_0.tidy(say=print)
    except Exception as e:
        print(f"tidy skipped: {e}")
    if background:
        import autorun
        autorun.start(say=print)
    url = f"http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}"
    print(f"{config.BOT_NAME} {config.VERSION} dashboard: {url}  (keep this window open; Ctrl+C to quit)")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    return server


if __name__ == "__main__":
    srv = serve(open_browser="--no-browser" not in sys.argv)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Dashboard stopped. Paper tests pause too; they catch up next time you run python app.py.")
        import autorun
        autorun.stop()
        srv.server_close()
