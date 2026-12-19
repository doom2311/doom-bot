"""
live_cloud.py  -  Doom Bot 2.2: the 2.1 live runner, run by GitHub Actions, so the laptop can stay off.

Same rules as 2.1 (BTC only, one position, $15 cap, 30 % total stop, refuses an account above $50,
no daily stop), except the size: since Dec 19 (your choice) the BTC position is 2x the account,
counted on at most $15, so about $30 of BTC on $15. It is set when the position opens and then
held as it is until the signal ends. If 2x is below Lighter's smallest order ($10) it doesn't open.

The workflow "Doom Bot 2.2 live runner" runs this once a day after Lighter's daily close (and once
more two hours later in case GitHub skips the first run). Settings come from the GitHub
environment named "live", which only you can fill:

  DOOM_LIVE               (variable)  missing or "off": DRY RUN, nothing is sent (the default)
                                      "on":    real orders
                                      "close": close every position, cancel every order, open nothing
                                               (the kill switch: it stays closed until you change it)
  LIGHTER_API_KEY_INDEX   (variable)  your API key slot, 4 to 254
  LIGHTER_ACCOUNT_INDEX   (secret)    your Lighter account number
  LIGHTER_API_PRIVATE_KEY (secret)    the API key's private key

Dry run with the account number filled in reads your REAL account (Lighter's public account page)
and shows what it would send, still sending nothing. Without it, it uses a pretend $15 account.

Every run reads the open position from Lighter itself. Nothing about your account is stored or
committed. The run page on GitHub is public (the repo is public): it shows the mode, the signal,
orders, account value and BTC position, and never the key or the account number.

    python live_cloud.py
"""
import os
import sys
import tempfile
import traceback

from live_bot import runner, settings
from live_bot.exchange import _get, lighter_markets, PaperExchange

LEVERAGE = 2.0                  # BTC position = 2 x the account (at most $15), so about $30. Chosen Dec 19.
SDK_VERSION = "1.3.2"           # the Lighter SDK version the workflow installs (signatures checked Dec 18)
ALLOWED_EVENTS = ("schedule", "workflow_dispatch")


def read_mode(env):
    """(mode, note). mode is 'dry-run', 'live' or 'close'. Anything but 'on' or 'close' is dry run."""
    raw = str(env.get("DOOM_LIVE") or "").strip().lower()
    if raw == "on":
        return "live", ""
    if raw == "close":
        return "close", ""
    if raw in ("", "off"):
        return "dry-run", ""
    return "dry-run", (f"DOOM_LIVE is '{raw}', which is not 'on' or 'close', so this is a dry run. "
                       "Only the exact word on turns on real orders.")


def read_keys(env, need_key):
    """(keys or None, problems). Never puts a key or account number into a message."""
    bad = []
    acct = str(env.get("LIGHTER_ACCOUNT_INDEX") or "").strip()
    idx = str(env.get("LIGHTER_API_KEY_INDEX") or "").strip()
    key = str(env.get("LIGHTER_API_PRIVATE_KEY") or "").strip()
    if not acct:
        bad.append("the secret LIGHTER_ACCOUNT_INDEX is missing")
    elif not acct.isdigit():
        bad.append("LIGHTER_ACCOUNT_INDEX must be a whole number")
    if need_key:
        if not key:
            bad.append("the secret LIGHTER_API_PRIVATE_KEY is missing")
        if not idx:
            bad.append("the variable LIGHTER_API_KEY_INDEX is missing")
        elif not idx.isdigit() or not 4 <= int(idx) <= 254:
            bad.append("LIGHTER_API_KEY_INDEX must be 4 to 254 (0 to 3 belong to Lighter's own apps)")
    if bad:
        return None, bad
    return {"account_index": int(acct), "api_key_index": int(idx) if idx.isdigit() else None,
            "private_key": key or None}, []


def read_account(account_index):
    """Your account from Lighter's PUBLIC account page (no key): value and open positions."""
    data = _get("/api/v1/account", by="index", value=account_index)
    acc = (data.get("accounts") or [data])[0]
    pos = {}
    for p in acc.get("positions") or []:
        c = str(p.get("symbol", "")).upper()
        amt = float(p.get("position") or 0) * (1 if int(p.get("sign") or 1) >= 0 else -1)
        if amt:
            pos[c] = amt
    return {"value": float(acc.get("total_asset_value") or acc.get("collateral") or 0), "positions": pos}


class ShadowExchange:
    """Dry run on your real account: reads it, sends nothing. Orders are only written down."""
    name = "lighter (read only)"

    def __init__(self, markets, account_index, reader=read_account):
        self._markets, self._acct, self._reader = markets, account_index, reader
        self.sent = []

    def markets(self):
        return self._markets

    def account(self):
        return self._reader(self._acct)

    def market_order(self, coin, amount, reduce_only=False):
        self.sent.append(("market", coin, amount, reduce_only))
        return {"ok": True}

    def stop_order(self, coin, amount, trigger):
        self.sent.append(("stop", coin, amount, trigger))
        return {"ok": True}

    def cancel_all(self):
        self.sent.append(("cancel_all",))
        return {"ok": True}

    def close(self):
        pass


