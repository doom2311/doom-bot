"""
settings.py - the live runner's settings (live_config.json) and keys (.env).

live_config.json is yours to edit. The runner never changes it. Defaults are safe:
dry-run (no orders sent), BTC only, one position at Lighter's smallest order, $15 cap,
no daily stop (your choice on Dec 15), 30 % total stop.

Keys come ONLY from the .env file next to app.py. They are never printed, logged,
written to the results folder or sent anywhere except Lighter's own signing code.
"""
import json
import os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # the trading-bot folder
CONFIG_PATH = os.path.join(HERE, "live_config.json")
ENV_PATH = os.path.join(HERE, ".env")
OUT = os.path.join(HERE, "results", "live")
KILL_FILE = os.path.join(HERE, "KILL")          # create this file (KILL_SWITCH.bat does) to stop everything

DEFAULTS = {
    "mode": "dry-run",              # "dry-run" or "live". Only YOU change this, in this file.
    "cap_usd": 15.0,                # the bot sizes as if the account holds at most this much
    "max_notional_x": 1.0,          # all positions together never above cap_usd x this ($15)
    "daily_loss_pct": 0.0,          # 0 = no daily stop (chosen Dec 15). Above 0: lose this much of cap_usd
                                    # in one day and everything closes until tomorrow
    "total_stop_pct": 30.0,         # lose this much of the starting value: close all and stop for good
    "max_account_usd": 50.0,        # refuse to run on an account holding more (use a separate wallet)
    "sizing": "smallest_order",     # "smallest_order" (chosen Dec 15), "risk_rule" (see LIVE_2_1.md)
                                    # or "leverage" (2.2 on GitHub: `leverage` x the account, up to cap_usd)
    "leverage": 2.0,                # only used by sizing "leverage" (chosen Dec 19 for 2.2)
    "coins": ["BTC"],               # BTC only (chosen Dec 15 after the $15 size check)
    "lookback": 20,
    "target_vol": 0.10,
    "max_slippage_pct": 1.0,        # a market order never fills worse than this
    "run_hour_utc": 0,              # watch mode runs the daily step after this hour (00:05 UTC = 5:35 AM IST)
}

ENV_KEYS = ("LIGHTER_API_PRIVATE_KEY", "LIGHTER_API_KEY_INDEX", "LIGHTER_ACCOUNT_INDEX")


def load_config(path=CONFIG_PATH):
    cfg = dict(DEFAULTS)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        cfg.update({k: v for k, v in user.items() if not k.startswith("_")})
    else:
        write_default_config(path)
    cfg["mode"] = str(cfg["mode"]).strip().lower()
    return cfg


def write_default_config(path=CONFIG_PATH):
    body = {"_read_me": "Doom Bot 2.1 live settings. See LIVE_2_1.md. mode 'live' sends real orders.",
            **DEFAULTS}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(body, f, indent=1)


def check_config(cfg):
    """Problems that stop the runner before it does anything. Returns a list of sentences."""
    bad = []
    if cfg["mode"] not in ("dry-run", "live"):
        bad.append(f"mode must be 'dry-run' or 'live', not '{cfg['mode']}'")
    if not 0 < float(cfg["cap_usd"]) <= 1000:
        bad.append("cap_usd must be above 0 and at most 1000")
    if not 0 < float(cfg["max_notional_x"]) <= 3:
        bad.append("max_notional_x must be above 0 and at most 3")
    if not 0 <= float(cfg["daily_loss_pct"]) <= 20:
        bad.append("daily_loss_pct must be 0 (off) to 20")
    if not 0 < float(cfg["total_stop_pct"]) <= 90:
        bad.append("total_stop_pct must be above 0 and at most 90")
    if cfg["sizing"] not in ("risk_rule", "smallest_order", "leverage"):
        bad.append("sizing must be 'risk_rule', 'smallest_order' or 'leverage'")
    if not 0 < float(cfg.get("leverage", 2.0)) <= 3:
        bad.append("leverage must be above 0 and at most 3")
    if cfg["sizing"] == "leverage" and float(cfg["max_notional_x"]) < float(cfg.get("leverage", 2.0)):
        bad.append("with sizing 'leverage', max_notional_x must be at least leverage")
    if not cfg.get("coins"):
        bad.append("coins can't be empty")
    if float(cfg["max_account_usd"]) < float(cfg["cap_usd"]):
        bad.append("max_account_usd can't be below cap_usd")
    return bad


def read_env(path=ENV_PATH):
    """KEY=value lines from .env. Values stay in memory only."""
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def live_keys(env):
    """(keys dict, problems). Live mode needs all three, and an API key slot of 4 or more."""
    bad = [k for k in ENV_KEYS if not env.get(k)]
    if bad:
        return None, [f".env is missing {', '.join(bad)}"]
    try:
        idx, acct = int(env["LIGHTER_API_KEY_INDEX"]), int(env["LIGHTER_ACCOUNT_INDEX"])
    except ValueError:
        return None, ["LIGHTER_API_KEY_INDEX and LIGHTER_ACCOUNT_INDEX must be whole numbers"]
    if not 4 <= idx <= 254:
        return None, ["LIGHTER_API_KEY_INDEX must be 4 to 254 (0 to 3 belong to Lighter's own apps)"]
    return {"private_key": env["LIGHTER_API_PRIVATE_KEY"], "api_key_index": idx, "account_index": acct}, []
