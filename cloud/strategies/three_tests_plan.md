# Pre-registered tests: more profit at the same ~5 % stop chance (written 2026-12-20 10:45 UTC, before any result)

User asked (Dec 20, "Test all three"). All on the live BTC bot case: $15 account, Lighter rules (smallest order
$10 per coin, maintenance margin 1.2 %), size counted on at most $15, 30 % total stop. Baseline: plain
max_breakout(20) on BTC at 2x, stop checked once a day (today's 2.2.1). Research only; nothing changes live.

Shared method (cloud/three_tests.py): history test plus 5,000 one-year Monte Carlo paths (20-day blocks), as
tested and with half the edge, as in leverage_mc.py. "Stop chance" = chance of hitting the 30 % stop in a year.
Each idea is sized with the largest of 2x, 2.5x, 3x, 3.5x, 4x whose stop chance (as tested) is at most 5.5 %.

1. Stop checked every hour instead of once a day. No hourly prices can be read from here, so it is modelled
   with each day's low: if the account would reach $10.50 at the day's low, the bot closes at $10.50 minus a
   1 % slip for the up-to-one-hour delay (2 % shown too). Report the stop chance and worst fall at 2x, then
   the size that brings the stop chance back to about 5 % and its return. This is a risk change, not a new
   signal, so it has no luck test; it counts only if it lowers the stop chance at 2x.
2. mb_ensemble_10_20_50 on BTC: the position is 1/3 for each of the 10, 20 and 50-day breakouts BTC is at
   (so 0, 1/3, 2/3 or all of the size). A part below Lighter's $10 minimum isn't opened. Daily stop check.
3. BTC + ETH: each coin has its own 20-day breakout signal and half of the size (2x on $15 = $15 per coin).
   Daily stop check.
For 2 and 3: pass only if, at their own ~5 % size, they beat plain BTC at its ~5 % size (2x) on return and
Sharpe in the history test, AND the daily-return gap passes the luck check at p < 0.025 (two ideas tried).
GitHub: check that an hourly schedule is free for this public repo; the workflow is not changed.
