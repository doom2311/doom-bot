# Pre-registered test: confidence-scaled leverage (written 2026-12-20 08:25 UTC, before any result)

User idea (Dec 20): when many indicators agree a trade should work, use more leverage (2x, 3x, 4x).

## Step 1: do high-confidence breakouts win more?
- Trades: every max_breakout(20) entry (a coin closes at its 20-day high after not doing so the day before),
  on all 20 research coins (main test) and on BTC alone (the live bot's coin), after the warm-up.
- Score at the entry close, one point each, using only data up to that close:
  1. RSI(14) above 50
  2. close above its 200-day average
  3. close also at its 50-day high
  4. that day's volume above its 20-day average
  5. that day's real funding below its own 30-day median (no real funding that day = 0 points)
- Outcome: the trade's return from the entry close to the close of the first day the signal is off.
- Luck check: Spearman correlation between score and trade return; p from 10,000 random shuffles of the
  scores (one-sided, higher score = better). Also shown: average return for score 4-5 vs 0-2, and the
  same check with scores shuffled only inside the same month (so market mood alone can't pass it).
- Pass: p < 0.05 on all 20 coins AND a positive correlation on BTC. Anything else = NO EDGE, stop.
- Also shown: how often the five points agree with each other (correlation), since they often move together.

## Step 2 (only if step 1 passes)
- BTC only, $15, Lighter rules, 30 % stop checked once a day, as in leverage_mc.py.
- Size by score: 0-2 points 2x, 3 points 3x, 4-5 points 4x. Compare with plain 2x.
- Report yearly return, worst fall, chance of hitting the 30 % stop in a year (Monte Carlo, as tested and half edge).
- Same promotion rule as every idea: a history pass only makes it a paper candidate; nothing changes in 2.2.