def make_live_exchange(keys, cfg):
    from live_bot.exchange import LighterExchange      # imports Lighter's SDK; only live and close use it
    return LighterExchange(keys, cfg["coins"], float(cfg["max_slippage_pct"]) / 100)


def run(env, say=print, make_live=make_live_exchange, markets_fn=lighter_markets,
        reader=read_account, weights_fn=runner.signal_weights, today=None):
    """One run. Returns (exit code, summary text). Never prints a key or account number."""
    cfg = dict(settings.DEFAULTS)                       # BTC only, $15 cap, 30 % stop
    cfg.update(sizing="leverage", leverage=LEVERAGE, max_notional_x=LEVERAGE)   # 2x, your choice on Dec 19
    mode, note = read_mode(env)
    notes = [note] if note else []
    event = str(env.get("GITHUB_EVENT_NAME") or "")
    if mode != "dry-run" and event not in ALLOWED_EVENTS:
        return 1, (f"Refused: real orders only run from the daily schedule or the Run workflow button, "
                   f"not from '{event or 'unknown'}'. Nothing was sent.\n")
    if mode != "dry-run":
        keys, bad = read_keys(env, need_key=True)
        if bad:
            return 1, ("DOOM_LIVE asks for real orders but " + "; ".join(bad)
                       + ". Nothing was sent. See LIVE_2_2.md.\n")
        cfg["mode"] = "live"
        ex = make_live(keys, cfg)
    else:
        cfg["mode"] = "dry-run"
        markets = markets_fn(cfg["coins"])
        keys, bad = read_keys(env, need_key=False)
        if keys:
            ex = ShadowExchange(markets, keys["account_index"], reader)
            notes.append("Dry run on your real account: read from Lighter, nothing sent.")
        else:
            ex = PaperExchange(markets, None, start_usd=float(cfg["cap_usd"]))
            notes.append("Dry run on a pretend $15 account (no account number set). Nothing sent.")

    start = float(env.get("DOOM_START_USD") or cfg["cap_usd"])
    state = {"start_value": min(start, float(cfg["cap_usd"])), "start_date": "your first deposit"}
    if mode == "close":
        state["kill_now"] = True                        # close everything, cancel everything, open nothing
    out = tempfile.mkdtemp()                            # events stay on the runner, never committed
    try:
        rep = runner.step(cfg, ex, state, out, daily=True, weights_fn=weights_fn, today=today,
                          say=lambda *a, **k: None)
    finally:
        ex.close()
    rep["notes"] = notes + [n.replace("RESUME.bat", "set DOOM_LIVE to on") for n in rep["notes"]]
    if mode == "close":
        rep["notes"].append("DOOM_LIVE is close: every run closes everything and opens nothing until "
                            "you set it to on (trade) or off (dry run).")
    md = runner.summary_md(rep, cfg).replace("Doom Bot 2.1 live runner", "Doom Bot 2.2 live runner (GitHub)")
    md = md.replace("since your first deposit", "since your first deposit (start counted as "
                    f"${state['start_value']:.2f})")
    try:                                                # what a new position would be today, signal or not
        m = ex.markets().get("BTC")
        if m and m.price:
            eq = max(0.0, min(float(rep.get("value") or 0), float(cfg["cap_usd"])))
            amt = m.round_size(LEVERAGE * eq / m.price)
            fits = bool(amt) and m.fits(amt)
            md += (f"- A new BTC position today would be {amt:g} BTC = ${amt * m.price:.2f} "
                   f"({LEVERAGE:g}x on ${eq:.2f}). Lighter's smallest order ${m.min_order_usd():.2f}: "
                   f"{'clears it' if fits else 'too small, would not open'}. Margin needed about "
                   f"${amt * m.price * 0.05:.2f} at Lighter's default 20x; liquidation only after a fall of about "
                   f"{(eq - amt * m.price * 0.012) / (amt * m.price * (1 - 0.012)) * 100 if amt else 0:.0f} % "
                   "in a day (the 30 % total stop, checked once a day, acts long before that).\n")
    except Exception:
        pass
    if getattr(ex, "sent", None) and cfg["mode"] != "live":
        would = [s for s in ex.sent if s[0] != "cancel_all"]
        md += "- Would send: " + (", ".join(f"{s[0]} {s[1]} {s[2]:+g}" for s in would) if would else "nothing") + "\n"
    failed = [o for o in rep.get("orders") or [] if not o.get("ok")]
    return (1 if failed else 0), md


def main():
    try:
        code, md = run(os.environ)
    except SystemExit:
        raise
    except Exception:
        tb = traceback.format_exc()[-1500:]
        for k in ("LIGHTER_API_PRIVATE_KEY", "LIGHTER_ACCOUNT_INDEX"):   # GitHub masks these too
            v = str(os.environ.get(k) or "")
            if len(v) >= 2:
                tb = tb.replace(v, "***")
        code, md = 1, "Doom Bot 2.2 live runner stopped with an error. Nothing more was sent.\n\n```\n" + tb + "\n```\n"
    print(md)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(md + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
