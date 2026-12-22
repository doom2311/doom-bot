"""
retest_real_funding.py  -  Re-score every registered idea with real funding in the costs (Dec 22 2026).

Until Dec 22 the tests charged Lighter's funding where known and a fixed guess (10 % a year) elsewhere.
Now research.py uses Hyperliquid's real funding history where Lighter's is missing. This script scores
every idea both ways, so the change can be seen. It writes results/research/retest_real_funding.md and
does NOT touch log.csv (old rows stay as they were).

    python retest_real_funding.py
"""
import json
import os

import pandas as pd

import research
from doom import engine


def main():
    queue = json.load(open(research.QUEUE))["ideas"]
    out = {}
    for mode in ("guess", "real"):
        research.FUNDING_IN_PNL = mode
        P = research.research_panel(engine.COINS)
        champs = {"max_breakout": {"family": "max_breakout", "settings": {"lookback": 20, "variant": "max"}},
                  "tsmom_28_5": {"family": "tsmom_28_5_sliced", "settings": {}}}
        for idea in queue:
            if idea["name"] == "mb_funding_rise":                      # scored on guessed funding by design, redone as _real
                continue
            try:
                out[(idea["name"], mode)] = research.score(P, idea, champs[idea["challenges"]])
            except Exception as e:
                out[(idea["name"], mode)] = {"verdict": f"error {e}", "sharpe": float("nan"), "champ_sharpe": float("nan"),
                                             "p_value": float("nan")}
    lines = ["# Re-score with real funding in the costs (Dec 22 2026)", "",
             f"Made {pd.Timestamp.now(tz='UTC'):%Y-%m-%d %H:%M} UTC. Guess = Lighter funding where known, else 10 %/yr. "
             "Real = Lighter where known, else Hyperliquid's real funding (from June 2023), else 10 %/yr.", "",
             "| Idea | Sharpe guess (champ) | Sharpe real (champ) | p guess | p real | Verdict guess | Verdict real |",
             "|---|---|---|---|---|---|---|"]
    changed = []
    for idea in queue:
        n = idea["name"]
        if (n, "real") not in out:
            continue
        g, r = out[(n, "guess")], out[(n, "real")]
        lines.append(f"| {n} | {g['sharpe']:.2f} ({g['champ_sharpe']:.2f}) | {r['sharpe']:.2f} ({r['champ_sharpe']:.2f}) | "
                     f"{g['p_value']:.2f} | {r['p_value']:.2f} | {g['verdict']} | {r['verdict']} |")
        if g["verdict"] != r["verdict"]:
            changed.append(n)
    lines += ["", "- Verdicts that changed: " + (", ".join(changed) if changed else "none") + "."]
    text = "\n".join(lines) + "\n"
    with open(os.path.join(research.OUT, "retest_real_funding.md"), "w", encoding="utf-8") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
