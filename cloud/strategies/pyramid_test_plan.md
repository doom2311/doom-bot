# Pre-registered test: adding to winners (pyramiding), written 2026-12-20 08:30 UTC, before any result

User idea (Dec 20): add size only when a trade is already winning. Never add to a losing trade.

## Part A: the research test (all 20 coins, same pass/fail rules as every idea)
- Family breakout_pyramid(lookback 20, step, max_adds 2): the champion max_breakout, but inside each trade,
  once the coin's close is `step` above the entry close, its weight rises by half the first size; at 2 x `step`
  by another half (at most 2x the first size). An add is never taken back while the trade is open; everything
  closes when the breakout signal ends, as now. Decided at the close, held the next day, like every rule.
- Two versions only: step 5 % (mb_pyramid_5) and step 10 % (mb_pyramid_10). Challenges max_breakout.
- Luck check corrected for trying two: a version counts only if research.py's checks pass AND p < 0.025.

## Part B: what it would mean for the live BTC bot ($15, risk numbers only)
- BTC only, Lighter rules, 30 % stop checked once a day, as in leverage_mc.py.
- Plain 2x (today's 2.2.1) vs: open at 2x, add 1x of the account at +step, another 1x at +2 x step,
  so at most 4x. Same two steps (5 %, 10 %).
- Report yearly return, worst fall, Sharpe, chance of hitting the 30 % stop in a year (as tested and half edge).
- Nothing changes in the live bot. A pass only makes it a paper candidate.
