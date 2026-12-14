"""
daily.py  -  one daily run of the cloud paper bot (fake money only).

    python daily.py              fetch prices, update every paper book, write results/
    python daily.py --probe      only check which price source answers (writes nothing)

Order: self-tests are run first by the workflow (selftest.py); this script refuses to
update the books if they did not pass (SELFTESTS env var), so a broken build never writes
a result.
"""
import argparse
import json
import os
import sys
import traceback

import pandas as pd

from doom import books, engine, prices

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "daily")
RESULTS = os.path.join(ROOT, "results")
STATE = os.path.join(RESULTS, "state.json")


def probe():
    for cls in prices.SOURCES:
        src = cls()
        try:
            m = src.markets()
            have = [c for c in engine.COINS if c in m]
            now = pd.Timestamp.now(tz="UTC").floor("1D")
            end = int(now.timestamp() * 1000) - 1
            start = int((now - pd.Timedelta(days=5)).timestamp() * 1000)
            c = src.candles("BTC", m["BTC"], start, end)
            f = src.fundings(m["BTC"], start, end)
            print(f"{cls.name}: OK, {len(m)} markets, {len(have)} of our coins; "
                  f"BTC last 5 days: {len(c)} candles, {len(f)} funding rows; "
                  f"sample candle {c[-1] if c else None}; sample funding {f[-1] if f else None}")
        except Exception as e:
            print(f"{cls.name}: FAILED {type(e).__name__}: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    args = ap.parse_args()
    if args.probe:
        probe()
        return 0

    run_utc = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M")
    selftests = os.environ.get("SELFTESTS", "not run")
    os.makedirs(RESULTS, exist_ok=True)
    state = books.read_json(STATE, {})
    row = {"run_utc": run_utc, "selftests": selftests}

    if selftests != "passed":
        row.update(status="skipped", note="self-tests did not pass; books not updated")
        books.append_run(RESULTS, row)
        print("Self-tests did not pass: books not updated.")
        return 1

    try:
        coins = state.get("coins") or engine.COINS
        rep = prices.update(coins, DATA, known_units=state.get("funding_units"))
        row.update(source=rep.get("source") or "none", funding_unit=rep.get("funding_unit") or "")
        if not rep.get("source"):
            row.update(status="failed", note=("no price source answered: "
                       + "; ".join(f"{k} {v}" for k, v in rep["tried"].items()))[:500])
            books.append_run(RESULTS, row)
            with open(os.path.join(RESULTS, "latest_error.md"), "w", encoding="utf-8") as f:
                f.write(f"# Run {run_utc} UTC failed\n\nNo price source answered.\n\n"
                        + "\n".join(f"- {k}: {v}" for k, v in rep["tried"].items()) + "\n")
            print("No price source answered.")
            return 1
        if not state.get("coins"):                       # freeze the coin list on the first good run
            state["coins"] = rep["coins"]
            state["frozen_on"] = run_utc[:10]
        units = state.setdefault("funding_units", {})
        units.setdefault(rep["source"], rep.get("funding_unit"))
        state["last_source"] = rep["source"]
        books.write_json(STATE, state)

        P = prices.panel(state["coins"], DATA)
        specs = books.load_specs(ROOT)
        summary = books.update(P, specs, RESULTS)
        start = min(pd.Timestamp(s["start"], tz="UTC") for s in specs.values())
        btc = None
        if "BTC" in P["close"]:
            c = P["close"]["BTC"]
            base = c.loc[c.index < start].dropna()
            if len(base):
                btc = (f"{start:%Y-%m-%d}", round(float(c.dropna().iloc[-1] / base.iloc[-1] - 1) * 100, 2))
        summary.update(run_utc=run_utc, prices=rep, selftests=selftests, btc_since_start=btc)
        books.write_json(os.path.join(RESULTS, "summary.json"), summary)
        with open(os.path.join(RESULTS, "latest.md"), "w", encoding="utf-8") as f:
            f.write(books.report_md(summary, rep, selftests, run_utc, btc))
        err = os.path.join(RESULTS, "latest_error.md")
        if os.path.exists(err):
            os.remove(err)
        row.update(as_of=summary["as_of"], coins=len(rep["coins"]), status="ok",
                   note=f"{summary['new_rows']} new log rows"
                        + (f"; {len(summary['revisions'])} revisions" if summary["revisions"] else ""))
        books.append_run(RESULTS, row)
        print(open(os.path.join(RESULTS, "latest.md"), encoding="utf-8").read())
        return 0
    except Exception as e:
        traceback.print_exc()
        row.update(status="failed", note=f"{type(e).__name__}: {e}"[:500])
        books.append_run(RESULTS, row)
        return 1


if __name__ == "__main__":
    sys.exit(main())
