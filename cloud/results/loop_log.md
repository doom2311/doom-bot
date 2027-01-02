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

## 2026-12-14 11:19 PM IST (cycle 2: shorting in a falling market)

- **Question:** can the bot short? The plain mirror (short every 20-day low, always) already lost: Sharpe 0.43 vs 1.30.
- **Ideas added (2):** the long breakout book unchanged, plus shorts only while BTC is below its 200-day average (Faber 2007 regime filter; Moskowitz, Ooi & Pedersen 2012 trend shorts), same volatility target and costs.
  - `mb_bear_short_breakdown` (short 20-day lows): Sharpe 1.11 vs 1.30. Last 365 days **1.44 vs 0.86**, but older days 0.95 vs 1.62. Worst drop -8.5 % vs -7.9 %. p = 0.77. **Discarded.**
  - `mb_bear_short_trend` (short coins down over 28 days): Sharpe 0.78 vs 1.30. Last 365 days **1.52 vs 0.86**, older days 0.45 vs 1.62. Worst drop -11.0 %. p = 0.87. **Discarded.**
- **What it means:** bear-only shorts helped in the last 12 months (this year's fall) but lost in 2023-2025, so they are not a steady edge. Picking them because of the last year alone would be chasing recent luck.
- **Funding check:** with no assumed funding for shorts (real Lighter funding only), the scores barely move (1.13 and 0.76); shorts earned about 1 %/year in funding at most.
- **New paper challengers:** none.
- **Next:** a short side that switches off faster when the market turns (e.g. a 50-day BTC filter is a tuned change, so it needs its own pre-registered reason first).
- Self-tests: all passed (46 checks).

## 2026-12-15 1:08 AM IST (cycle 3)

- **Learned so far:** every change to the breakout book's exit or direction has lost (Turtle hold, mirror shorts, bear shorts). Filters on which breakouts to take came closest (BTC regime 1.69, 200-day average 1.54). So this cycle tests two more entry filters from the literature, with textbook settings.
- **Ideas added (2):**
  - `mb_volume_confirm`: take a breakout only on volume at least 1.5x the 20-day average (O'Neil 2009; Lee & Swaminathan 2000). Sharpe 1.28 vs 1.30; older days 1.83 vs 1.62, last 365 days 0.90 vs 0.86; worst drop -10.9 % vs -7.9 %; p = 0.35. **Discarded for now:** about equal to the champion and the gap could be luck; deeper worst drop.
  - `mb_near_52w_high`: take a breakout only within 25 % of the coin's 1-year high (George & Hwang 2004). Sharpe 0.52 vs 1.30; last 365 days -0.60; worst drop -18.6 %. **Discarded:** in crypto, breakouts far below the yearly high (recoveries) are where much of the profit is.
- **Data note:** Hyperliquid history has prices but zero volume before each coin started trading there (55 to 691 days per coin); those prices match the market, so they stay in for signals, and the volume filter keeps plain breakouts on those days.
- **New paper challengers:** none. A `volume` column was added to the price panel (no change to the paper books' rules).
- Self-tests: all passed (48 checks).

## 2026-12-15 3:08 AM IST (cycle 4)

- **Learned so far:** filters on what to hold beat changes to how to exit or trade direction. The 28-day trend book is weakest (Sharpe 0.90, negative in the last 365 days), so this cycle aims one idea at it.
- **Ideas added (2):**
  - `mb_ensemble_10_20_50`: average of 10, 20 and 50-day breakout books (Zarattini, Pagani & Barbon 2025; Clenow 2013). Sharpe 1.44 vs 1.30; older days 1.79 vs 1.62; last 365 days 0.90 vs 0.86; worst drop -8.2 % vs -7.9 %; p = 0.10. **Not kept:** better on every split but the gap could still be luck (needs p < 0.05). Closest idea so far.
  - `ts_btc_regime_200`: hold the 28-day trend book only while BTC is above its 200-day average (Faber 2007). Sharpe 1.36 vs 0.90; older days 1.54 vs 1.32; last 365 days 0.81 vs -0.13; worst drop -11.4 % vs -13.0 %; p = 0.30. **Not kept:** better on every split, but the gap could be luck.
- **Pattern:** a BTC regime filter has now improved both books (1.69 vs 1.30 on breakouts, 1.36 vs 0.90 on trend), each time short of the luck bar. Neither result proves it alone, but two books pointing the same way justify one combined, pre-registered test next cycle rather than another single filter.
- **New paper challengers:** none.
- Self-tests: all passed (50 checks).

## 2026-12-15 5:08 AM IST (cycle 5)

- **Learned so far:** a BTC regime filter improved the Sharpe of both books in cycle 4. This cycle is the one combined, pre-registered test planned then, with the textbook 200-day setting.
- **Ideas added (2):**
  - `mb_btc_regime_200`: breakout book only while BTC is above its 200-day average. Sharpe 1.41 vs 1.30; older days 1.54 vs 1.62, last 365 days 1.06 vs 0.86; worst drop -5.9 % vs -7.9 %; total profit since 2023 +48 % vs +70 %; p = 0.88. **Discarded.**
  - `combo_regime_200`: half breakout, half 28-day trend, both only while BTC is above its 200-day average. Sharpe 1.60 vs 1.30; older days 1.76 vs 1.62, last 365 days 1.15 vs 0.86; total profit +57 % vs +70 %; worst drop -10.6 % vs -7.9 %; p = 0.71. **Discarded.**
- **What it means:** regime filters keep the bot in cash more, which smooths the ride (higher Sharpe, shallower drop on the breakout book) but earns less in total. The entry bar asks for more profit per day, not just a smoother ride, so neither qualifies. The best total profit so far is still `mb_ensemble_10_20_50` (+82 % vs +70 %, p = 0.10, cycle 4).
- **New paper challengers:** none.
- **Next:** stop adding filters to the breakout book (6 tried, none passes); look for a different source of return to add alongside it.
- Self-tests: all passed (52 checks).

## 2026-12-15 7:08 AM IST (cycle 6)

- **Learned so far:** six filters on the breakout book have all failed the entry bar, so this cycle tries two different sources of return instead, both aimed at the weak 28-day trend book.
- **Ideas added (2):**
  - `ts_low_vol_5`: hold the 5 calmest coins by 60-day volatility (Burggraf & Rudolf 2021; Frazzini & Pedersen 2014). Sharpe 0.41 vs 0.90; last 365 days -1.24 vs -0.13; total +14 % vs +36 %; worst drop -20.2 % vs -13.0 %; p = 0.88. **Discarded:** calm coins still fall with the market; no low-volatility premium here.
  - `pair_eth_btc`: ETH/BTC pairs trade, enter at 2 standard deviations from the 20-day average, exit at the average (Gatev, Goetzmann & Rouwenhorst 2006). Sharpe 0.32 vs 0.90; older days -0.09, last 365 days 1.18 vs -0.13; total +8 % vs +36 %; worst drop -16.5 %; p = 0.83. **Discarded:** lost on 2023-2025, matching Fil & Kristoufek (2020) that daily crypto pairs trading is weak after costs.
- **New paper challengers:** none (26 ideas tested so far).
- **Running note:** the daily paper run due at 5:45 AM IST had not started on GitHub by 7:08 AM IST (scheduled runs can be late or skipped). No days are lost: the next run catches up every missed day.
- Self-tests: all passed (54 checks).

## 2026-12-15 9:08 AM IST (cycle 7)

- **Paper books:** the daily run came in 90 minutes late (7:14 AM IST) and caught up to Dec 14. Both books stayed in cash while BTC fell 3.9 % that day, so no money was at risk.
- **Learned so far:** 26 ideas, none passes. Costs were the one part of the breakout book not yet tested.
- **Idea added (1):**
  - `mb_smooth_half`: move only half way to the breakout book's new target each day (Garleanu & Pedersen 2013). Sharpe 1.05 vs 1.30; older days 1.32 vs 1.62, last 365 days 0.66 vs 0.86; total +67 % vs +70 %; worst drop -14.9 % vs -8.0 %; p = 0.51. **Discarded.**
- **What it means:** smoothing cut trading costs only from 6.3 % to 6.0 % of the account since 2023, because the smoothed book still trades a little every day. ~~Most trading comes from the daily volatility resizing.~~ [Correction in cycle 8: resizing is only about 13 % of trading; the rest is the signal itself.] Being slow to exit made the worst drop almost twice as deep. Costs are not what holds the bot back.
- **New paper challengers:** none (27 ideas tested).
- **Next:** one idea per cycle is enough while results keep pointing the same way. ~~Next, test a weekly volatility resize.~~ [Dropped in cycle 8: resizing is too small a share of trading to matter.]
- Self-tests: all passed (55 checks).

## 2026-12-15 11:08 AM IST (cycle 8)

- **Correction to cycle 7:** I measured where the breakout book's trading comes from: about 13 % from the daily volatility resizing and 87 % from the signal itself. So the planned "weekly resize" idea is dropped; it can't move costs much. Cycle 7's entry is marked with the correction.
- **Idea added (1):**
  - `mb_relative_btc`: buy an altcoin when its price in BTC is at a 20-day high, i.e. it is beating BTC (Levy 1967 relative strength). Sharpe 0.31 vs 1.30; older days 1.57 vs 1.62 but last 365 days -1.36 vs 0.86; total +11 % vs +70 %; worst drop -25.7 % vs -8.0 %; p = 0.96. **Discarded:** coins beating BTC in a falling market are often just falling more slowly, so this kept buying in the downturn while the dollar breakout stayed in cash.
- **Takeaway:** the dollar-price breakout's biggest strength is that it goes to cash in a falling market. Rules that stay invested in a downturn (relative strength, low volatility, shorts) have all lost to it.
- **New paper challengers:** none (28 ideas tested).
- Self-tests: all passed (56 checks).

## 2026-12-15 1:07 PM IST (cycle 9)

- **Learned so far:** the breakout book wins because it shrinks to cash when few coins are rising. This cycle gives the weak 28-day trend book the same property.
- **Idea added (1):**
  - `ts_ma50_breadth`: hold coins closing above their 50-day average, with the book sized by the share of coins in an uptrend (Brock, Lakonishok & LeBaron 1992; Corbet et al. 2019 on crypto). Sharpe 0.84 vs 0.87; older days 1.20 vs 1.31, last 365 days 0.10 vs -0.22; total +34 % vs +34 %; worst drop -18.9 % vs -13.8 %; p = 0.52. **Discarded:** about the same profit with a deeper worst drop.
- **What it means:** shrinking with breadth helped the trend book a little in the last year but not overall; the 50-day average is slower to leave than a 20-day high, which shows in the deeper drop. Nine cycles in, the breakout book remains the best rule found, and nothing has earned a paper slot beside it.
- **New paper challengers:** none (29 ideas tested).
- Self-tests: all passed (57 checks).

## 2026-12-15 3:08 PM IST (cycle 10: sizing, not a new rule)

- **Why no new rule this cycle:** 29 ideas have been tested and every extra test raises the chance that one passes by luck. The user's second goal is more profit, and size is a lever that needs no new rule, so this cycle measured how big the breakout book could safely be.
- **Method:** the breakout book's daily results since Aug 2023, rescaled to 10/15/20/30 % yearly volatility, 5,000 one-year Monte Carlo paths (20-day blocks). Also a cautious case with half the tested edge, since history tests flatter a rule. New script `sizing_mc.py`, results in `results/research/sizing.md`.
- **Results (typical year / chance of a 30 % drop):**
  - As tested: 10 % gives +15 % / 0 %; 15 % gives +23 % / 0 %; 20 % gives +31 % / 0 %; 30 % gives +47 % / 3 %.
  - Half the edge: 10 % gives +6 % / 0 %; 15 % gives +9 % / 0.1 %; 20 % gives +11 % / 2.9 % (and a 29 % chance of a 20 % drop); 30 % gives +15 % / 25 %.
- **What it means:** if the edge holds, the book could later run at 15 % volatility (1.5x today's size) and stay well inside the safety line even if the edge is only half as good. 20 % passes the 30 % line but gives a 3 in 10 chance of a 20 % drop in the cautious case. Nothing changes now: the paper books stay at 10 % until forward days confirm the edge.
- **New paper challengers:** none.
- Self-tests: all passed (57 checks).

## 2026-12-15 5:08 PM IST (cycle 11: data check, not a new rule)
- Question: do the Hyperliquid prices used for research match the Lighter prices the paper books trade on? If not, research wins might not carry over.
- Overlap: 394 days (2025-11-16 to 2026-12-14), 18 coins.
- Daily returns: correlation per coin at least 0.9956 (FIL), median 0.99955. Average daily gap 0.02% for BTC/ETH/SOL, worst FIL 0.27%, DOT 0.22%, XLM 0.19%, BCH 0.16%.
- Champion books on both price sets (same Lighter funding, 334 scored days):
  - max_breakout: Hyperliquid Sharpe 0.98, +14.3%, worst drop -4.9%; Lighter Sharpe 1.20, +18.0%, worst drop -3.8%. Daily pnl correlation 0.994.
  - tsmom_28_5: Hyperliquid -0.18, -2.1%; Lighter -0.09, -1.3%. Daily pnl correlation 0.999.
- Finding: research data and paper data agree closely, so research results should carry over. Hyperliquid scores come out slightly lower, so the research bar is, if anything, a little strict.
- No new idea added, no challengers (29 ideas tested so far). Nothing changed in the bot.

## 2026-12-15 6:25 PM IST: slower pace (user said yes: "Yes, slow it down")
- Why: every new rule tested is another chance for a weak idea to pass by luck (about 1 in 20 at the 0.05 bar). The problem is luck, not speed.
- Rule cycles: new rules only in the 11 AM, 1 PM, 3 PM and 5 PM IST cycles, Monday to Friday. At most one new rule per rule cycle, so at most 4 a weekday.
- Check cycles: every other cycle (nights, early mornings, weekends) adds no new rule. It runs one check instead, in turn: paper-book health (daily run on time, books match their rules, catch-up worked), data quality (gaps, stale prices, Hyperliquid vs Lighter), sizing (Monte Carlo at today's vol target), regime (which market state we are in and how the champions did in similar states before).
- Challenger slots stay at 6 and fill only from ideas that pass at this slower rate.
- Unchanged: entry bar, Bonferroni promotion after 28+ forward paper days, paper only, no keys.

## 2026-12-15 6:30 PM IST: mb_ensemble_10_20_50 put on paper (USER-APPROVED EXCEPTION, not a pass)
- What: average of 10, 20 and 50-day breakouts, challenging max_breakout. Research (cycle 4): Sharpe 1.44 vs 1.30, last 365 days 1.79 vs 1.62, total +82% vs +70%, worst drop -8.2% vs -7.9%.
- It FAILED the entry bar (p = 0.10, bar is 0.05), so it is not a research pass. The user said "Yes, paper test it" on Dec 15, so it runs anyway.
- Setup: same as the champion. $1,000 fake money, 10% yearly volatility, Lighter prices, start 2026-12-16 (first forward day on the next daily run). Uses 1 of the 6 challenger slots.
- Promotion unchanged: only through weekly_review.py after 28+ forward paper days and the Bonferroni luck check. Paper only, no keys.

## 2026-12-15 7:07 PM IST: check cycle (paper-book health), no new rule
- Daily paper run: last one 2026-12-15 01:44 UTC (cron is 00:15, so about 90 minutes late, which GitHub sometimes does). Status ok, self-tests passed, Lighter prices for all 18 coins, last whole day 2026-12-14. Every scheduled run in the last 24 hours (1 daily, 5 research) succeeded.
- Books: both champions at $1,000.00 and in cash after 1 forward day. log.csv has the 2 rows per day it should, no gaps.
- Cash is correct, not a bug: re-running max_breakout(20, max) on the same prices gives no signal on 2026-12-14. The closest coin (XLM) is 7.0% below its 20-day high, and the last day with any signal was 2026-12-03. The average coin fell about 30% over the last 30 days, and the book sat in cash on 55 of the last 60 days. This is the rule doing its job in a falling market.
- Data: no missing prices on the last day; the largest move in 30 days was FIL +21.8% on 2026-12-04, already confirmed against Hyperliquid in cycle 11.
- Challenger mb_ensemble_10_20_50 is in place and starts with the 2026-12-16 run; nothing to check yet.
- Nothing changed in the bot. Next check in turn: data quality.

## 2026-12-15 9:07 PM IST: check cycle (data quality), no new rule
- Paper prices (data/daily) and research prices (data/research): all 18 coins end on 2026-12-14, no missing days, no duplicate days, no broken candles (high below close, low above open, zero prices), no stuck prices (no coin unchanged 3 days running).
- BTC's 2026-12-14 close in the paper cache ($45,718.50) matches what the GitHub dry-run check of 2.1 loaded from Lighter today.
- Funding over the last 30 days averages 0.002 % a day; the largest single day is 0.25 %, normal for a funding spike.
- Moves over 15 % in the last 30 days: only 2026-12-04, when 10 coins rose 15-22 % together. A market-wide day, already matched against Hyperliquid in cycle 11.
- Nothing changed in the bot. Next check in turn: sizing.

## 2026-12-15 11:07 PM IST: check cycle (sizing), no new rule
- Paper books: re-ran sizing_mc.py on prices to 2026-12-14. Same numbers as cycle 10 (no new day of data since). At today's 10 % target: typical year +15.2 %, bad year (1 in 20) -3.8 %, 0.0 % chance of a 30 % drop; half the edge: +6.0 %, -11.5 %, 0.0 %. Paper books stay at 10 %.
- Live 2.1 (BTC only, one $10.29 position on $15): re-ran the $15 size check with Lighter's real BTC maintenance margin of 1.2 % (read by the GitHub dry-run check; the size check had assumed 1 %). No change: typical year +11.5 % (+5.2 % with half the edge), bad year -8.3 % (-14.6 %), 0 % chance of a 30 % drop (0.08 % with half the edge), 0 % liquidation. Even a 5 % maintenance margin gives the same answer, because the position is only about 0.7x and BTC's worst fall while held since 2023 was 8.2 %.
- Nothing changed in the bot. Next check in turn: regime.

## 2026-12-16 1:07 AM IST: check cycle (regime), no new rule
- Market now (to 2026-12-14): BTC $45,717 is 34.3 % below its 200-day average ($69,600). BTC's 30-day volatility is 81.5 % a year, higher than on 98 % of days since Aug 2023. None of the 18 coins is above its 50-day average. A falling, very jumpy market.
- How the champions did in similar markets since Aug 2023 (history test, 10 % volatility target):
  - All 1,224 days: max_breakout +16.6 % a year (Sharpe 1.30); tsmom_28_5 +9.4 % (0.87).
  - BTC below its 200-day average (493 days): max_breakout -4.9 % a year (-0.64), holding on 41 % of days; tsmom_28_5 -15.5 % (-1.74).
  - Same plus high volatility and fewer than 25 % of coins above their 50-day average (186 days, like now): max_breakout -2.3 % a year (-0.53), holding on only 22 % of days; tsmom_28_5 -14.6 % (-2.82).
- Reading: in markets like this one the breakout book mostly waits in cash and loses only a little when it does trade; tsmom loses more. Gating both books on BTC's 200-day average was already tested (mb_btc_regime_200, ts_btc_regime_200, combo_regime_200) and did not pass, so no new idea from this.
- Live 2.1 (BTC only): BTC is 24.5 % below its 20-day high, so it stays in cash until BTC makes a new 20-day high.
- Nothing changed in the bot. Next check in turn: paper-book health.

## 2026-12-16 3:07 AM IST: check cycle (paper-book health), no new rule
- No daily paper run since the last health check (next one is due 00:15 UTC = 5:45 AM IST). The last one (2026-12-15 01:44 UTC) is still the latest: ok, self-tests passed, both books $1,000.00 in cash.
- All 10 workflow runs in the last day succeeded: 9 research runs and the new 2.1 dry-run check on Lighter public data.
- Challenger mb_ensemble_10_20_50 is in strategies/challengers and starts with the next daily run (2026-12-16); its first forward day is scored the day after.
- Nothing changed in the bot. Next check in turn: data quality (after the 5:45 AM daily run adds 2026-12-15).

## 2026-12-16 5:07 AM IST: check cycle (data quality), no new rule
- No new prices since the 9:07 PM data check: the 2026-12-15 daily candle closes at 00:00 UTC (5:30 AM IST) and the daily run fetches it at 5:45 AM. The cached data is the same as at that check (all 18 coins to 2026-12-14, no gaps, no broken candles), so there was nothing new to check.
- The next check cycle repeats the data-quality check on the 2026-12-15 candle and the challenger's first run.
- Nothing changed in the bot.

## 2026-12-16 7:07 AM IST: check cycle (data quality on the 2026-12-15 candle + challenger's first run), no new rule
- Daily paper run: 2026-12-16 01:19 UTC (about an hour late, normal for GitHub). Ok, self-tests passed, Lighter prices for all 18 coins, 3 new log rows (2 champions + the challenger).
- 2026-12-15 candle: no missing prices, moves between -3.4 % (DOGE) and +2.9 % (LTC), widest intraday swing +4.9 % / -4.5 %, largest funding 0.075 % for the day. Clean. Research prices still end 2026-12-14 (the last research run was before the candle closed); the next one adds it.
- Champions: both still $1,000.00 and in cash. Correct: no coin closed at its 20-day high (BTC fell another 3.1 %).
- Challenger mb_ensemble_10_20_50: started as planned. It holds TRX ($21.40) and LTC ($9.20), 0.031x in total. Checked by hand: TRX and LTC are the only coins at a 10-day high, none at a 20-day or 50-day high, so its 10-day part is the only one active. Correct by its rule.
- Nothing changed in the bot. Next check in turn: sizing.

## 2026-12-16 9:07 AM IST: check cycle (sizing), no new rule
- Re-ran sizing_mc.py with research prices to 2026-12-15 (1,225 days). Changes from one more day are tiny: at the 10 % target, typical year +15.1 % (was +15.2 %), bad year -4.0 % (was -3.8 %), 0.0 % chance of a 30 % drop; half the edge: +5.9 %, -11.7 %, 0.0 %. At 15 %: +22.9 %, 0.0 % chance of a 30 % drop (0.1 % with half the edge).
- Paper books stay at 10 % until forward days confirm the edge. Live 2.1 (BTC only, one smallest order) is unchanged; its sizing was rechecked last night with Lighter's real margin.
- Updated results/research/sizing.md. Nothing changed in the bot. Next check in turn: regime.

## 2026-12-16 11:07 AM IST: rule cycle, 1 new idea (mb_squeeze_20_120)
- Pre-registered first (own commit, before any result): buy a coin at its 20-day high only if its volatility over the 20 days before was below its own 120-day median (a "squeeze"). Challenges max_breakout. Source: Bollinger's squeeze; volatility clustering (Engle 1982, Bollerslev 1986).
- Result, history since Aug 2023 (1,225 days, prices to 2026-12-15): Sharpe 0.67 vs the champion's 1.30; older days 0.67 vs 1.62; last 365 days 0.69 vs 0.86. Total +22.3 % vs +70.2 %, worst drop -10.1 % vs -8.0 %. p = 1.00. NO EDGE on every test.
- Finding: the breakout edge does NOT come from quiet coins waking up. It comes from breakouts in coins that are already moving, which this filter throws away. Squeeze-style filters can be dropped from the list.
- 30 ideas tested, none passed the bar (strict luck bar now p < 0.0017). Challengers unchanged: mb_ensemble_10_20_50 (user exception). Self-tests passed (including no-lookahead for the new rule).
- Next: 1 PM rule round.

## 2026-12-16 1:07 PM IST: rule cycle, 1 new idea (mb_liquid_top8)
- Pre-registered first (own commit, before any result): the breakout rule only on the 8 coins with the most dollar trading over the previous 30 days. Challenges max_breakout. Source: Liu, Tsyvinski & Wu (2022); Amihud (2002). Chosen before seeing any result, not as the opposite of the failed squeeze idea.
- Result (1,225 days to 2026-12-15): Sharpe 1.53 vs 1.30; older days 1.73 vs 1.62; last 365 days 1.07 vs 0.86; worst drop -5.3 % vs -8.0 %. But total +50.9 % vs +70.2 %, and the profit gap test gives p = 0.84. NO EDGE by the pre-registered bar (the only failed check is "could be luck").
- Reading: steadier and shallower drops, but less money, so the better Sharpe is not proof. A version sized up to the champion's risk would have to be registered as a new idea, and it would be chosen after seeing this result, so it would need to clear the strict bar (p < 0.0016) to count. Not added now.
- It does agree with the live choice: the most traded coin (BTC) is the cleaner breakout market.
- 31 ideas tested, none passed. Challengers unchanged. Self-tests passed.
- Next: 3 PM rule round.

## 2026-12-16 3:07 PM IST: rule cycle, 1 new idea (mb_hold7)
- Pre-registered first (own commit f8f62f3, before any result): the breakout rule, but each breakout is held for 7 days instead of being sold the first day it stops making a new 20-day high. Challenges max_breakout. Source: Liu & Tsyvinski (2021), crypto momentum lasting 1-4 weeks. Differs from the Turtle exit and from smoothing already tested.
- Result (1,225 days to 2026-12-15): Sharpe 0.95 vs 1.30; older days 1.31 vs 1.62; last 365 days 0.26 vs 0.86. Total +40.8 % vs +70.2 %, worst drop -16.5 % vs -8.0 %. p = 0.91. NO EDGE on every test.
- Finding: this backs up what the earlier tests showed. The champion's edge is getting out on the first day a coin stops breaking out. Holding longer keeps money in coins that are turning down and doubles the worst drop. Ideas that hold longer (fixed hold, Turtle exit, smoothing) can be dropped from the list.
- 32 ideas tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 5 PM rule round.

## 2026-12-16 5:07 PM IST: rule cycle, 1 new idea (mb_downvol)
- Pre-registered first (own commit 516699e, before any result): the same breakout signal and book size as the champion, but each coin sized by its downside volatility (falling days only) instead of total volatility. Challenges max_breakout. Source: Wang & Yan (2021); Moreira & Muir (2017).
- Result (1,225 days to 2026-12-15): Sharpe 1.27 vs 1.30; older days 1.60 vs 1.62; last 365 days 0.82 vs 0.86. Total +67.6 % vs +70.2 %, worst drop -8.1 % vs -8.0 %. p = 0.82. NO EDGE.
- Finding: almost the same as the champion. How money is split between coins that are breaking out barely matters; the result is set by when the bot is in or out. Further sizing tweaks between coins are unlikely to help, so they can be dropped from the list.
- 33 ideas tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Last rule round of the day. Next: check cycles (regime next in turn).

## 2026-12-16 7:07 PM IST: check cycle (regime), no new rule
- Market now (to 2026-12-15): BTC $44,279 is 36.2 % below its 200-day average ($69,455), a little further down than yesterday (-34.3 %). BTC's 30-day volatility is 81.1 % a year, still higher than on 98 % of days since Aug 2023. None of the 20 coins is above its 50-day average.
- Same falling, very jumpy market as the 1:07 AM check, so the reading is unchanged: in markets like this max_breakout made -2.3 % a year and held something on only 22 % of days; tsmom_28_5 lost more.
- Nearest to a breakout: XLM 7.9 % and TRX 8.1 % below their 20-day highs, then LTC 10.0 %. Both champion books stay in cash until one of them makes a new 20-day high.
- Live 2.1 (BTC only): BTC is 26.9 % below its 20-day high ($60,554), so it stays in cash.
- Nothing changed in the bot. Next check in turn: paper-book health.

## 2026-12-16 9:07 PM IST: check cycle (paper-book health), no new rule
- GitHub runs today: the daily paper run (01:18 UTC) and all 8 research runs finished with success.
- Paper books (last whole day 2026-12-15): max_breakout and tsmom_28_5 at $1,000.00, in cash, which is correct with no coin at a 20-day high and none with a positive 28-day return. BTC fell 6.9 % over the same 2 days.
- Challenger mb_ensemble_10_20_50 started from the Dec 15 close with TRX ($21.40) and LTC ($9.20), 3 % of the account in total, as its 10-day rule says. First result comes with tomorrow's 5:45 AM run.
- Nothing changed in the bot. Next check in turn: data quality.

## 2026-12-16 11:07 PM IST: check cycle (data quality), no new rule
- No new candle since the 7:07 AM check (Dec 16 closes at 05:30 IST; tomorrow's 5:45 AM run adds it). Both price stores end 2026-12-15: research 20 coins, daily (Lighter) 18 coins. No missing days and no daily move over 40 % since Nov 15.
- Research prices (Hyperliquid) vs daily prices (Lighter) since Nov 1: typical close gap 0.04 %. Largest single gaps DOT 1.2 % (Dec 11), FIL 1.1 %, XLM 0.8 %. None of these flipped a 20-day breakout signal: 0 of 810 coin-days differ between the two sources.
- Clean. Nothing changed in the bot. Next check in turn: sizing.

## 2026-12-17 1:07 AM IST: check cycle (sizing), no new rule
- No new candle since the 9:07 AM sizing refresh, which already used prices to 2026-12-15, so results/research/sizing.md is current and was not re-run.
- Live 2.1 size check at the Dec 15 BTC close ($44,279): Lighter's smallest BTC order is 0.00023 BTC = $10.18, inside the $15 cap. It stays near $10 at lower prices too (0.00025 BTC at $40,000; 0.0005 BTC at $20,000), so a BTC fall cannot push the smallest order past the cap.
- Nothing changed in the bot. Next check in turn: regime.

## 2026-12-17 3:07 AM IST: check cycle (regime), no new rule
- No new candle since the 7:07 PM regime check (Dec 16 closes at 05:30 IST and arrives with the 5:45 AM run), so the regime numbers are the same: BTC 36.2 % below its 200-day average, 30-day volatility at the 98th percentile, none of the 20 coins above its 50-day average.
- Both champion books and live 2.1 stay in cash. Next regime look comes after the Dec 16 candle.
- Nothing changed in the bot. Next check in turn: paper-book health (after the 5:45 AM run).

## 2026-12-17 5:07 AM IST: check cycle (paper-book health), no new rule
- The Dec 16 candle closes at 05:30 IST and the daily paper run is due at 05:45 IST, so nothing new to check in the books yet; they are as at 9:07 PM (both champions $1,000.00 in cash, challenger holding TRX and LTC).
- GitHub: every research run since the 9:07 PM check finished with success (latest 23:05 UTC).
- Nothing changed in the bot. The 7:07 AM check will cover the Dec 16 candle and the challenger's first day (data quality).

## 2026-12-17 7:07 AM IST: check cycle (data quality on the 2026-12-16 candle + challenger's first day), no new rule
- Daily paper run: 2026-12-17 01:00 UTC (45 minutes late, normal for GitHub). Success, self-tests passed, Lighter prices for all 18 coins. Research run at 01:35 UTC also added the candle.
- 2026-12-16 candle: no missing prices, moves between -3.2 % (NEAR) and +5.0 % (FIL), funding small (largest on FIL). Clean.
- Champions: both still $1,000.00 and in cash. Correct: no coin closed at a 20-day high. BTC closed at $44,018, 26.6 % under its 20-day high ($59,979).
- Challenger mb_ensemble_10_20_50, first full day: $999.97 (-$0.03). It dropped LTC and kept TRX ($16.10, 1.6 % of the account). Checked by hand: TRX is the only coin at a 10-day high and none is at a 20-day or 50-day high, so this is correct by its rule.
- Live 2.1 (BTC only) stays in cash.
- Nothing changed in the bot. Next: 9:07 AM sizing check, then the 11 AM rule round.

## 2026-12-17 9:07 AM IST: check cycle (sizing refresh with the 2026-12-16 candle), no new rule
- Re-ran the sizing study (1,226 days to 2026-12-16). Practically unchanged: at the 10 % target a typical year is +15.0 % and a bad year (1 in 20) -3.9 %, with no chance of a 30 % drop. At 15 % it is +22.8 %, -6.0 %, ~~0.3 % chance of a 30 % drop. With half the edge, 15 % still has a 9.3 % chance of a 30 % drop, above the 5 % safety line.~~ [Corrected Dec 18: those were the chances of a 20 % drop. The chance of a 30 % drop at 15 % is 0.0 %, and 0.1 % with half the edge, well inside the 5 % line.]
- So the paper books stay at 10 %. Going to 15 % is still only for after forward paper days back up the edge.
- Updated results/research/sizing.md. Nothing changed in the bot. Next: 11 AM rule round.

## 2026-12-17 11:07 AM IST: rule cycle, 1 new idea (ts_tstat_28_1)
- Pre-registered first (own commit d2b30f4, before any result): tsmom, but a coin is bought only when its 28-day uptrend is clear (t-statistic of daily returns above 1), not on any positive 28-day return. Same 5-day checks and sizing as tsmom_28_5, which it challenges. Source: Baltas & Kosowski; Moskowitz, Ooi & Pedersen (2012).
- Result (1,226 days to 2026-12-16): Sharpe 0.75 vs the champion's 0.87; older days 1.44 vs 1.30 (better); last 365 days -0.98 vs -0.21 (much worse). Total +29.0 % vs +34.3 %, worst drop -18.1 % vs -13.8 %. p = 0.63. NO EDGE.
- Finding: waiting for a clear uptrend helped in the older, trending years but hurt badly in the last year, when trends were short and it bought late, near the top. Same lesson as the breakout tests: being quick matters more than being sure.
- 34 ideas tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 1 PM rule round.

## 2026-12-17 1:07 PM IST: rule cycle, 1 new idea (mb_funding_rise), NOT TESTABLE with current data
- Pre-registered first (own commit 3d4bfdd, before any result): the breakout rule, skipping a coin while its 3-day funding is positive and above its own 30-day average (longs crowding in). Source: Schmeling, Schrimpf & Todorov (2023), Crypto carry.
- Result: exactly the champion's numbers (Sharpe 1.30, +70.2 %, p = 1.00). The filter never switched on.
- Why: the research prices have real Lighter funding on only 1 % of coin-days; every other day uses a fixed guess (longs pay 10 % a year). A fixed number never "rises above its own average", so this rule cannot be tested on this history. The research script's NO EDGE label is a placeholder here, not a finding.
- The same problem applies to the older mb_funding_filter (Dec 15): its small difference from the champion comes only from the few real funding days, so that result is not a real test either.
- Not counted as a tested idea: 35 registered, 34 really tested, none passed.
- Possible fix for a later check cycle: load real funding history (Hyperliquid's public funding history, read on GitHub where the API can be reached) into the research prices, then re-run both funding ideas as already registered. Nothing changed in the bot.
- Next: 3 PM rule round.

## 2026-12-17 3:07 PM IST: rule cycle, 1 new idea (mb_top3)
- Pre-registered first (own commit 915d62a, before any result): the breakout rule, but on days when more than 3 coins break out, hold only the 3 with the best 20-day gain. Challenges max_breakout. Source: Goyal & Jegadeesh (2018); Antonacci (2014).
- The rule changed the book on 252 of the 713 days that had any breakout, so this was a real test.
- Result (1,226 days to 2026-12-16): Sharpe 1.06 vs 1.30; older days 1.56 vs 1.62; last 365 days -0.25 vs 0.86. Total +35.2 % vs +70.2 %, worst drop -10.0 % vs -8.0 %. p = 0.92. NO EDGE on every test.
- Finding: the strongest breakouts are not better than the rest; holding all of them spreads the risk and does better. Picking "the best few" among breakouts can be dropped from the list.
- 36 registered, 35 really tested (mb_funding_rise could not be tested), none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 5 PM rule round.

## 2026-12-17 5:07 PM IST: rule cycle, 1 new idea (ts_skip5)
- Pre-registered first (own commit 49671a5, before any result): tsmom with the trend measured from 28 days ago to 5 days ago, leaving out the latest 5 days. Challenges tsmom_28_5. Source: Jegadeesh & Titman (1993); Dobrynskaya (2021).
- Result (1,226 days to 2026-12-16): Sharpe 0.81 vs 0.87; older days 1.25 vs 1.30; last 365 days -0.25 vs -0.21. Total +31.7 % vs +34.3 %, worst drop -13.5 % vs -13.8 %. p = 0.62. NO EDGE.
- Finding: a little worse on every test, and close to the champion. Crypto shows no useful short-term snap-back at this scale: the latest days carry trend, not noise. The stock-style skip period does not carry over.
- 37 registered, 36 really tested (mb_funding_rise could not be tested), none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Last rule round of the day. Next: check cycles (regime next in turn).

## 2026-12-17 7:07 PM IST: check cycle (regime), no new rule
- Market now (to 2026-12-16): BTC $44,026 is 36.5 % below its 200-day average ($69,305). 30-day volatility 81.1 % a year, still at the 98th percentile since Aug 2023. None of the 20 coins is above its 50-day average. Same falling, very jumpy market as yesterday.
- Nearest to a 20-day breakout: TRX 6.8 % below (it is at a 10-day high, which is why the challenger holds it), then XLM 10.6 %, LTC 10.8 %. Both champion books and live 2.1 stay in cash.
- Nothing changed in the bot. Next check in turn: paper-book health.

## 2026-12-17 9:07 PM IST: check cycle (paper-book health), no new rule
- GitHub runs today: the daily paper run (01:00 UTC) and all 8 research runs finished with success.
- Paper books (last whole day 2026-12-16): both champions $1,000.00 in cash, correct with no coin at a 20-day high. Challenger mb_ensemble_10_20_50 at $999.97, holding only TRX ($16.10), correct by its 10-day rule.
- Nothing changed in the bot. Next check in turn: data quality (after tomorrow's 5:45 AM run brings the Dec 17 candle).

## 2026-12-17 11:07 PM IST: check cycle (data quality), no new rule
- No new candle since the 7:07 AM check (Dec 17 closes at 05:30 IST). Both price stores end 2026-12-16 with no gaps; the Dec 16 candle was already checked and clean.
- Funding gap found at 1 PM, looked at more closely: research prices come from Hyperliquid candles only. The code can already read Hyperliquid's funding history, but the research refresh leaves it out on purpose and uses a cautious fixed cost (longs pay 10 % a year) except on the few days with real Lighter funding (1 % of coin-days).
- Plan, not done tonight: store Hyperliquid's real funding next to the research prices, first only as a side check (how far the 10 % guess is from real funding, coin by coin), then re-run the two funding ideas as registered. The pass/fail numbers keep the cautious guess unless the side check shows it is badly off, because switching it would move every published result. Nothing changed in the bot.
- Next check in turn: sizing.

## 2026-12-18 1:00 AM IST: change to the research loop (asked by the user)
- The user asked for strategy ideas from published research, including papers from institutional trading firms. From now on each new rule in the 11 AM/1/3/5 PM rounds comes from such a paper where possible (academic journals, AQR, Man Group and similar), and the paper is named in the idea and in its result. Nothing else changes: same pre-registration, same pass/fail checks, same luck test, same challenger and promotion rules, same pace. A well-known paper does not lower any bar.
- Real funding history added as a side store: new cloud/funding_history.py reads Hyperliquid's public funding history (no keys) into data/research_funding during each GitHub research run, about 8 minutes of downloading a run, carrying on where it stopped, so the full history since 2023 fills over a few runs. It writes results/research/funding_check.md (real funding vs the 10 %-a-year guess, coin by coin, and against Lighter's own funding).
- Funding ideas now read the real funding where it exists (and do nothing on days without it). Pass/fail costs still use the cautious 10 % guess, so no published result moves.
- Once the history is filled: re-run mb_funding_filter and mb_funding_rise exactly as registered, then funding carry ideas from the literature.
- Self-tests passed. Nothing changed in the paper books or live 2.1.

## 2026-12-18 1:07 AM IST: check cycle (funding download, in place of the sizing check), no new rule
- Started one research run on GitHub by hand (19:42 UTC) so the funding download could begin before the next scheduled run. Every step passed, including the new funding step.
- First download: real Hyperliquid funding for BTC, ETH, SOL, BNB, XRP and ADA (back to mid-2023, about 1,100-1,290 days each). The other 14 coins follow over the next few runs.
- The 10 %-a-year guess holds up: across these 6 coins longs really paid +10.2 % a year on average. BTC and ETH paid more over the whole history (+14 %) but less in the last 365 days (about +6 %). So the cautious guess is close, and the published results stand.
- Lighter's funding only loosely follows Hyperliquid's day by day (correlation 0.16 to 0.72 over the 21 days both have), so funding signals from one exchange may not carry to the other. To keep in mind when testing funding ideas, since the live bot trades on Lighter.
- Sizing was checked yesterday morning and no new candle has arrived since. Nothing changed in the bot. Next: 3:07 AM check (regime).

## 2026-12-18 3:07 AM IST: check cycle (regime), no new rule
- No new candle since the 7:07 PM regime check (Dec 17 closes at 05:30 IST), so the regime is unchanged: BTC 36.5 % below its 200-day average, volatility at the 98th percentile, no coin above its 50-day average. Books and live 2.1 in cash.
- Funding download: the 21:14 UTC scheduled run passed and added 6 more coins, so 12 of 20 now have real funding history. The rest should come with the next two runs.
- Nothing changed in the bot. Next: 5:07 AM check (paper-book health).

## 2026-12-18 5:07 AM IST: check cycle (paper-book health), no new rule
- Books unchanged since the 9:07 PM check (the Dec 17 candle closes at 05:30 IST and the paper run is due at 05:45 IST): both champions $1,000.00 in cash, challenger $999.97 holding TRX.
- GitHub: all research runs since then passed (latest 23:03 UTC). Funding history now covers 18 of 20 coins; the last 2 come with the next run.
- Nothing changed in the bot. The 7:07 AM check covers the Dec 17 candle (data quality).

## 2026-12-18 7:07 AM IST: check cycle (data quality on the 2026-12-17 candle), no new rule
- Daily paper run: 2026-12-18 01:00 UTC (45 minutes late, normal). Success, Lighter prices for all 18 coins.
- 2026-12-17 candle: no missing prices, a broad up day (half the coins +3.7 % or more; from -1.2 % NEAR to +8.3 % FIL). Clean.
- Champions: both $1,000.00 in cash. Correct: still no coin at a 20-day high; nearest are XLM 4.4 % and AAVE 5.5 % below. BTC $44,814, 25.3 % under its 20-day high.
- Challenger mb_ensemble_10_20_50: $999.88 (TRX lost $0.09 before it was dropped). It now holds AVAX, LTC, DOT, UNI and FIL, 8.4 % of the account in total. Checked by hand: those 5 are exactly the coins at a 10-day high, none at a 20- or 50-day high, so this is correct by its rule.
- Funding history: 18 of 20 coins (the 23:03 UTC run did not add the last 2 yet).
- Nothing changed in the bot. Next: 9:07 AM sizing check, then the 11 AM rule round.

## 2026-12-18 9:07 AM IST: check cycle (sizing refresh with the 2026-12-17 candle), no new rule
- Re-ran the sizing study (1,227 days to 2026-12-17). Unchanged: at the 10 % target a typical year is +15.0 %, a bad year (1 in 20) -3.9 %, no chance of a 20 % or 30 % drop.
- Correction to yesterday's entry: I quoted the chance of a 20 % drop as if it were a 30 % drop. Right figures at 15 %: +22.7 % typical, -6.0 % bad year, 0.3 % chance of a 20 % drop, 0.0 % of a 30 % drop. With half the edge: 9.2 % chance of a 20 % drop, 0.1 % of a 30 % drop. So 15 % is inside the 5 % safety line even with half the edge; 20 % is borderline (2.9 % with half the edge).
- That does not change the plan: the paper books stay at 10 % until forward paper days back up the edge, as agreed. Moreira & Muir (2017) style volatility-managed sizing is on the paper list for a rule round.
- Funding history: all 20 coins now downloaded.
- Updated results/research/sizing.md. Nothing changed in the bot. Next: 11 AM rule round.

## 2026-12-18 11:07 AM IST: rule cycle, re-runs of the 2 funding ideas with real funding (no new rule)
- With real Hyperliquid funding now stored (24,291 coin-days, from June 2023), I re-ran the two funding ideas exactly as registered (own commit c3c067e first, as mb_funding_filter_real and mb_funding_rise_real). Their signals read real funding; profit and loss still charge the cautious 10 %/year guess. No new rule this round, so the re-runs get a fair slot.
- mb_funding_filter_real (skip coins paying over 30 %/year funding; Schmeling, Schrimpf & Todorov 2023): Sharpe 1.12 vs 1.30; older days 1.38 vs 1.62; last 365 days 0.86 vs 0.86. Total +54.9 % vs +70.2 %, worst drop -8.0 % vs -8.0 %. p = 0.91. NO EDGE.
- mb_funding_rise_real (skip breakouts while funding is rising above its own 30-day level): Sharpe 0.89 vs 1.30; last 365 days 0.14 vs 0.86. Total +23.5 % vs +70.2 %. p = 0.97. NO EDGE.
- Finding: in our data, high or rising funding on a breakout is not a warning sign. Breakouts are often the moves where longs pay more, and skipping them throws away good trades. The crypto carry paper's result (high funding, weaker returns) is about holding coins in general, not about breakout days, so it does not carry over to this rule.
- 39 registered, 38 really tested (the first mb_funding_rise run did not count), none passed. Challengers unchanged. Self-tests passed.
- Next: 1 PM rule round, a new paper-sourced rule.

## 2026-12-18 1:07 PM IST: rule cycle, 1 new idea (mb_volmanaged), from Moreira & Muir (2017)
- Pre-registered first (own commit ebb6727, before any result): the breakout book scaled by how calm the coin market is (its 365-day variance over its last 21-day variance, between 1/3x and 3x), with the engine's usual volatility target on top. Challenges max_breakout. Source: Moreira & Muir (2017) Volatility-Managed Portfolios, Journal of Finance; Barroso & Santa-Clara (2015) Momentum has its moments, JFE.
- Result (1,227 days to 2026-12-17): Sharpe 1.11 vs 1.30; older days 1.26 vs 1.62; last 365 days 0.82 vs 0.86. Total +48.9 % vs +70.2 %, worst drop -8.6 % vs -8.0 %. p = 0.95. NO EDGE.
- Finding: the champion already sizes by volatility (each coin by its own, the whole book by its own recent swings), and on top of that it goes to cash when trends stop. Adding a market-calm scale cut size in the jumpy weeks when breakouts paid best. The paper's gain is real for books that are always invested; this book is not, so it gains nothing. It also answers the 10 % vs 15 % question only in one way: bigger size in calm times did not help.
- 40 registered, 39 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 3 PM rule round.

## 2026-12-18 3:07 PM IST: rule cycle, 1 new idea (ts_ewmac_8_32), from CFM (2014) and Man AHL (2015)
- Pre-registered first (own commit 23afe2f, before any result): hold a coin while its 8-day exponential average is above its 32-day one, the crossover signal most trend funds use, sized and sliced exactly like tsmom_28_5. Challenges tsmom_28_5. Sources: Lemperiere, Deremble, Seager, Potters & Bouchaud (2014) Two centuries of trend following, Journal of Investment Strategies (CFM); Baz, Granger, Harvey, Le Roux & Rattray (2015) Dissecting Investment Strategies in the Cross Section and Time Series (Man/AHL).
- Result (1,227 days to 2026-12-17): Sharpe 0.95 vs 0.87; older days 1.28 vs 1.30; last 365 days 0.15 vs -0.20. Total +38.5 % vs +34.3 %, worst drop -14.5 % vs -13.8 %. Double costs 0.91, one day late 0.98. p = 0.32. NO EDGE.
- Finding: the crossover is a little better than the plain 28-day return, almost all of it in the last year, where it turned to cash sooner in the fall. It is no better on older days, and the gap is well within luck. Both are still below the champion max_breakout (Sharpe 1.30), so even a pass would not have changed the live book.
- 41 registered, 40 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 5 PM rule round.

## 2026-12-18 5:07 PM IST: rule cycle, 1 new idea (mb_mkt_mom_7), from Liu & Tsyvinski (2021)
- Pre-registered first (own commit 0464b71, before any result): the breakout book, held only while the equal-weight 20-coin market went up over the last 7 days. Challenges max_breakout. Sources: Liu & Tsyvinski (2021) Risks and Returns of Cryptocurrency, Review of Financial Studies; Liu, Tsyvinski & Wu (2022) Common Risk Factors in Cryptocurrency, Journal of Finance.
- Result (1,227 days to 2026-12-17): Sharpe 1.21 vs 1.30; older days 1.54 vs 1.62; last 365 days 0.74 vs 0.86. Total +53.6 % vs +70.2 %, worst drop -9.5 % vs -8.0 %. Double costs 1.10, one day late 0.75. p = 0.97. NO EDGE.
- Finding: the market switch is worse on every stretch. A coin at its 20-day high already means its own trend is up, so the switch mostly removed good breakouts in the first days after a market dip. Third time this week a market-level filter on top of the breakout has cost money (BTC 100/200-day filters, calm-market sizing, now market momentum).
- 42 registered, 41 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: weekend check cycles (regime first), no new rules until Monday 11 AM. Weekly review runs Sunday.

## 2026-12-18 7:00 PM IST: leverage check (user asked: "Yes, test 2x and 3x")
- New analysis script cloud/leverage_mc.py, report cloud/results/research/leverage_15usd.md. Analysis only: 2.2's live settings unchanged.
- BTC-only champion on $15, Lighter's real BTC rules (smallest order $10, maintenance margin 1.2 %), 30 % total stop checked once a day.
- History (Aug 2023 to Dec 17 2026): current $10 order +11.1 %/yr, worst drop -8.0 %; 2x +33.9 %/yr, -27.8 %; 3x +46.9 %/yr, -38.7 %.
- One-year Monte Carlo, chance of hitting the 30 % stop: current 0.0 %, 2x 5.3 %, 3x 17.7 %. With half the edge: 0.0 %, 15.5 %, 35.2 %. Losing everything: 0 % in all (liquidation needs a one-day fall of 49 % at 2x, 33 % at 3x; worst in this history -21.1 %).

## 2026-12-18 7:07 PM IST: check cycle (regime), no new rules
- Data to Dec 17 close. BTC $44,828: 35.2 % below its 200-day average, 25.3 % below its 20-day high. 30-day volatility 81.7 % a year, 99th percentile of this history.
- 0 of 20 coins above their 50-day average, 0 at a 20-day high. The coin market rose 1.2 % over the last 7 days, a small bounce inside the fall.
- Champions in cash, as their rules say. Live 2.2 dry run also in cash. Challenger mb_ensemble_10_20_50 still holds its small 10-day-high positions.
- Nothing to change. Next: paper-book health check.

## 2026-12-18 9:07 PM IST: check cycle (paper-book health), no new rules
- Daily paper run for Dec 17 ran at 01:00 UTC on Lighter prices (18 coins), self-tests passed.
- Both champions $1,000.00 in cash (BTC -5.8 % over the same 4 days). Challenger mb_ensemble_10_20_50 $999.88, holding small AVAX, LTC, DOT, UNI and FIL positions (0.08x in total).
- Every research run today passed. The 2.2 live runner's first scheduled run is 00:20 UTC tonight (dry run, no key set).
- Nothing to change. Next: data-quality check.

## 2026-12-18 11:07 PM IST: check cycle (data quality), no new rules
- Research prices to Dec 17 close, 20 coins: no missing values in the last 30 days, no date gaps.
- Three days where a coin's low sat 0.01 % above the previous close (BNB Dec 12, ETC Dec 13, BCH Dec 17): small gap-ups, real, not errors.
- Biggest one-day move in 30 days: DOT -20.6 % on Dec 4, which also shows in Lighter's prices (the Dec 17 Hyperliquid vs Lighter check found DOT within 1.2 %).
- Real funding store current to Dec 17 for all 20 coins.
- Nothing to change. Next (weekend, checks only): sizing, then regime. Weekly review runs Sunday.

## 2026-12-19 1:07 AM IST: check cycle (sizing), no new rules
- No new closed day since the Dec 17 sizing refresh (Dec 18 closes at 5:30 AM IST), so re-running sizing_mc.py would give the same numbers: at 10 % volatility a typical year +15.0 %, a bad year -3.9 %.
- Today's leverage check (leverage_15usd.md) covers the live $15 bot: current size 0.0 % chance of the 30 % stop in a year, 2x 5.3 %, 3x 17.7 %. Live 2.2 settings unchanged.
- Nothing to change. Next: regime check after the Dec 18 close.

## 2026-12-19 3:07 AM IST: check cycle (public-repo safety), no new rules
- Dec 18 has not closed yet (5:30 AM IST), so a regime or data check would repeat the 7 PM and 11 PM ones. Checked the public repo instead.
- No .env, key, certificate or credential file is tracked. No private-key value, no 64-character hex string and no wallet address appears in any tracked file. .env.example has only blank values.
- The 2.2 live workflow still has read-only repo access, runs only from the schedule or the Run button on the default branch, and has no key set (dry run).
- Nothing to change. Next: regime check after the Dec 18 close.

## 2026-12-19 5:07 AM IST: check cycle (research record), no new rules
- Dec 18 closes at 5:30 AM IST, so no new price day yet. Checked the research record instead.
- All 42 registered ideas have a result row in log.csv, no name is used twice, and every one has a written hypothesis. 41 count as really tested (mb_funding_rise ran on guessed funding and was redone as mb_funding_rise_real). None passed.
- The 14 ideas from Dec 14-15 have no "source" field because it was added later; every paper-sourced idea since Dec 18 cites its paper. mb_funding_filter_real points to the idea it re-runs.
- Nothing to change. Next: regime check on the Dec 18 close.

## 2026-12-19 7:07 AM IST: check cycle (regime and first scheduled 2.2 run), no new rules
- Daily paper run for Dec 18 ran at 00:59 UTC on Lighter prices: both champions $1,000.00 in cash; challenger mb_ensemble_10_20_50 $1,003.66 (+0.37 %).
- First scheduled 2.2 live runner run (planned 00:20 UTC, GitHub started it at 01:16 UTC): self-tests passed (36 + 23), dry run, Dec 18 signal says nothing to hold, would send nothing. The 02:20 UTC backup run will do the same.
- Regime: the research prices still end at Dec 17 until the next research run loads Dec 18 (BTC 35.2 % below its 200-day average, volatility at the 99th percentile, 0 of 20 coins above their 50-day average). Lighter's Dec 18 close also gave no breakout.
- GitHub started the scheduled run 56 minutes late. That is fine for a once-a-day rule, and the backup run covers a skipped start.
- Nothing to change. Next: sizing check, then regime again with Dec 18 research prices.

## 2026-12-19 9:07 AM IST: check cycle (sizing), no new rules
- The 02:20 UTC backup 2.2 dry run also passed (started 02:57 UTC), nothing sent.
- Re-ran sizing_mc.py: same numbers (10 % volatility: typical year +15.0 %, bad year -3.9 %; 15 %: +22.7 %, -6.0 %). The research prices still end Dec 17, because the research workflow runs Monday to Friday only; it loads the weekend days on Monday. Paper books and the live runner read Lighter directly and are current.
- Nothing to change. Next: regime check.

## 2026-12-19 11:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM (Dec 19 closes at 5:30 AM IST tomorrow), so regime, data and sizing would repeat. Checked the last runs instead: none failed. Books and the 2.2 dry run unchanged, in cash.
- Next: regime check on the Dec 19 close.

## 2026-12-19 1:07 PM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close.

## 2026-12-19 3:07 PM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close.

## 2026-12-19 5:07 PM IST: check cycle (run health), no new rules
- 2.2.1 (2x size) dry run on GitHub passed at 10:43 UTC: a new position today would be 0.00063 BTC = $29.61, clears Lighter's $10 minimum; signal off, nothing sent. Last runs: 0 failed.
- No new closed day yet. Nothing to change. Next: regime check on the Dec 19 close.

## 2026-12-19 7:07 PM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close.

## 2026-12-19 9:07 PM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close; weekly review runs Sunday.

## 2026-12-19 11:07 PM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close; weekly review runs Sunday.

## 2026-12-20 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 19 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close; weekly review runs Sunday.

## 2026-12-20 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 19 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close; weekly review runs Sunday.

## 2026-12-20 5:07 AM IST: check cycle (run health), no new rules
- Dec 19 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: regime check on the Dec 19 close; weekly review runs Sunday.

## 2026-12-20 7:08 AM IST: check cycle (regime, paper books, weekly review), no new rules
- Daily paper run for Dec 19 (00:58 UTC, Lighter prices, self-tests passed). The coin market bounced: BTC since Dec 14 now -1.1 % (was -5.8 % on Dec 17).
- champion/max_breakout $1,000.00, still in cash (no coin at its 20-day high). champion/tsmom_28_5 $1,000.20, its first position: LTC 0.8 % of the account. Challenger mb_ensemble_10_20_50 $1,006.60 (+0.66 %), now 10 coins at their 10-day highs, 0.23x in total.
- Weekly review (00:58 UTC): the challenger is ahead by 0.66 % after 4 forward days, WAIT (needs 28+ days). No champion change.
- 2.2.1 scheduled dry run (01:13 UTC): Dec 19 signal says nothing to hold; a new position would be 0.00063 BTC = $29.60. Nothing sent.
- Nothing to change. Next: check rounds; new rules resume Monday 11 AM IST.

## 2026-12-20 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the 02:20 UTC backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-20 11:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-20 1:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-20 2:00 PM IST: user idea test, confidence-scaled leverage (user: "Yes, test it")
- Plan written and committed first (43b7915, strategies/confidence_test_plan.md). Script cloud/confidence_test.py, report results/research/confidence_test.md.
- Every breakout trade since Aug 2023 scored 0-5: RSI above 50, above the 200-day average, also at a 50-day high, volume above its 20-day average, funding below its 30-day median.
- All 20 coins, 1,289 trades: score 4-5 averaged +0.97 % (36 % won), score 0-2 +1.33 % (38 % won). Link between score and result -0.07, luck p = 0.99. High scores did slightly WORSE.
- BTC only, 82 trades: score 4-5 +1.52 %, score 0-2 -0.07 %, but the link is +0.01, p = 0.46: no better than luck, and only 17 low-score trades.
- RSI above 50 is true in 1,281 of 1,289 breakouts, so it adds nothing; the 200-day average and the 50-day high overlap (0.42).
- NO EDGE. Step 2 (2x/3x/4x by score) not run, as the plan says. Live 2.2.1 unchanged (2x, dry run).

## 2026-12-20 2:20 PM IST: user idea test, adding to winners (user: "Test adding to winners")
- Plan committed first (460605c, strategies/pyramid_test_plan.md). Two versions only, luck bar p < 0.025.
- Part A, all 20 coins (research.py, 1,227 days): mb_pyramid_5 Sharpe 1.17 vs 1.30, p 0.61; mb_pyramid_10 Sharpe 1.23 vs 1.30, p 0.76. Both worse on older and recent days. NO EDGE.
- Part B, live BTC bot on $15 (pyramid_mc.py, pyramid_15usd.md): plain 2x +27.3 %/yr, worst drop -15.9 %, Sharpe 1.16; add at +5 % up to 4x +29.1 %/yr, -18.7 %, 1.14; add at +10 % +26.6 %/yr, -16.1 %, 1.12. Chance of the 30 % stop in a year 5.2 % / 5.8 % / 5.2 % (half edge 14.9 / 15.9 / 15.1 %).
- Finding: breakout trends often reverse soon after they are 5-10 % up, so the adds are bought near the top. A little more money, a little more risk, lower Sharpe.
- Note: plain 2x here sizes on at most $15, as the live bot does, so its history (+27.3 %/yr, -15.9 %) is lower than the Dec 18 leverage test (+33.9 %/yr, -27.8 %), which let the size grow with the account. The stop chance is the same (5.2-5.3 %).
- 44 registered, 43 really tested, none passed. Live 2.2.1 unchanged (2x, dry run).

## 2026-12-20 3:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Today's two user-idea tests (confidence-scaled leverage, adding to winners) are logged above: both NO EDGE. Nothing to change. New rule rounds resume Monday 11 AM IST.

## 2026-12-20 4:20 PM IST: user-asked tests, three ways to more profit at a ~5 % stop chance ("Test all three")
- Plan committed first (d6b464e, strategies/three_tests_plan.md). Script three_tests.py, report three_tests_15usd.md.
- 1. Hourly stop check: stop chance at 2x rises from 5.2 % to 8.2 % (it also sells on intraday dips that recover). No room for more size. Free on GitHub for a public repo, but scheduled runs start late at busy times.
- 2. 10/20/50-day blend on BTC at 2x: +26.6 %/yr vs +27.3 %, worst drop -12.0 % vs -15.9 %, stop chance 2.5 % vs 5.2 %, Sharpe 1.17 vs 1.16, luck p 0.62. NO EDGE for more profit; it is a lower-risk version at the same return.
- 3. BTC + ETH, half each: stop chance 11.5 % at 2x, no size fits the ~5 % bar. NO EDGE.
- Live 2.2.1 unchanged (BTC, 2x, daily stop check, dry run).

## 2026-12-20 5:08 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. New rule rounds resume Monday 11 AM IST.

## 2026-12-20 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. New rule rounds resume Monday 11 AM IST.

## 2026-12-20 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. New rule rounds resume Monday 11 AM IST.

## 2026-12-20 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. New rule rounds resume Monday 11 AM IST.

## 2026-12-21 1:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM Dec 20; last runs: 0 failed. Research prices still end Dec 17 only because the research workflow runs Monday to Friday; Monday's first run loads Dec 18-20. Nothing to change.

## 2026-12-21 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet; last runs: 0 failed. Nothing to change.

## 2026-12-21 5:07 AM IST: check cycle (run health), no new rules
- Dec 20 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: regime and paper books after the close.

## 2026-12-21 7:07 AM IST: check cycle (paper books, Dec 20 close), no new rules
- Daily paper run for Dec 20 ran at 01:32 UTC (GitHub started it 77 minutes late), Lighter prices, self-tests passed. BTC since Dec 14: -2.4 %.
- champion/max_breakout $1,000.00, in cash. champion/tsmom_28_5 $1,000.09, holding LTC 1.3 %. Challenger mb_ensemble_10_20_50 $1,002.78 (+0.28 %, was +0.66 %), back in cash after the bounce faded.
- The 2.2.1 dry run for today has not started yet (GitHub is running late this morning); the 02:20 UTC backup covers it.
- Nothing to change. 11 AM IST: first weekday rule round of the week.

## 2026-12-21 9:07 AM IST: check cycle (data and runs), no new rules
- Monday's research runs (01:58 and 03:24 UTC) loaded the weekend: research prices now run to Dec 20, 20 coins, all runs passed.
- Both 2.2.1 dry runs today passed (01:44 and 03:07 UTC): Dec 20 signal says nothing to hold, nothing sent.
- Nothing to change. 11 AM IST: rule round.

## 2026-12-21 11:08 AM IST: rule cycle, 1 new idea (mb_no_spike_25), from Jegadeesh (1990) and Lehmann (1990)
- Pre-registered first (own commit 083d29c, before any result): the breakout book, skipping a day when the coin jumped more than 2.5 times its usual daily move (30 days before), buying the next day if still at its high. Challenges max_breakout. Sources: Jegadeesh (1990) Journal of Finance; Lehmann (1990) Quarterly Journal of Economics (short-term reversal).
- Result (data to 2026-12-20): Sharpe 1.18 vs 1.29; older days 1.47 vs 1.61; last 365 days 0.60 vs 0.86. Total +49.1 % vs +70.2 %, worst drop -9.8 % vs -8.0 %. p = 0.93. NO EDGE.
- Finding: 445 of 2,918 breakout days were spike days, and skipping them cost money: in crypto a big up day often starts the trend rather than ending it. Short-term reversal from stocks does not carry over to these breakouts.
- 45 registered, 44 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 1 PM rule round.

## 2026-12-21 1:08 PM IST: rule cycle, 1 new idea (mb_band_1), from Brock, Lakonishok & LeBaron (1992)
- Pre-registered first (own commit b743eae, before any result): the breakout book, but only on days the close beats the previous 19 closes' high by at least 1 %. Challenges max_breakout. Source: Brock, Lakonishok & LeBaron (1992) Simple Technical Trading Rules, Journal of Finance (1 % band).
- Result (data to 2026-12-20): Sharpe 1.30 vs 1.29; older days 1.50 vs 1.61; last 365 days 1.06 vs 0.86. Total +70.0 % vs +70.2 %, worst drop -4.8 % vs -8.0 %. Double costs 1.18, one day late 0.51. p = 0.51. NO EDGE (worse on older days, gap could be luck).
- Finding: the band kept 2,044 of 2,918 breakout days and made the same money with a worst drop about 40 % smaller. It isn't a pass, so nothing changes, but it is the second lower-risk near-miss (with the 10/20/50 blend). If either keeps the same return with less risk on new days, it would let the live bot hold its 5 % stop chance at a little more size. Watch only; no extra variants, so the luck bar isn't spent.
- 46 registered, 45 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead for the new rule).
- Next: 3 PM rule round.

## 2026-12-21 3:07 PM IST: rule cycle, 1 new idea (ts_mop_365_21), from Moskowitz, Ooi & Pedersen (2012)
- Pre-registered first (own commit 0e84ddd, before any result): hold a coin while its 365-day return is positive, re-checked every 21 days in slices, sized by 1/volatility. Challenges tsmom_28_5. Source: Moskowitz, Ooi & Pedersen (2012) Time Series Momentum, Journal of Financial Economics (AQR).
- Result (1,230 days to 2026-12-20): Sharpe 0.13 vs 0.87; older days 0.81 vs 1.31; last 365 days -1.47 vs -0.22. Total +2.6 % vs +34.3 %, worst drop -19.6 % vs -13.8 %. p = 0.95. NO EDGE.
- Finding: the 12-month look-back that works across futures is far too slow for crypto. It stayed in coins long after they turned, which is why the last year lost. This matches Liu & Tsyvinski: crypto momentum lives at 1 to 4 weeks. No longer horizons are worth trying.
- 47 registered, 46 really tested, none passed. Challengers unchanged. Self-tests passed.
- Next: 5 PM rule round.

## 2026-12-21 5:07 PM IST: rule cycle, 1 new idea (mb_small_tilt), from Liu, Tsyvinski & Wu (2022)
- Pre-registered first (own commit 259bc15, before any result): the breakout book with more weight on less-traded coins (rank by 30-day dollar volume, as a stand-in for size). Challenges max_breakout. Sources: Liu, Tsyvinski & Wu (2022) Common Risk Factors in Cryptocurrency, Journal of Finance; Banz (1981) Journal of Financial Economics.
- Result (data to 2026-12-20): Sharpe 1.17 vs 1.29; older days 1.53 vs 1.61; last 365 days 0.66 vs 0.86. Total +66.3 % vs +70.2 %, worst drop -7.0 % vs -8.0 %. p = 0.63. NO EDGE.
- Finding: among 20 large coins there is no size effect to catch; tilting toward the thinner ones lost a little, as the liquid-only rule's failure suggested it might.
- 48 registered, 47 really tested, none passed. Challengers unchanged. Self-tests passed.
- Next: check rounds until Tuesday 11 AM IST.

## 2026-12-21 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. Next rule round: Tuesday 11 AM IST.

## 2026-12-21 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. Next rule round: Tuesday 11 AM IST.

## 2026-12-21 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. Next rule round: Tuesday 11 AM IST.

## 2026-12-22 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 21 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change. Next rule round: Tuesday 11 AM IST.

## 2026-12-22 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 21 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-22 5:07 AM IST: check cycle (run health), no new rules
- Dec 21 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-22 7:07 AM IST: check cycle (paper books, Dec 21 close), no new rules
- Daily paper run for Dec 21 (01:03 UTC) and the 2.2.1 dry run (01:21 UTC) both passed. BTC since Dec 14: -5.4 %.
- champion/max_breakout $1,000.00 in cash. champion/tsmom_28_5 $999.61 (-0.04 %), holding LTC 1.8 %. Challenger mb_ensemble_10_20_50 $1,002.66 (+0.27 %), in cash.
- Nothing to change. 11 AM IST: rule round.

## 2026-12-22 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change. 11 AM IST: rule round.

## 2026-12-22 11:07 AM IST: rule cycle, 1 new idea (mb_trail_3), from Kaminski & Lo (2014)
- Pre-registered first (own commit 881dc42, before any result): buy at the 20-day high, then stay in until the close falls 3 daily moves below the highest close since entry (trailing stop). Challenges max_breakout. Sources: Kaminski & Lo (2014) When do stop-loss rules stop losses?, Journal of Financial Markets; Han, Zhou & Zhu (2016) working paper.
- Result (data to 2026-12-21): Sharpe 0.61 vs 1.29; older days 0.76 vs 1.61; last 365 days 0.27 vs 0.87. Total +22.5 % vs +70.2 %, worst drop -15.6 % vs -8.0 %. p = 0.97. NO EDGE.
- Finding: holding longer is clearly worse. The champion's quick exit (out the first day off the high) is a big part of its edge: crypto breakouts that stall tend to fade, and the extra days held mostly gave money back. Together with the Turtle exit (Dec 15) and holding 7 days (Dec 17), three slower exits have now lost. No more exit-delay variants.
- 49 registered, 48 really tested, none passed. Challengers unchanged. Self-tests passed (including no-lookahead).
- Next: 1 PM rule round.

## 2026-12-22 1:07 PM IST: rule round, no new rule on purpose
- A rule round allows at most one new rule; it isn't a quota. The ideas left that come from a good paper are close copies of ones already tested (market filters, slower exits, cross-sectional ranking, longer horizons all lost), and adding near-copies only raises the chance that one passes by luck. So this round adds none.
- Check instead: last runs 0 failed; paper books unchanged since 7 AM (no new closed day).
- 49 registered, 48 really tested, none passed. Next: 3 PM rule round, only if a clearly different idea is ready.

## 2026-12-22 3:07 PM IST: rule round, no new rule on purpose
- The one clearly different idea left is funding carry (Koijen, Moskowitz, Pedersen & Vrugt 2018, Carry, JFE; Schmeling, Schrimpf & Todorov 2023, Crypto carry, BIS): hold coins whose funding is negative, so shorts pay you. Real funding was negative on 5,668 of 24,371 coin-days. But the test's profit and loss still charges guessed funding wherever Lighter's own funding is missing, so a carry rule would be scored on made-up payments. Testing it fairly needs the profit and loss to use the real funding history first, which changes every past result, so it is a separate, checked change, not a rule round.
- Last runs: 0 failed. Nothing else to change.
- Next: 5 PM rule round.

## 2026-12-22 5:07 PM IST: rule round, no new rule; funding check instead
- No new rule (same reason as 1 and 3 PM). Used the round to check how much the guessed funding changes the champions, with Hyperliquid's real funding history (from June 2023) put into the profit and loss where it exists:
  - max_breakout: Sharpe 1.29 with guessed funding, 1.23 with real; total +70.2 % vs +65.4 %.
  - tsmom_28_5: Sharpe 0.86 vs 0.82; total +34.2 % vs +32.0 %.
- Finding: funding is higher than average on the days coins sit at their highs (longs are crowded then), so the guess flattered the breakout book a little. It is still the best book, and the gap is small. The scoring is not changed yet: switching every test to real funding is a separate step that re-scores all 49 ideas, so it will be done in a check round with the old results kept beside the new.
- Next: check rounds until Wednesday 11 AM IST.

## 2026-12-22 7:07 PM IST: check cycle (method change), tests now charge real funding
- research.py now charges Lighter's funding where known, else Hyperliquid's real funding history (from June 2023), else the 10 %/yr guess. Before today it was Lighter's or the guess. Set by DOOM_FUNDING_IN_PNL (default "real"); paper books and the live runner are not affected (they read Lighter's funding directly).
- Re-scored all 48 testable ideas both ways (retest_real_funding.py, results/research/retest_real_funding.md). Champions: max_breakout Sharpe 1.29 to 1.23, tsmom_28_5 0.86 to 0.82. Not one verdict changed. Old log.csv rows are kept as they were; new tests from today use real funding.
- This makes a fair funding-carry test possible in a rule round.
- Self-tests passed. Next: check rounds until Wednesday 11 AM IST.

## 2026-12-22 9:07 PM IST: check cycle (run health after the funding change), no new rules
- The first scheduled research run after the switch to real funding passed on GitHub. Last runs: 0 failed. Nothing to change.

## 2026-12-22 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change. Next rule round: Wednesday 11 AM IST (funding carry).

## 2026-12-23 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 22 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-23 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 22 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-23 5:07 AM IST: check cycle (run health), no new rules
- Dec 22 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-23 7:07 AM IST: check cycle (paper books, Dec 22 close), no new rules
- Daily paper run for Dec 22 (01:06 UTC) and the 2.2.1 dry run (01:23 UTC) passed. BTC since Dec 14: +1.0 %, a bounce.
- champion/max_breakout opened its first position since the paper start: TRX 2.8 % of the account (TRX closed at its 20-day high). Still $1,000.00.
- champion/tsmom_28_5 $999.95, holding LTC 2.4 %. Challenger mb_ensemble_10_20_50 $1,002.66, back in five coins at their 10-day highs (TRX, BNB, SOL, BTC, DOGE).
- BTC is at its 10-day high but not its 20-day high, so the live BTC bot (20-day rule) still holds nothing.
- Nothing to change. 11 AM IST: rule round (funding carry).

## 2026-12-23 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change. 11 AM IST: rule round (funding carry).

## 2026-12-23 11:07 AM IST: rule cycle, 1 new idea (carry_neg_7), from Koijen et al. (2018) and Schmeling, Schrimpf & Todorov (2023)
- Pre-registered first (own commit a46145b, before any result): hold coins whose 7-day average real funding is below zero (shorts pay longs), sized by 1/volatility. Challenges tsmom_28_5. Scored with real funding in the profit and loss (since Dec 22). Sources: Koijen, Moskowitz, Pedersen & Vrugt (2018) Carry, Journal of Financial Economics (AQR); Schmeling, Schrimpf & Todorov (2023) Crypto Carry, BIS Working Paper.
- Result (data to 2026-12-22): Sharpe 0.44 vs 0.82; older days 1.18 vs 1.18; last 365 days -0.99 vs -0.07. Total +14.3 % vs +32.0 %, worst drop -16.3 % vs -13.0 %. p = 0.74. NO EDGE.
- Finding: negative funding mostly shows up in coins that keep falling. The shorts are usually right, and the price losses are far bigger than the funding paid. It worked in the older, rising market and lost badly in the last year.
- Fix: the pre-registration commit had a self-test failure (the new rule needed real funding, which the synthetic self-test panel lacks). The rule now falls back to the panel's funding, as the other funding rules do. The test result above used real funding and is unchanged. Self-tests pass again.
- 50 registered, 49 really tested, none passed. Challengers unchanged.
- Next: 1 PM rule round only if a clearly new idea is ready.

## 2026-12-23 1:07 PM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea is left after carry; the rest are near-copies of rules that lost. Last runs: 0 failed; self-tests exit code 0 (0 = passed). Nothing to change.

## 2026-12-23 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-23 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Thursday 11 AM IST.

## 2026-12-23 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-23 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-23 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-24 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 23 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-24 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 23 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-24 5:07 AM IST: check cycle (run health), no new rules
- Dec 23 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-24 7:07 AM IST: check cycle (paper books, Dec 23 close), no new rules
- Daily paper run for Dec 23 (01:03 UTC) and the 2.2.1 dry run (01:21 UTC) passed. BTC since Dec 14: -1.1 %.
- champion/max_breakout $1,000.06 (its first gain, from TRX, still held at 2.8 %). champion/tsmom_28_5 $999.82, holding LTC 2.0 %. Challenger mb_ensemble_10_20_50 $1,001.51 (+0.15 %), now only TRX.
- The live BTC bot still holds nothing (BTC not at its 20-day high).
- Nothing to change. Next rule round: 11 AM IST today.

## 2026-12-24 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-24 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea is ready (the remaining ones copy rules that lost). Last runs: 0 failed. Nothing to change. 50 registered, 49 really tested, none passed.

## 2026-12-24 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-24 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-24 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Friday 11 AM IST.

## 2026-12-24 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-24 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-24 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-25 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 24 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-25 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 24 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-25 5:07 AM IST: check cycle (run health), no new rules
- Dec 24 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-25 7:07 AM IST: check cycle (paper books, Dec 24 close), no new rules
- Daily paper run for Dec 24 (01:05 UTC) and the 2.2.1 dry run (01:22 UTC) passed. BTC since Dec 14: +3.4 %, the market is turning up.
- champion/max_breakout $1,000.23, now TRX, LINK and BNB at their 20-day highs. champion/tsmom_28_5 $999.96, LTC. Challenger mb_ensemble_10_20_50 $1,001.70 in six coins, including BTC at its 10-day high.
- The live BTC bot (20-day rule) still holds nothing.
- Nothing to change. Next rule round: 11 AM IST today.

## 2026-12-25 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-25 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea is ready. Last runs: 0 failed. Nothing to change. 50 registered, 49 really tested, none passed.

## 2026-12-25 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-25 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-25 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Weekend check rounds next; weekly review runs Sunday.

## 2026-12-25 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-25 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-25 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 25 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-26 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 25 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-26 5:07 AM IST: check cycle (run health), no new rules
- Dec 25 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-26 7:07 AM IST: check cycle (paper books, Dec 25 close), no new rules
- Daily paper run for Dec 25 (01:02 UTC) and the 2.2.1 dry run (01:18 UTC) passed. BTC since Dec 14: +4.9 %.
- champion/max_breakout $1,000.44 in five coins at their 20-day highs (TRX, LINK, XRP, ETH, BNB). champion/tsmom_28_5 $999.82 (LTC, AAVE). Challenger mb_ensemble_10_20_50 $1,002.35, same coins and more.
- BTC is still below its 20-day high, so the live BTC bot holds nothing.
- Nothing to change. Weekend: check rounds; weekly review Sunday.

## 2026-12-26 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-26 11:07 AM IST: check cycle (run health), no new rules
- Weekend: checks only. No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 1:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 3:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 5:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-26 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 26 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change. Weekly review runs with tomorrow morning's paper run.

## 2026-12-27 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 26 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-27 5:07 AM IST: check cycle (run health), no new rules
- Dec 26 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books and weekly review after the close.

## 2026-12-27 7:07 AM IST: check cycle (paper books, Dec 26 close, weekly review), no new rules
- Daily paper run for Dec 26 (01:02 UTC) and the 2.2.1 dry run (01:18 UTC) passed. BTC since Dec 14: +3.7 %.
- The Dec 26 pullback ended the breakouts: champion/max_breakout back in cash at $999.10 (-0.09 %, its five trades gave back their small gains). champion/tsmom_28_5 $999.78 (AAVE, LTC). Challenger mb_ensemble_10_20_50 $999.97, in cash.
- Weekly review: the challenger is ahead by 0.09 % after 11 forward days, p = 0.45, WAIT (needs 28+ days). No champion change.
- This week's research: 6 new paper-sourced rules tested (no_spike, band, 12-month momentum, size tilt, trailing stop, carry), none passed; tests now use real funding. 50 registered, 49 really tested, none passed.
- Nothing to change. Rule rounds resume Monday 11 AM IST.

## 2026-12-27 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-27 11:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 1:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 3:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 5:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-27 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-28 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 27 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change. Rule rounds resume today at 11 AM IST.

## 2026-12-28 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 27 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-28 5:07 AM IST: check cycle (run health), no new rules
- Dec 27 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-28 7:07 AM IST: check cycle (paper books, Dec 27 close), no new rules
- Daily paper run for Dec 27 (01:11 UTC) and the 2.2.1 dry run (01:27 UTC) passed. BTC since Dec 14: +3.6 %.
- champion/max_breakout $999.01 (TRX 4.1 %). champion/tsmom_28_5 $999.64 (AAVE). Challenger mb_ensemble_10_20_50 $999.84 (TRX).
- The live BTC bot holds nothing (BTC not at its 20-day high).
- Nothing to change. 11 AM IST: rule round.

## 2026-12-28 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run and Monday's first research runs): 0 failed. Nothing to change.

## 2026-12-28 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea is ready; the rest copy rules that lost. Last runs: 0 failed. Nothing to change. 50 registered, 49 really tested, none passed.

## 2026-12-28 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-28 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-28 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Tuesday 11 AM IST.

## 2026-12-28 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-28 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-28 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-29 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 28 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-29 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 28 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-29 5:07 AM IST: check cycle (run health), no new rules
- Dec 28 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-29 7:07 AM IST: check cycle, no new rules
- The Dec 28 daily paper run and live dry run have not started yet (GitHub is late again; the 01:00 UTC slot often slips). Overnight research runs: 0 failed.
- Books still as of Dec 27: max_breakout $999.01, tsmom_28_5 $999.64, challenger $999.84. Recheck at 9 AM IST.

## 2026-12-29 9:07 AM IST: check cycle (paper books, Dec 28 close), no new rules
- The Dec 28 daily paper run started late (01:52 UTC) and passed; the 2.2.1 dry run (02:03 UTC) passed. Last 8 runs: 0 failed. BTC since Dec 14: +3.0 %.
- champion/max_breakout $998.70 (AAVE, UNI). champion/tsmom_28_5 $1,000.15 (AAVE). Challenger mb_ensemble_10_20_50 $999.52 (AAVE, UNI).
- The live BTC bot holds nothing; a 2x order would be 0.00061 BTC = $29.82, above Lighter's $10 minimum.
- Nothing to change. 11 AM IST: rule round.

## 2026-12-29 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea; the rest copy rules that lost. Last runs: 0 failed. Nothing to change.

## 2026-12-29 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-29 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-29 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Wednesday 11 AM IST.

## 2026-12-29 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 9 AM; last runs: 0 failed. Nothing to change.

## 2026-12-29 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 9 AM; last runs: 0 failed. Nothing to change.

## 2026-12-29 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 9 AM; last runs: 0 failed. Nothing to change.

## 2026-12-30 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 29 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-30 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 29 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-30 5:07 AM IST: check cycle (run health), no new rules
- Dec 29 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-30 7:07 AM IST: check cycle (paper books, Dec 29 close), no new rules
- Daily paper run for Dec 29 (01:02 UTC) and the 2.2.1 dry run (01:19 UTC) passed; last 6 runs: 0 failed. BTC since Dec 14: +1.0 %.
- champion/max_breakout $994.86 (back in cash after AAVE and UNI fell). champion/tsmom_28_5 $998.64 (AAVE). Challenger mb_ensemble_10_20_50 $995.53 (cash).
- The live BTC bot holds nothing. Small losses, within normal range. Nothing to change. 11 AM IST: rule round.

## 2026-12-30 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2026-12-30 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea; the rest copy rules that lost. Last runs: 0 failed. Nothing to change.

## 2026-12-30 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-30 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-30 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Thursday 11 AM IST.

## 2026-12-30 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-30 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-30 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-31 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 30 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-31 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 30 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2026-12-31 5:07 AM IST: check cycle (run health), no new rules
- Dec 30 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books after the close.

## 2026-12-31 7:07 AM IST: check cycle (paper books, Dec 30 close), no new rules
- Daily paper run for Dec 30 (00:59 UTC) and the 2.2.1 dry run (01:16 UTC) passed; last 6 runs: 0 failed. BTC since Dec 14: +5.1 %.
- BTC closed at its 20-day high on Dec 30. First pretend BTC buy for the live bot: would send market BTC +0.00058 (= $29.88, 2x on $15). Dry run only, nothing sent.
- champion/max_breakout $994.79 (TRX, ETH, BTC, UNI). champion/tsmom_28_5 $1,000.23 (AAVE, UNI). Challenger mb_ensemble_10_20_50 $995.47 (TRX, ETH, BTC, UNI, NEAR).
- Nothing to change. 11 AM IST: rule round.

## 2026-12-31 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run, same pretend BTC buy): 0 failed. Nothing to change.

## 2026-12-31 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea; the rest copy rules that lost. Last runs: 0 failed. Nothing to change.

## 2026-12-31 12:55 PM IST: you chose "Keep practicing"
- The live BTC bot 2.2.1 stays in dry run; no key step needed now.
- New: cloud/live_practice.py rebuilds the bot's pretend BTC trades from Lighter's daily closes (each dry run starts fresh, so it keeps no memory) and compares each with plain $15 of BTC over the same days. It runs in the daily paper run and writes cloud/results/live_practice.md for the daily report. Self-test passes.
- Today: trade 1 opened at the Dec 30 close (49,978.6), still open. Since Dec 18, holding $15 of BTC would be $16.40; the pretend account is $15.00.

## 2026-12-31 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. The practice ledger first runs in tomorrow's daily paper run.

## 2026-12-31 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2026-12-31 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Next rule round: Friday Jan 1, 11 AM IST.

## 2026-12-31 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-31 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2026-12-31 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2027-01-01 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 31 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2027-01-01 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Dec 31 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2027-01-01 5:07 AM IST: check cycle (run health), no new rules
- Dec 31 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books and the first practice ledger after the close.

## 2027-01-01 7:07 AM IST: check cycle (paper books, Dec 31 close), no new rules
- Daily paper run for Dec 31 (01:09 UTC) and the 2.2.1 dry run (01:25 UTC) passed. The practice ledger ran for the first time in the daily run and worked.
- Practice trade 1 (BTC, Dec 30 close 49,978.6) closed at the Dec 31 close (49,360.4): BTC -1.24 %, pretend bot -$0.37 against -$0.19 for plain $15 of BTC. Pretend account $14.63; holding $15 of BTC since Dec 18 would be $16.19.
- champion/max_breakout $993.57 (ETH). champion/tsmom_28_5 $999.56 (AAVE, TRX, UNI). Challenger mb_ensemble_10_20_50 $993.92 (ETH).
- Nothing to change. 11 AM IST: rule round.

## 2027-01-01 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2027-01-01 11:07 AM IST: rule round, no new rule on purpose
- No clearly new, paper-backed idea; the rest copy rules that lost. Last runs: 0 failed. Nothing to change.

## 2027-01-01 1:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2027-01-01 3:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change.

## 2027-01-01 5:07 PM IST: rule round, no new rule on purpose
- No clearly new idea; last runs: 0 failed. Nothing to change. Weekend next: checks only until Monday Jan 4, 11 AM IST.

## 2027-01-01 7:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2027-01-01 9:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2027-01-01 11:07 PM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs: 0 failed. Nothing to change.

## 2027-01-02 1:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Jan 1 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2027-01-02 3:07 AM IST: check cycle (run health), no new rules
- No new closed day yet (Jan 1 closes at 5:30 AM IST); last runs: 0 failed. Nothing to change.

## 2027-01-02 5:07 AM IST: check cycle (run health), no new rules
- Jan 1 closes at 5:30 AM IST; last runs: 0 failed. Nothing to change. Next: paper books and practice ledger after the close.

## 2027-01-02 7:07 AM IST: check cycle (paper books, Jan 1 close), no new rules
- Daily paper run for Jan 1 (01:00 UTC) and the 2.2.1 dry run (01:16 UTC) passed. BTC fell 4.1 % on Jan 1; since Dec 14: -0.5 %.
- Practice ledger: no new BTC trade (the live bot sat in cash through the drop). Pretend account $14.63; holding $15 of BTC since Dec 18 would now be $15.53.
- champion/max_breakout $992.07 (NEAR). champion/tsmom_28_5 $998.49 (its 5-day rebalance spread it across 14 coins, small sizes). Challenger mb_ensemble_10_20_50 $992.45.
- Nothing to change.

## 2027-01-02 9:07 AM IST: check cycle (run health), no new rules
- No new closed day since 7 AM; last runs (including the backup 2.2.1 dry run): 0 failed. Nothing to change.

## 2027-01-02 11:07 AM IST: check cycle (weekend, run health), no new rules
- Saturday: no rule round. Last runs: 0 failed. Nothing to change.

## 2027-01-02 1:07 PM IST: check cycle (weekend, run health), no new rules
- Last runs: 0 failed. Nothing to change.

## 2027-01-02 3:07 PM IST: check cycle (weekend, run health), no new rules
- Last runs: 0 failed. Nothing to change.

## 2027-01-02 5:07 PM IST: check cycle (weekend, run health), no new rules
- Last runs: 0 failed. Nothing to change.

## 2027-01-02 7:07 PM IST: check cycle (weekend, run health), no new rules
- Last runs: 0 failed. Nothing to change.

## 2027-01-02 9:07 PM IST: check cycle (weekend, run health), no new rules
- Last runs: 0 failed. Nothing to change.
