"""Doom Bot 2.2 practice ledger (pretend money only).

The GitHub live runner is in dry run, and each run starts from a pretend $15 account, so it
keeps no memory of its pretend trades. This script rebuilds them from Lighter's daily BTC
closes with the same rule the live bot uses, and compares each one with simply holding BTC
over the same days.

Rule (same as live 2.2.1): at a UTC close, if BTC closed at its highest close of the last 20
days, hold BTC the next day; otherwise hold nothing. A new position is 2x the account
(account counted as at most $15). A held position keeps its size while the rule stays on.
The 30 % total stop (account at or below $10.50) closes everything for good.

Simplifications, said in the report too: entries and exits at the daily close (the bot
trades about 20 to 80 minutes later), no funding, Lighter charges no trading fee.

Writes results/live_practice.md and results/live_practice.json. Changes nothing live.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "data", "daily", "BTC.csv")
OUT_MD = os.path.join(HERE, "results", "live_practice.md")
OUT_JSON = os.path.join(HERE, "results", "live_practice.json")

START = "2026-12-18"      # first day the GitHub dry run ran (its first signal is this close)
START_USD = 15.0
CAP_USD = 15.0
LEVERAGE = 2.0
LOOKBACK = 20
STOP_AT = START_USD * 0.70


def load_closes(path=PRICES):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                rows.append((r["date"], float(r["close"])))
            except (KeyError, ValueError):
                continue
    rows.sort()
    return rows


def ledger(rows, start=START):
    """Replay the rule from `start`. Returns (trades, state)."""
    dates = [d for d, _ in rows]
    close = [c for _, c in rows]
    cash = START_USD          # account value when flat
    pos = None                # dict(entry_date, entry_price, btc)
    trades = []
    stopped = None
    for i, d in enumerate(dates):
        if d < start or i < LOOKBACK - 1:
            continue
        px = close[i]
        # mark an open position and check the total stop at this close
        if pos:
            value = cash + pos["btc"] * (px - pos["entry_price"])
            if value <= STOP_AT:
                trades.append(_close(pos, d, px, cash, "total stop"))
                cash = value
                pos, stopped = None, d
                break
        on = px >= max(close[i - LOOKBACK + 1:i + 1])
        if on and not pos:
            usd = LEVERAGE * min(cash, CAP_USD)
            pos = {"entry_date": d, "entry_price": px, "btc": usd / px, "usd": usd,
                   "account_at_entry": cash}
        elif not on and pos:
            value = cash + pos["btc"] * (px - pos["entry_price"])
            trades.append(_close(pos, d, px, cash, "rule off"))
            cash, pos = value, None
    last_d, last_px = dates[-1], close[-1]
    if pos:
        t = _close(pos, last_d, last_px, cash, "open")
        trades.append(t)
        value = cash + pos["btc"] * (last_px - pos["entry_price"])
    else:
        value = cash
    first_px = next((c for d, c in rows if d >= start), last_px)
    return trades, {"last_date": last_d, "last_price": last_px, "account": value,
                    "stopped": stopped, "start": start, "start_price": first_px}


def _close(pos, d, px, cash, why):
    move = px / pos["entry_price"] - 1
    pnl = pos["btc"] * (px - pos["entry_price"])
    hold_pnl = min(pos["account_at_entry"], CAP_USD) * move   # $15 of BTC, no leverage
    return {"entry_date": pos["entry_date"], "entry_price": pos["entry_price"],
            "exit_date": d, "exit_price": px, "status": why, "btc": pos["btc"],
            "usd": pos["usd"], "btc_move_pct": 100 * move, "pnl_usd": pnl,
            "hold_pnl_usd": hold_pnl, "account_after": cash + pnl}


def report(trades, st):
    lines = ["# Doom Bot 2.2 practice ledger (pretend money, nothing real sent)", "",
             f"- Prices to the **{st['last_date']}** close (BTC {st['last_price']:,.1f}).",
             f"- Pretend account: **${st['account']:.2f}** (started ${START_USD:.2f} on {st['start']}).",
             ]
    hold = START_USD * (st["last_price"] / st["start_price"])
    lines.append(f"- Holding $15 of BTC since {st['start']} instead: ${hold:.2f}.")
    if st["stopped"]:
        lines.append(f"- The 30 % total stop fired on {st['stopped']}.")
    lines += ["", "## Pretend trades", ""]
    if not trades:
        lines.append("- None yet: BTC has not closed at its 20-day high since the start.")
    for n, t in enumerate(trades, 1):
        state = "still open" if t["status"] == "open" else f"closed {t['exit_date']} ({t['status']})"
        lines.append(
            f"{n}. **BTC {t['entry_date']}**, {state}: bought {t['btc']:.5f} BTC "
            f"(${t['usd']:.2f}, 2x) at {t['entry_price']:,.1f}; BTC {t['btc_move_pct']:+.2f} % "
            f"since, so the bot {t['pnl_usd']:+.2f} $ against {t['hold_pnl_usd']:+.2f} $ for "
            f"plain $15 of BTC over the same days.")
    lines += ["", "Close-to-close prices, no funding, no fees (Lighter charges none). "
              "The real bot trades 20 to 80 minutes after the close, so its fills differ a little."]
    return "\n".join(lines) + "\n"


def selftest():
    # 25 flat days, then a new high, two more highs, then a drop below the 20-day high
    rows = [(f"2026-01-{i + 1:02d}", 100.0) for i in range(25)]
    rows += [("2026-01-26", 110.0), ("2026-01-27", 120.0), ("2026-01-28", 115.0)]
    trades, st = ledger(rows, start="2026-01-01")
    # day 20..25 are flat at the 20-day high (close == max), so the rule is on from day 20
    assert trades[0]["entry_date"] == "2026-01-20", trades[0]
    assert abs(trades[0]["usd"] - 30.0) < 1e-9
    assert trades[0]["exit_date"] == "2026-01-28" and trades[0]["status"] == "rule off"
    assert abs(trades[0]["pnl_usd"] - 30 * 0.15) < 1e-9          # 0.3 BTC * +15
    assert abs(trades[0]["hold_pnl_usd"] - 15 * 0.15) < 1e-9
    assert abs(st["account"] - 19.5) < 1e-9
    # open position at the end is reported as open
    trades, st = ledger(rows[:27], start="2026-01-01")
    assert trades[-1]["status"] == "open"
    # total stop: a 20 % fall at 2x takes $15 to $9
    rows2 = [(f"2026-01-{i + 1:02d}", 100.0) for i in range(20)] + [("2026-01-21", 80.0)]
    trades, st = ledger(rows2, start="2026-01-01")
    assert st["stopped"] == "2026-01-21" and trades[0]["status"] == "total stop"
    print("live_practice selftest: PASS")


def main():
    if "--selftest" in sys.argv:
        selftest()
        return
    selftest()
    trades, st = ledger(load_closes())
    md = report(trades, st)
    with open(OUT_MD, "w") as f:
        f.write(md)
    with open(OUT_JSON, "w") as f:
        json.dump({"state": st, "trades": trades}, f, indent=1)
    print(md)


if __name__ == "__main__":
    main()
