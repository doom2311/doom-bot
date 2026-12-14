# Research loop log

One entry per research cycle (times in IST). History tests only, fake money. A NEW CHALLENGER only starts a paper book; promotion is decided by weekly_review.py on forward days.

## 2026-12-14 11:09 PM IST (cycle 1)

- **Learned from earlier results:** max_breakout (Sharpe 1.30 since 2023) is the strongest book; regime filters on it came closest (BTC above 100-day average 1.69, coin above 200-day average 1.54) but both could be luck. The 28-day trend book is weak (0.90, and negative in the last 365 days). Weekends are not sideways (77 % of weekday moves) and skipping them did worse.
- **Ideas added (2):**
  - `ts_blend_7_14_28_56`: trend vote over 7/14/28/56-day returns (Liu & Tsyvinski 2021; Hurst, Ooi & Pedersen 2017). Sharpe 0.74 vs 0.90, last 365 days -0.17 vs -0.13, p = 0.80. **Discarded:** worse everywhere; short lookbacks add whipsaw.
  - `mb_turtle_20_10`: Turtle channel, enter at 20-day high, exit at 10-day low (Faith 2007). Sharpe 0.81 vs 1.30, worst drop -17.0 % vs -7.9 %, p = 0.96. **Discarded:** holding until a 10-day low gives back too much; the daily "still at a high?" exit is better.
- **New paper challengers:** none.
- **Next:** stay with the breakout family; test pre-registered market-regime rules with textbook settings (not tuned to the near-misses), and a cross-check of breakouts on 4-hour bars if the data allows.
- Self-tests: all passed (42 checks).

## 2026-12-14 11:25 PM IST (cycle 2: shorting in a falling market)

- **Question:** can the bot short? The plain mirror (short every 20-day low, always) already lost: Sharpe 0.43 vs 1.30.
- **Ideas added (2):** the long breakout book unchanged, plus shorts only while BTC is below its 200-day average (Faber 2007 regime filter; Moskowitz, Ooi & Pedersen 2012 trend shorts), same volatility target and costs.
  - `mb_bear_short_breakdown` (short 20-day lows): Sharpe 1.11 vs 1.30. Last 365 days **1.44 vs 0.86**, but older days 0.95 vs 1.62. Worst drop -8.5 % vs -7.9 %. p = 0.77. **Discarded.**
  - `mb_bear_short_trend` (short coins down over 28 days): Sharpe 0.78 vs 1.30. Last 365 days **1.52 vs 0.86**, older days 0.45 vs 1.62. Worst drop -11.0 %. p = 0.87. **Discarded.**
- **What it means:** bear-only shorts helped in the last 12 months (this year's fall) but lost in 2023-2025, so they are not a steady edge. Picking them because of the last year alone would be chasing recent luck.
- **Funding check:** with no assumed funding for shorts (real Lighter funding only), the scores barely move (1.13 and 0.76); shorts earned about 1 %/year in funding at most.
- **New paper challengers:** none.
- **Next:** a short side that switches off faster when the market turns (e.g. a 50-day BTC filter is a tuned change, so it needs its own pre-registered reason first).
- Self-tests: all passed (46 checks).
