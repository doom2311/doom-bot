"""
research.py  -  Doom Bot 1.1 research: one portfolio, fixed in advance, judged once.

    python research.py

(run_all.py also runs this at the end, so the monthly run includes it.)

What it tests (see portfolio.py for the details and the reasons):
  doom_mix with the news filter on BTC, ETH, SOL and gold (if Binance's free
  archive has enough gold history), each market on an equal slice of the
  account risking 1 % of its slice per trade, leverage capped at 5x.
  The portfolio must pass the SAME gate as everything else, against an
  equal-weight basket of the same coins bought and held.

What it does NOT do: try many variants until one passes. We have already
tried about 164 settings on BTC; a narrow pass after more tweaking would most
likely be luck. So there is exactly one portfolio here, and it is not tuned.

Not added, and why:
  * Open interest: Binance's free archive only has it as one small file per
    coin per DAY from late 2021 (about 1,800 downloads per coin), which is
    shorter than our test history. Adding it would also be a new setting to
    tune. Left for a later version, to be tested the same frozen way.
  * Funding on other exchanges: not in Binance's free archive. Skipped.

Results: results/research.json and results/research.md
"""
import json
import os
import time

import config
import portfolio

OUT = config.RESULTS_DIR


def run(df=None, eth=None, quiet=False, markets=None):
    """Run the portfolio test. df/eth are accepted for older callers and ignored."""
    say = (lambda *a: None) if quiet else print
    say(f"{config.BOT_NAME} {config.VERSION} research: one multi-market portfolio, fixed in "
        f"advance, same gate. Downloads ETH, SOL and gold history the first time "
        f"(a few minutes), then tests (a few minutes).\n")
    result = portfolio.run(markets=markets, quiet=quiet)
    result["tested_at"] = time.strftime("%Y-%m-%d %H:%M")
    result["version"] = f"{config.BOT_NAME} {config.VERSION}"
    result["passed"] = []          # the paper trader trades one market; nothing becomes its candidate
    result["best"] = None
    save(result)
    return result


def apply_to_summary(result, df=None):
    """Show the research on the dashboard. The paper-trading candidate is left alone."""
    path = os.path.join(OUT, "summary.json")
    if not os.path.exists(path):
        return
    with open(path) as f:
        summary = json.load(f)
    summary["research"] = {k: result[k] for k in ("tested_at", "passed", "message", "variants",
                                                   "markets", "avg_correlation", "tried_total")}
    summary["research"]["monthly"] = result.get("monthly", [])
    with open(path, "w") as f:
        json.dump(summary, f, indent=2, default=str)


def save(result):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "research.json"), "w") as f:
        json.dump(result, f, indent=2, default=str)
    lines = [f"# {result['version']}: research", "",
             f"Tested {result['tested_at']}. Every number is out-of-sample (walk-forward). "
             f"Strategy {portfolio.STRATEGY}, each market on an equal slice risking "
             f"{portfolio.SLEEVE_SIZING['risk_pct']:g} % per trade, cap "
             f"{portfolio.SLEEVE_SIZING['max_leverage']:g}x.", "",
             "| market | return % | max drawdown % | Sharpe | return at 2x cost | windows profitable | verdict |",
             "|---|---|---|---|---|---|---|"]
    for r in result["variants"]:
        dbl = r["double_cost_return_pct"]
        lines.append(f"| {r['variant']} | {r['net_return_pct']} | {r['max_drawdown_pct']} | "
                     f"{r['sharpe']} | {'' if dbl is None else dbl} | "
                     f"{r['windows_profitable'] or ''} | {r['verdict']} |")
    lines += ["", f"Average day-to-day correlation between markets: {result['avg_correlation']}"]
    for sym, why in result["skipped"].items():
        lines.append(f"Skipped {sym}: {why}")
    if result.get("monthly"):
        lines += ["", "## Month by month", ""] + portfolio.month_lines(result["monthly"]) + [""]
    lines += [f"Configurations tried in total, all versions: {result['tried_total']}", "",
              result["message"]]
    with open(os.path.join(OUT, "research.md"), "w") as f:
        f.write("\n".join(lines) + "\n")


def main():
    if not os.path.exists(os.path.join(OUT, "summary.json")):
        print("Run python run_all.py first.")
        return
    result = run()
    apply_to_summary(result)
    print("\nSaved results/research.md. Next: python app.py")


if __name__ == "__main__":
    main()
