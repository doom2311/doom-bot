"""
live_dryrun_ci.py  -  Doom Bot 2.1 dry-run check against Lighter's real PUBLIC data.

Runs on GitHub (workflow "Doom Bot 2.1 dry-run check"). Read-only: it calls only Lighter's
public market list and public candles. No key, no account, no order endpoint, nothing sent.

1. Reads Lighter's market rules for BTC (the raw public fields, then how the bot reads them).
2. Works out Lighter's smallest BTC order and whether it fits the $15 cap.
3. Runs one full daily step of the live runner in DRY-RUN on a pretend $15 account,
   with the default settings (BTC only, smallest order, no daily stop, 30 % total stop).
4. Writes cloud/results/live_dryrun.md.

    python live_dryrun_ci.py
"""
import json
import os
import sys
import tempfile
import traceback
from datetime import datetime, timezone

from live_bot import runner, settings
from live_bot.exchange import PaperExchange, _get, lighter_markets

OUT_MD = os.path.join(settings.HERE, "cloud", "results", "live_dryrun.md")


def main():
    now = datetime.now(timezone.utc)
    cfg = dict(settings.DEFAULTS)                  # exactly what a fresh laptop install uses
    lines = ["# Doom Bot 2.1 dry-run check on GitHub (real Lighter public data, no key)", "",
             f"Run {now:%Y-%m-%d %H:%M} UTC. Read-only: Lighter's public market list and candles only. "
             "No key, no account, no order endpoint, nothing sent.", ""]
    problems = []
    bad = settings.check_config(cfg)
    lines.append(f"- Settings: mode {cfg['mode']}, coins {', '.join(cfg['coins'])}, sizing {cfg['sizing']}, "
                 f"cap ${cfg['cap_usd']:.0f}, daily stop {'off' if not cfg['daily_loss_pct'] else cfg['daily_loss_pct']}, "
                 f"total stop {cfg['total_stop_pct']:.0f} %. Settings check: {'ok' if not bad else bad}.")
    problems += bad

    # 1. raw public market rules
    raw = {}
    try:
        data = _get("/api/v1/orderBookDetails")
        books = data.get("order_book_details") or []
        for d in books:
            if str(d.get("symbol", "")).upper() == "BTC" and d.get("market_type", "perp") == "perp":
                raw = d
        lines += ["", "## 1. Lighter's public market rules for BTC", "",
                  f"- orderBookDetails answered with {len(books)} markets."]
        if not raw:
            problems.append("BTC perp not found in orderBookDetails")
            lines.append("- BTC perp NOT FOUND.")
        else:
            scal = {k: v for k, v in raw.items() if not isinstance(v, (dict, list))}
            lines += ["- Raw fields (scalar ones):", "", "```", json.dumps(scal, indent=1, sort_keys=True), "```"]
    except Exception as e:
        problems.append(f"orderBookDetails failed: {e}")
        lines.append(f"- orderBookDetails FAILED: {e}")

    # 2. how the bot reads them
    m = {}
    try:
        m = lighter_markets(cfg["coins"])
        b = m.get("BTC")
        lines += ["", "## 2. How the bot reads them", ""]
        if not b:
            problems.append("lighter_markets() returned no BTC")
            lines.append("- lighter_markets() returned no BTC.")
        else:
            size = b.smallest_size()
            usd = size * b.price
            limit = float(cfg["cap_usd"]) * float(cfg["max_notional_x"])
            lines += [f"- Market id {b.market_id}, active {b.active}, last price ${b.price:,.2f}.",
                      f"- min_base {b.min_base:g} BTC, min_quote ${b.min_quote:g}, size decimals {b.size_decimals}, "
                      f"price decimals {b.price_decimals}.",
                      f"- Smallest order the bot would send: {size:g} BTC = **${usd:.2f}**. "
                      f"Fits the ${limit:.0f} limit: **{'yes' if usd <= limit + 1e-9 else 'NO'}**. "
                      f"Passes Lighter's minimum check: {'yes' if b.fits(size) else 'NO'}.",
                      f"- Rounding check: {b.round_size(size * 1.0000001):g} BTC after rounding down (same as above: "
                      f"{'yes' if abs(b.round_size(size * 1.0000001) - size) < 1e-12 else 'NO'})."]
            if b.price <= 0:
                problems.append("BTC price read as 0")
            if not b.fits(size) or usd > limit:
                problems.append("BTC's smallest order does not fit")
            for k in ("min_base_amount", "min_quote_amount", "size_decimals", "price_decimals", "last_trade_price"):
                if k not in raw:
                    lines.append(f"- Field `{k}` is not in Lighter's answer; the bot fell back to another field or 0.")
    except Exception as e:
        problems.append(f"lighter_markets failed: {e}")
        lines.append(f"- lighter_markets FAILED: {e}")

    # 3. one full dry-run daily step on a pretend $15 account
    lines += ["", "## 3. One dry-run daily step (pretend $15 account)", ""]
    try:
        tmp = tempfile.mkdtemp()
        ex = PaperExchange(m, None, start_usd=float(cfg["cap_usd"]))
        state = {}
        rep = runner.step(cfg, ex, state, tmp, daily=True, say=lambda *a, **k: None)
        lines += ["```", runner.summary_md(rep, cfg).rstrip(), "```"]
        if ex.sent:
            lines.append(f"- Pretend orders: {ex.sent}")
        if not rep.get("signal_day"):
            problems.append("no signal day (prices did not load)")
        # why: BTC close vs its 20-day high, from the prices the runner just loaded
        from doom import prices
        P = prices.panel(["BTC"], runner.PRICE_DIR)
        close = P["close"]["BTC"].dropna()
        hi = close.rolling(int(cfg["lookback"])).max()
        last = close.index[-1]
        lines += ["", f"- Lighter daily candles loaded: {len(close)} days, last closed day {last:%Y-%m-%d}.",
                  f"- BTC close ${close.iloc[-1]:,.2f}; 20-day high ${hi.iloc[-1]:,.2f} "
                  f"({(close.iloc[-1] / hi.iloc[-1] - 1) * 100:+.1f} %). Signal on: "
                  f"**{'yes' if close.iloc[-1] >= hi.iloc[-1] else 'no'}**.",
                  "- Last 5 closes: " + ", ".join(f"{d:%b %d} ${v:,.0f}" for d, v in close.iloc[-5:].items())]
    except Exception:
        problems.append("dry-run step failed")
        lines += ["- Dry-run step FAILED:", "```", traceback.format_exc()[-2000:], "```"]

    lines += ["", "## Result", "",
              "- " + ("ALL OK" if not problems else "PROBLEMS: " + "; ".join(problems)),
              "- Only a real key and a real order can check: reading the account value and positions, "
              "signing and sending a market order, cancel-all, and the fill price.", ""]
    os.makedirs(os.path.dirname(OUT_MD), exist_ok=True)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
