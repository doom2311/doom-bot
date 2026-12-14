# Doom Bot 1.9 research notes

Written on 13 Dec 2026, 12:20 to 16:30 UTC (17:50 to 22:00 IST).
The hypotheses in section 4 were written down **before** any of them was
run on real or fake data. Their settings come from the sources and cannot be
changed after the results come in. That is the main protection against
fooling ourselves.

## 1. The short version

- 293 distinct sources were read: papers (arXiv, SSRN, BIS, NBER, JFQA, JFE),
  books and book summaries (Turtle rules, Carver, Clenow, Kaminski and Lo),
  practitioner research (K33, CF Benchmarks, Man Group, AQR, XBTO, Artemis),
  blogs, Quantpedia, and GitHub strategy collections.
- One family of ideas has strong, independent, after-cost evidence that
  kept working after it was published: **slow, long-biased trend following
  across many coins, sized by volatility, with a slow trailing exit**. Our own
  1.8 lead, max_breakout (buy at a new high), is a simple member of this
  family.
- Almost everything else either failed honest out-of-sample tests in other
  people's research, was only ever shown before costs, decayed after it was
  published, or needs data or a venue we don't have. The mean-reversion
  classics (RSI dip buys, Bollinger fades, "buy the liquidation flush") fail
  on crypto after costs in every independent test found.
- So 1.9 does not add 15 new families like 1.8. It tests 9 pre-registered
  hypotheses, about 11 settings in total, mostly around trend, and adds two
  new honesty checks (PBO and the Deflated Sharpe Ratio).
- Added later in the session, at your request (none of them adds a tested
  setting, so the luck bar does not move):
  - a **profit ladder**: the same edges at bigger sizes, with the drop each
    size costs, and the largest size that stays safe if the edge is only
    half as good as the backtest;
  - an **order-book recorder** for Crypto.com's BTC, ETH and SOL perpetuals,
    with a paper-only filter, because free order-book history doesn't exist;
  - **CoinGecko coin ranks**, so the paper tests drop coins that fall out of
    the top 100. CoinMarketCap token unlocks were left out (section 5).
- Expect a hard holdout year. Trend funds in crypto were whipsawed through
  2025 (Bloomberg, Feb 2026) and the big trend index had its worst 12 months
  since 2000 to April 2025 (Man Group). If H1 loses in our holdout
  (Dec 2025 to Nov 2026), that can be the strategy's normal bad stretch, but
  the gate still says no, and we do not trade it.
- The holdout year is a deep bear market. Bitcoin peaked near $126,000 on
  6 Oct 2025 and was down about 46% for 2026 by 8 Dec, with a rally in
  August and September and falls of 23% in November and about 28% in early
  December (Crypto Briefing, 8 Dec 2026; Coin Edition, 9 Dec 2026, citing
  CoinGlass). What to expect, written before the run: long-only trend books
  (H1, H3, H5, max_breakout) should spend most of the year in cash and lose
  a little in the August rally that reversed; the long/short books (H2 and
  H7, Carver's blend, which also shorts) should do best if trends held;
  anything that buys dips should do badly. Section 4c tests this on fake
  data.
  A long-only pass in this year would be a strong sign; a small long-only
  loss is not proof the idea is dead.
  What real funds did in this stretch: XBTO's crypto trend fund made 13.3%
  in the month to late February 2026, mostly from switching to shorts in the
  last week of January, after a choppy 2025 (Bloomberg, 27 Feb 2026).
  Through May 2026, quant directional crypto funds were down 6.4% for the
  year and market-neutral funds up only 2.2%, with managers moving away from
  funding and basis trades (The Block, citing Crypto Insights Group). So a
  professional trend book made money in sharp falls and gave some back in
  between; expect the same shape here.
  A yardstick for 'good': the BarclayHedge Cryptocurrency Traders Index
  (100+ crypto hedge funds, after fees) was up 9% to the end of September
  2026 while bitcoin fell 12%, and since mid-2018 it made about 22% a year
  against bitcoin's 30% (BIT on Target, 30 Oct 2026). So whole teams of
  professionals earn roughly 15-25% a year in crypto with large drops along
  the way. A 20%-volatility book with a real Sharpe of 0.8 would expect
  about 16% a year before luck; that is the honest ceiling to plan around,
  not 1% a day.
  A second yardstick sits on Lighter itself: its market-making pool (LLP)
  made about 49% in the year to March 2026 with a worst drop of about -9%,
  but only about 6% a year in its last 3 months as more money crowded in,
  and it lost 5.35% in one day on 11 Oct 2025 (tradingstrategy.ai; Chaos
  Labs). It is not cash: deposits need LIT staked at 1 LIT per 10 USDC,
  so you also carry LIT's price. It shows that even Lighter's house edge
  shrinks as money arrives. This is information, not a suggestion to
  deposit.
- One habit costs as much as a weak strategy: switching. Ilmanen (AQR,
  "Investing Amid Low Expected Returns", 2022) puts trend at the top of the
  long-run style list (Sharpe 0.89 from 1926 to 2020, before costs and fees)
  and still warns that chasing whichever strategy did well lately "would
  likely turn out worse than sticking with one mediocre strategy", because
  every real edge has painful years and needs decades to tell from luck.
  Doom Bot has tried a new family in nearly every version since 1.0. If 1.9
  finds a pass, the plan is to keep it on paper through its bad months, not
  replace it the first time it lags. Professionals live this too: the SG
  Trend Index of big trend funds lost 10.5 % in the first half of 2025,
  wiping out all of 2024, then was up 10 % for 2026 by April and 24 % over
  12 months. Anyone who quit in mid-2025 missed the recovery.
- Two things can make real results worse than any 1.9 backtest, and each
  now has its own optional check: on Lighter, longs probably pay 4-7 % a
  year more funding than the Binance history we test on
  (`funding_gap_1_9.py`, section 6), and the 20 test coins are all still
  alive, so no backtest held a coin that went to zero
  (`survivor_check_1_9.py`). Both rules are written into 4b before your
  run.

## 2. The experienced trader's filter

Every idea had to answer four questions:

1. **Who pays?** A profit is someone else's loss or a fee for a service. If
   nobody can be named, the backtest is probably noise.
2. **Does it survive our costs on a small Lighter account?** Spread,
   slippage, funding, the 300 ms taker delay, and per-coin leverage limits.
3. **Did it still work after it was published?** Published edges lose about
   half their Sharpe out of sample on average (Vine 2026, "anomaly zoo";
   McLean and Pontiff for stocks). Our 12-month holdout (Dec 2025 to Nov 2026)
   is after most sources were written.
4. **Is it simple enough to trust?** Fewer settings means less room to
   overfit (AutoQuant, arXiv 2512.22476: tuned settings had a 59 % chance of
   being overfit and lost to buy-and-hold after the bitcoin ETFs).

## 3. The shortlist, and why a pro would take each trade

### 3a. Trend ensemble across coins (KEEP, strongest evidence)

- **Main source:** Zarattini, Pagani and Barbon, "Catching Crypto Trends: A
  Tactical Approach for Bitcoin and Altcoins", Swiss Finance Institute
  RP 25-80, SSRN 5209907 (Apr 2025, revised Oct 2025). Survivorship-free data
  2015 to Mar 2025, top 20 liquid coins, costs 10 to 50 bp tested. Net Sharpe
  above 1.5, alpha 10.8 % a year over bitcoin (abstract; rules from the CXO
  Advisory summary).
- **Support:** AUT/ACFR paper (2013 to 2023, 15 bp costs): long-only
  28-day trend Sharpe 1.51 net against 0.85 for holding the market; short
  side mostly loses. AdaptiveTrend (arXiv 2602.11708): trailing stop helps
  (Sharpe 1.83 with it, 1.68 without). Liu and Tsyvinski (NBER w24877):
  1 to 4-week bitcoin momentum. Vine 2026: 30-day momentum still net Sharpe
  0.53 over 2023 to 2026. Kumar and Jenefer: trend did not die after the
  ETFs. Our 1.8: ts_momentum holdout Sharpe 1.58, max_breakout 0.88.
- **Who pays:** crypto has no valuation anchor, so prices move on stories
  that spread slowly. Late buyers chase, and leveraged perps add forced
  buying and selling (liquidations) that push prices further the same way.
  Traders who sell near old highs (anchoring, the disposition effect) slow
  the move at first. A trend follower is paid by late chasers, forced
  liquidations and early sellers.
- **Why a pro would take it:** it has worked across asset classes for a
  century (Hurst, Ooi and Pedersen, AQR), it is simple, it trades rarely
  (costs stay small), and it loses small and wins big, which is the shape
  that survives leverage. A pro knows it bleeds in sideways markets (2025
  was hard for crypto trend funds) and sizes it so the bleeding is
  survivable.
- **Weak points:** long-only pays funding (about 11 % a year on Lighter while
  in a position, see section 6). Choppy years lose. Shorts help only in sharp
  crashes (XBTO's Jan 2026 gain came from shorts).

### 3b. max_breakout, our 1.8 lead (KEEP, follow-up only)

- **Sources:** Quantpedia "Trend-following and Mean-reversion in Bitcoin"
  (MAX rule held up after 2022); 52-week-high research in stocks
  (Alquraishi and Kartsaklas; George and Hwang 2004): buying near the high
  beats plain momentum and does not reverse later.
- **Who pays:** the same as 3a, plus anchoring: people sell near an old
  high, so a new high is under-priced at first.
- **Why a pro would take it:** our own test passed every check except the
  worst drop (-40 % at a 20 % volatility target). A pro would not throw away
  a Sharpe-1.05 idea over a drawdown that comes from the size of the bet. They
  would cut the size and check that the edge stays. That is a sizing
  question, not a new idea, so 1.9 tests it at 10 % and 15 % volatility
  targets (counted in the luck bar anyway).

### 3c. Carver-style blend of trend speeds (KEEP as one test)

- **Sources:** Robert Carver, "Systematic Trading" and "Leveraged Trading",
  and Carver's blog (qoppac): blend several moving-average speeds, cap the
  forecast, buffer trades. Goulding, Harvey and Mazzoleni (JFE 2023): mixing
  fast and slow trend beats either. Baltas and Kosowski: smoother signals
  cut turnover 66 % at the same Sharpe. Carver's own one-rule starter system
  had a Sharpe of only 0.24, so the blend matters.
- **Who pays:** same as trend.
- **Why a pro would take it:** this is what real CTAs run. It is long and
  short, so it is a fair test of whether shorts add anything on crypto.

### 3d. Open interest plus funding "aggressor" signal (KEEP as a long shot)

- **Source:** K33 Research (2023): when open interest rises while the
  futures premium rises, bitcoin rose 0.65 % the next day on average; when
  open interest rises while the premium falls, it fell 0.54 %. CF Benchmarks
  says the same thing in words.
- **Who pays:** the side that is being forced to add or close positions late.
- **Why a pro might take it, and why it is a long shot:** it is
  practitioner work with no costs and no out-of-sample test. We only have
  open interest for BTC, ETH and SOL since late 2021. One setting, no
  tuning, so it costs almost nothing in the luck bar.

### 3e. Ideas a pro would NOT take (DROPPED), with the evidence

| Idea | Why it was dropped |
|---|---|
| RSI / dip buying / Bollinger fades / "multiple days down" | tessen's out-of-sample grading of 13 classics on 6 years of crypto with fees: every mean-reversion rule lost (RSI mean reversion -19.8 bp a trade, dip buyer -28.3 bp). Crypto majors trend (Hurst 0.52 to 0.53); stock indexes mean-revert (0.43), so stock dip rules don't transfer |
| 1-day and intraday reversal (buy the coins that fell most in the last hours) | profits only in small illiquid coins (Kakushadze and Yu; CERGE WP730); our 1.8 test Sharpe -1.61. Faster versions look great before costs and die at a few basis points: a GitHub 4-hour reversal book went from Sharpe 3.6 at 20 bp a trade to 0.16 at 40 bp; Wu and Pinsky's best BTC session rule was only 5 % ahead of buy and hold at 2 bp and lost in its holdout. Lighter's 1.5 to 8 bp per side leaves nothing; 1.3's 1-minute trading lost the same way |
| "Buy the liquidation flush" | K33: after the biggest liquidation days, bitcoin's next month averaged +0.78 % against +5.9 % normally, median -1.1 %; our 1.8 flush test 0.06 |
| Funding carry (short expensive funding) | worked until about 2024 (BTC carry Sharpe 6.45 over 2020-25 before costs, 4.06 from 2024), negative in 2025 to 2026 (arXiv 2510.14435; Vine 2026). Neither paper proves why; crowding by basis funds is a common guess, not a finding; our 1.8 carry holdout -0.12. The safer version, cash-and-carry (own the coin, short the perp, collect funding), needs spot: Lighter's spot market lists only ETH and its own LIT token, with ETH spot trading about $141,000 a day (CoinGecko, Dec 2026), so it is not a real option yet |
| Funding as a price predictor | pre-registered test on 30 perps: no predictive power (rank IC -0.005, Vine 2026); our 1.8 funding_extreme -0.30 |
| Cross-sectional momentum (rank coins against each other) | gross Sharpe about 0.8 in the best papers, weak after costs, and our 1.8 holdout was -0.67 |
| Hour-of-day, weekday, night window, overnight | published before costs; our 1.8 tests -4.37, 0.18, -0.75, 0.05; Wu and Pinsky 2026 found session effects vanish after a proper multiple-test correction. The best-known rule (long BTC 22:00 to 00:00 UTC, Padysak and Vojtko, published Feb 2022, Sharpe 1.58 before costs) already "struggled in 2022 and 2023" by its authors' own update, and a 2026 rerun failed a shuffle test. Lighter's zero fee is its best case, so the optional `hour_check_1_9.py` tests that one fixed rule only on the years after its paper (pass rule written before the run; 22:00 must also rank top 3 of 24 hours) |
| Intraday and fast trading (15 min, order flow, quarter-hour effects) | edges of 0.5 to 1.3 bp a trade against costs of 5 bp or more; our 1.3 fast trading lost |
| Market making | makers are picked off by faster traders even at the best fee tier (arXiv 2502.18625); our bot is slow |
| Perp vs spot arbitrage, cash and carry, cross-exchange funding | needs a spot leg or a second exchange; the cross-exchange study lost money (Sharpe -7.4) |
| Pairs trading | our 1.8 test -0.25; GitHub carry and pairs repos show no out-of-sample test |
| Machine learning / deep learning price models, meta-labeling, reinforcement learning | reviews find they don't beat simple baselines out of sample (arXiv 2606.00071); Kronos stays optional. The newest RL study on crypto perps (Warsaw, Oct 2026) beat only its own baseline, not significantly (p about 0.06), ignoring funding; an LSTM regime forecast feeding an RL agent (Härdle and others, 2025) added nothing out of sample |
| Fear and Greed, volatility risk premium, ETF flows, CME gaps | no tested edge (ETF flows follow price; CME gap claims are anecdotes) |
| On-chain valuation (MVRV, SOPR, exchange flows) and Google search interest | a 2026 doctoral thesis testing 141 predictors found MVRV useless even in-sample (R² under 0.71 %); only 4 of 141 beat a random walk out of sample, and the most reliable was an aggregate of trend signals, which is what 3a already trades. A student study of about 30 on-chain indicators averaged Sharpe -0.32 out of sample before costs, with MVRV at -1.17; its few winners are what 60 tries produce by chance. Good on-chain history is also paid (CryptoQuant, Glassnode). Search interest follows volatility more than it leads price |
| Token unlocks | real effect (Keyrock: about 90 % of large unlocks are negative) but no free history to test; kept only as a manual rule: avoid new longs in a coin with a large team or investor unlock in the next 30 days |
| Low-volatility coins | two papers find opposite results, both driven by thousands of tiny coins |
| Equity-curve or loss-streak de-leveraging | opinion pieces only, no data |
| Halving cycles | only 3 cycles, too few to test |

## 4. Pre-registered hypotheses (settings fixed before testing)

All are daily, use the same 20 Binance coins as 1.8 (cut to Lighter's list
when it can be read), the same costs (and 2x costs), funding charged, the
same walk-forward and the same untouched 12-month holdout. Each has exactly
the settings listed: there is nothing to tune.

| # | Name in code | Rule | Settings |
|---|---|---|---|
| H1 | `trend_ensemble` | Zarattini rules: for each coin and each lookback L in 5, 10, 20, 30, 60, 90, 150, 250, 360 days, enter long when the close is above the highest close of the previous L days; exit when the close falls below a trailing stop that starts at the midpoint of the highest and lowest close of the last L days and only moves up. Each open position is sized 25 % / (yearly volatility of the last 90 days), capped at 2x. A coin's weight is the average over the 9 lookbacks, and the book is the average over all listed coins. No extra book-level volatility target (the paper's own sizing) | 1 |
| H2 | `trend_ensemble_ls` | H1 plus the mirror short: short below the lowest close of L days, trailing stop at the midpoint that only moves down | 1 |
| H3 | `trend_ensemble_regime` | H1, but new and open longs only while BTC closes above its 200-day average (otherwise flat). Sources: Galvani 2024 (momentum works only in up markets), regime-filter practice, AdaptiveTrend's bear-market Sharpe -0.31 | 1 |
| H4 | `max_breakout_size` | max_breakout with its 1.8 rules and walk-forward picks, run at a 10 % and a 15 % volatility target instead of 20 % (plus 20 % again as the reference) | 3 |
| H5 | `tsmom_28_5` | Per-coin version of the AUT paper's idea (not the paper's exact rule, see H5b): long a coin when its 28-day return is positive, re-check every 5 days, size each by 1 / 30-day volatility, long-only; book at a 20 % volatility target | 1 |
| H5b | `tsmom_index_28_5` | The AUT paper's own rule (AUT/ACFR working paper, row 82): one market index of all coins, each weighted by its 30-day average dollar volume (stand-in for market cap, which we don't have). Long the whole index when its 28-day return is in the top third of all its past 28-day returns (at least a year of history), re-check every 5 days, otherwise cash. 20 % volatility target. Added at 20:00 IST on Dec 13, after reading the paper itself showed H5 was not its rule; still fixed before any real result. The paper's data ended in Aug 2023, so all later data is unseen by its authors | 1 |
| H6 | `oi_aggressor` | K33 rule on BTC, ETH, SOL: if open interest rose yesterday and funding rose, long for one day; if open interest rose and funding fell, short; otherwise flat. 20 % volatility target | 1 |
| H7 | `carver_ewmac` | Carver: EWMAC 8/32, 16/64, 32/128, 64/256 on each coin, scaled by price volatility, Carver's published forecast scalars 5.3, 3.75, 2.65, 1.87, averaged, times 1.1, capped at +-20; position = forecast / 10 / volatility; long and short; a trade only when the position moves more than 10 % of its average size; 20 % volatility target | 1 |
| H8 | `combo_book` | One equal-risk book of every 1.9 pass, max_breakout at the size H4 picks, and the two old champions (mix_funding and smc_trendline), rescaled to 20 % volatility; then Monte Carlo sizing | 1 |

Total new settings: 11. Luck bar: 928 from earlier versions + 11 = 939.

**Pass bar (unchanged):** Sharpe 0.8 or more out of sample, still positive at
2x costs, more than half of the 90-day parts up, worst drop under 30 %,
never wiped out, and a positive holdout. On top of that, 1.9 reports:

- **Deflated Sharpe Ratio** (Bailey and López de Prado 2014): the chance
  that the Sharpe beats the best of 939 pure-luck tries, allowing for skew
  and fat tails. 0.95 or more is strong. The "pure luck" spread is what
  noise alone gives (1 / number of days), the same idea as the luck bar.
  (Using the spread of all 1.8/1.9 results instead was tried on fake data
  and let one very bad family, like reversal, raise the bar so far that
  even a planted Sharpe of 6 scored 0. That measures our bad ideas, not luck.)
- **Robustness, not a pick:** tsmom_28_5 is also run on each of the 5
  possible check days. The source paper found the check day alone moved
  Sharpe from 1.09 to 1.40, so a real edge should look similar on all five.
  Decided now, before any real result: if tsmom_28_5 passes, its paper
  test holds the average of all five check days (five slices, one checked
  each day) instead of picking the best day. Newfound and Quantpedia
  ("The Tranching Dilemma") show the luck of the check day shrinks about
  as 1/slices at the same average return; with no Lighter fee the extra
  small trades cost only the spread.
- **gate_check_1_9.py** (optional): runs the same tests and gate on hundreds
  of fake markets with no edge, a weak edge and a clear edge, to measure how
  often the gate raises a false alarm and how often it finds a real edge.
  Result here (100 fake markets per level, 1.9 tests):

  | Fake market | Any test passed | Long/short trend | Carver | Long-only trend | tsmom 28/5 | Regime | max_breakout |
  |---|---|---|---|---|---|---|---|
  | No edge | 5% | 1% | 2% | 3% | 3% | 0% | 0% |
  | Weak edge | 86% | 49% | 76% | 22% | 19% | 4% | 3% |
  | Real edge | 98% | 91% | 95% | 41% | 34% | 6% | 7% |
  | Clear edge | 100% | 100% | 100% | 88% | 76% | 25% | 57% |

  What this means for your run. A false alarm (some test passing on pure
  noise) happened in 5 of 100 markets, so one pass on its own is not proof;
  that is why the luck bar, DSR and PBO sit on top. The long/short books find
  a real trend edge almost every time, so if they fail on real data, a trend
  edge in these coins is probably small. The regime book and max_breakout
  rarely pass even when an edge is planted (they sit in cash a lot), so a
  fail for those two says little either way.
- **PBO** (Bailey, Borwein, López de Prado and Zhu 2017): split the history
  before the holdout into 16 blocks, try every half/half split (12,870), pick
  the best setting on one half, and see where it ranks on the other. PBO is
  the share of splits where the winner lands in the bottom half. Under 0.2
  is good; 0.5 means picking the winner is a coin flip.
- **Second engine** (Yin et al., arXiv 2603.20319, 2026: five popular
  backtest engines gave different answers once costs were on, and hid 7
  bugs, one of which charged 1/100 of the stated cost): every passing test
  is recomputed by a plain day-by-day dollar account (positions drift with
  price, costs on dollars actually traded) and the two Sharpe numbers are
  printed side by side. On fake data they agree to 0.01. Never used to pick.
- **Holes in the downloaded history** (found by a fake-data test, not a
  paper). One missing day used to blank every long average for months: a
  200-day average needs 200 days with no hole, so after one hole the BTC
  trend filter read 'not up' for 200 days and the regime test (H3) barely
  traded (Sharpe 0.54 against 1.87 on the same fake market with no holes).
  The move across the hole was also lost. Now holes of up to 3 days carry
  the last price forward, so the move lands on the day trading resumes
  (H3 back to 2.00); longer holes stay empty and research_1_9 prints the
  coin, the day and the file to delete and re-download. A coin that stops
  trading is never carried forward.

**What would change my mind:** if H1 fails the holdout, published trend
following is not working on our coins in 2026 and I will say so plainly,
not look for a variant that passes.

## 4b. What we do after your run (decided now, before any real result)

Writing this down before the results exist stops us from moving the goal
posts afterwards.

| What research_1_9.py shows | What happens |
|---|---|
| A test passes the gate, its Sharpe is above the luck bar, DSR is 0.95 or more and PBO is under 0.5 | It goes into the 1.9 paper test (forward_1_9.py does this by itself). Real money only after at least 3 months of paper results that look like the backtest, and only on your yes. "Look like the backtest" has a number now: the paper card shows the range 90 % of results should land in (after 3 months at Sharpe 0.8 and 20 % volatility: -12 % to +20 %). Below it means check for a bug or a broken edge; inside it, even at a loss, is normal. 3 months can catch a broken bot but cannot prove an edge: that takes years. |
| A test passes the gate but sits inside the luck bar, or DSR is under 0.95 | Paper test only, marked "could be luck". No real money from this version. |
| Only max_breakout passes, and only at 10% size | Paper test at half size, as planned. Its -40% drop at full size means full size is off the table. |
| tsmom_28_5 or tsmom_index_28_5 passes, but with the check moved to another of the 5 days (the robustness block) its Sharpe drops below 0.8 | Treated as timing luck: paper test only, marked "depends on the check day". The paper test already holds all 5 days as 5 slices (tranching), so it never bets on one weekday. |
| A test fails ONLY on the worst-drop check (Sharpe, costs, 90-day parts and holdout all fine); research_1_9.py marks it "only the drop" | Read as too big, not as no edge: forward_1_9.py paper-tests it at half its size, like max_breakout (no real money from 1.9; the luck bar and DSR rows above still apply). Reason: on fake data with a real Sharpe 0.8 edge and fat tails, a 6-year run at 20 % volatility breaks -30 % in 43 % of runs (median worst drop -29 %); at 10 % volatility, in 2 % (median -15 %). A drop limit at 20 % size mostly measures size. |
| A test passes with Binance funding but fails once `funding_gap_1_9.py` adds Lighter's real funding gap | Paper test only, marked "depends on cheap funding". No real money from it on Lighter. A test that passes only with the gap (short books earn it) is not counted as a pass. |
| A test passes on today's 20 coins but falls under Sharpe 0.8 once `survivor_check_1_9.py` adds big coins that later died (LUNA, FTT, SRM and others) | Paper test only, marked "could be survivor luck". A test that passes only with the dead coins is not counted as a pass. |
| A test passes but, rerun by `delay_check_1_9.py` with every trade made one day late, loses more than half its Sharpe or its holdout turns negative | Paper test only, marked "depends on same-day trading". A slow trend edge should hardly notice one day; if it does, the profit sits in the first day after the signal, the part most likely to be a data quirk. |
| PBO over all settings is 0.5 or more | Every pass is treated as luck, whatever its Sharpe. |
| Nothing passes | No new strategy in 1.9. The 1.7 paper tests (mix_funding, trendline) keep running. We do not loosen the gate and we do not retune on the last 12 months. |

`verdict_1_9.py` applies this table to your saved results and prints one
final answer per test, so nobody has to apply it by hand (the dashboard
shows the same). "Above the luck bar" means above its high end.

How often would something pass by luck? Checked on 200 fake markets with no
edge at all (14 coins, 6 years, same tests and settings): at least one of the
6 tests passed the gate and the holdout in 8.5 % of markets (tsmom_28_5 alone
6 %, trend_ensemble 4 %, the long/short ensemble never). Rerun with H5b added and 400 more fake markets (600 in all, 7 tests): at least one test passed in 9.3 % of markets (plus or minus about 2.3 %); a pass with Sharpe 1.13+ in 3.5 %, 1.33+ in 1.5 %, 1.45+ in 0.7 %. Each test alone: tsmom_28_5 5.7 %, H5b 2.8 %, trend_ensemble 2.5 %, carver 1.8 %, max_breakout 1.3 %, the regime version 1.2 %, the long/short ensemble 0.5 %. H5b's Sharpe on pure noise swings widely (spread about 0.56, highest 1.6), because it is one bet on one index that is in the market about a third of the time. A pass above the low
end of the luck bar (Sharpe 1.13) happened in 5.5 %, above the high end (1.33)
in 2 %. So a single pass from your run is real evidence only if it also
clears the luck bar and DSR, and even then about 1 in 20 to 1 in 50 such
passes is luck. That is one more reason a pass goes to paper first.

And the other way round: how often does a real edge get through? On 40 fake
markets each with a small planted trend (the trend tests' median Sharpe came
out 0.1 to 0.7), each test passed 2 % to 30 % of the time and at least one
passed in 52 %. With a stronger trend (median Sharpe 0.7 to 2.5), each
passed 22 % to 98 % and at least one passed every time. So if nothing passes
in your run, that does not prove there is no edge; it says any edge in these
coins is probably under Sharpe 0.7, too small to bet real money on.

H5b was checked the same way afterwards (40 fake markets per trend size): with
a small trend its median Sharpe was 0.92 but it passed only 18 % of the time
(the per-coin H5: 1.02 and 55 %); with a strong trend 2.04 and 48 % (H5: 2.83
and 100 %). A long-or-cash bet on one index is in cash most of the time, so
some 90-day parts are flat (flat does not count as up) and a holdout year
spent mostly in cash has a Sharpe near 0, which fails "positive holdout".
Expect that in your run: the real holdout is the 2026 crash, when H5b should
sit in cash. We keep the bar as it is; H5b failing that way means "not
proven", not "broken".

A last, bigger check of all 7 tests (80 fake markets per trend size, share
of markets where each test passed the full gate):

| Planted trend | Long-only trend | Long/short trend | Regime | tsmom 28/5 | H5b | Carver | max_breakout | Any |
|---|---|---|---|---|---|---|---|---|
| Weak (momentum 0.2) | 14% | 49% | 2% | 14% | 6% | 75% | 4% | 82% |
| Medium (0.4) | 89% | 100% | 21% | 79% | 19% | 100% | 61% | 100% |
| Strong (0.6) | 99% | 100% | 44% | 99% | 34% | 100% | 99% | 100% |

So Carver and the long/short book are the sharpest detectors of a trend edge;
the regime book and H5b miss it most of the time because they sit in cash.

Three more rules:
- Paper months check the plumbing and your nerves, not the edge. The error
  on a measured yearly Sharpe is about 1 / square root of the years
  measured (Lo 2002): after 3 months that is about plus or minus 2, so a
  Sharpe 1 strategy and a Sharpe 0 one look alike. Paper time shows that
  the bot runs every day on fresh data, that positions are big enough to
  place on Lighter, and how a losing stretch feels. The evidence for the
  edge itself still comes from the 6-year research and the holdout.
- The last 12 months (the holdout) are used once, in your run. After that
  they are no longer unseen. Any 2.0 idea is judged on new paper-test
  months from December 2026 on, not on the same holdout.
- 2.0 ideas that were found after the 1.9 tests were fixed (adaptive ATR
  trailing-stop trend, arXiv 2602.11708; the CTREND factor, JFQA 2024;
  sizing on downside volatility, Wang and Yan 2021; market making with
  order-book data, which needs tick history we don't have)
  stay parked until 2.0, so they don't sneak into this luck bar.

## 4c. Bear-year stress test (fake data, run before your real run)

`bear_stress_1_9.py` takes fake markets (14 coins, 4 years, 3 random seeds)
and plants a 2026-shaped last year on every coin: -50% over 7 months, +35%
over 2 months, -45% over 3 months. With each coin's own noise, the coins
fell 67% to 78% on average in that year. Results for that last year, each
test at its own size:

| Test | Long/short? | Year, no edge | Year, trend edge | Year, trend edge + squeezes | Worst drop (no edge / squeezes) | Days in the market |
|---|---|---|---|---|---|---|
| trend_ensemble (H1) | long only | -5.7% | +2.4% | +1.9% | -7.8% / -5.1% | 40-69% |
| trend_ensemble_regime (H3) | long only | -2.2% | -0.8% | +0.5% | -2.2% / -2.6% | 4-17% |
| tsmom_28_5 (H5) | long only | -15.7% | +19.8% | +20.5% | -25.9% / -15.0% | 80-95% |
| tsmom_index_28_5 (H5b, run later the same way) | long only | -1.1% | +1.3% | +4.8% | -7.2% / -13.8% | 16-20% |
| max_breakout at 10% (H4) | long only | -6.6% | +3.8% | -0.9% | -9.3% / -9.3% | 36-47% |
| trend_ensemble_ls (H2) | long and short | +16.8% | +69.7% | +13.5% | -6.2% / -5.2% | 100% |
| carver_ewmac (H7) | long and short | +57.8% | +329.9% | +79.6% | -15.3% / -11.7% | 100% |

The squeeze column is the same trend-edge bear year, plus sudden one-day
jumps up (+25% to +60%, about 1.5% of days per coin) that are fully given
back over the next 5 days, so each coin ends the year where it would have.
No test was wiped out in any run (all at their normal size).

What this tells us before the real run:
- In a crash year the long-only books mostly step aside: small losses,
  small drops. The regime filter (H3) is almost never in the market. That is
  the protection working, not a bug.
- H5b, the paper's own index rule, sits in cash most of a crash year (in
  the market 16-20 % of days): a 28-day bounce rarely ranks in the top
  third of history, so it buys few bounces.
- tsmom_28_5 is the riskiest long-only test in a bear year: it keeps buying
  coins whose 28-day return turns positive during bounces (-26% worst drop).
- Squeezes cut the long/short books hard: carver from +330% to +80%, the
  long/short ensemble from +70% to +14%, while the long-only books barely
  moved. A few sharp jumps against the shorts take back most of what a clean
  downtrend pays. Real 2026 coins had squeezes: on 19 Aug 2026 bitcoin rose
  about 7% in a day with a record $1.37-1.4 billion of shorts liquidated, and
  23% that week (The Block citing K33; CryptoQuant). So on real data expect
  the long/short books to land well below the clean fake numbers, with the
  August rally as their worst stretch.
- The real holdout also ends in a crash. Bitcoin fell about 28 % in the
  first days of December 2026, to intraday lows near $40,800, about 68 %
  under its October 2025 high, after nine weekly losses in a row (Crypto
  Briefing, 8 Dec 2026; about -46 % for 2026 per CoinEdition). So a
  long-only book that shows a loss in the holdout is not broken; the question
  is whether it stepped aside. A long/short book that shows a big gain there
  owes much of it to the last two weeks, which one run of history can't
  repeat on demand.
- The long/short books make money because the planted bear is itself a
  trend. The "no edge" column is still a trend market overall, so carver's
  +58% is the reward for shorting a big fall, not a hidden edge. On real
  data the holdout will show whether 2026's fall was smooth enough to short.
- A warning on the short side from the AUT/ACFR paper (row 82): in real
  coins the short leg "suffers from large jumps, and losers often rebound";
  5 of its 21 long/short coin-ranking books were wiped out. The fake bear
  here has no sudden squeezes, so it flatters H2 and H7. On real data, look
  at their worst drop and the liquidation flag as closely as at Sharpe.
- Volatility targeting is there to keep risk steady, not to add profit. In
  stocks, Cederburg et al. (JFE 2020) found it beat the plain version in only
  8 of 103 strategies with a clear difference, and a 2024 thesis on 153
  factors agrees. So a pass should come from the signal, and a fail is not
  fixed by changing the volatility target.
- None of this changes the gate or the decision table. It only says what a
  pass or a fail in the holdout probably means.

## 5. Changes to the engine in 1.9

- **Per-coin Lighter leverage:** each coin's position is now limited by
  Lighter's own maximum leverage for that coin (BTC/ETH 50x, SOL 25x, XRP,
  BNB 20x, DOGE, NEAR, UNI, AAVE 15x, most others 10x, unknown coins 5x).
  The book is cut down whenever its total margin need would pass 90 % of the
  account.
- **Lighter market list bug fixed:** `data.lighter_markets()` returns
  (symbol, id, status) tuples but `panel.lighter_coins()` treated them as
  dictionaries, which caused the AttributeError in the 1.8 run.
- **PBO and Deflated Sharpe** are in `overfit.py`.
- **Order book (added after you connected Crypto.com):** no free order-book
  history exists, so it can't be backtested. `orderbook.py` records
  Crypto.com's BTC, ETH and SOL perpetual books every minute from now on.
  The one filter rule was fixed before any data: skip a position increase
  when the book within 0.5 % of the price leans more than 0.3 against it.
  It runs only as a paper twin of the best strategy. Two honest limits: it
  is Crypto.com's book, not Lighter's; and a daily strategy checks the book
  once a day, so one minute's lean may say little about the next 24 hours.
  Expect a verdict only after weeks of data.
- **Coin ranks (added after you connected CoinGecko):** the 20-coin
  backtest uses coins that are big today, so dead coins are missing (your
  run of `survivor_check_1_9.py` will show how much that flatters). Past ranks are not
  free to download, so this can't fix the backtest. Going forward the paper
  tests read CoinGecko ranks daily and drop a coin outside the top 100,
  rule fixed before any data. CoinMarketCap unlocks were left out: I could
  not confirm the free plan gives unlock dates.
- **Profit ladder (added after you asked for more profit):** more money from
  the same edges comes from size, and from mixing pots that do not move
  together (catalog row 296, Morales, on US stocks: separate books cut the
  worst drop from -26.6 % to -17.5 % for the same two strategies). `montecarlo.py`
  shows each size's typical month, year and drop, and marks the largest
  size where a 30 % drop stays under 5 % even if the edge is half as good.
  Picking a size is not a new tested idea, so the luck bar (939 settings)
  does not move. The size is chosen on days before the holdout; the
  holdout year is then shown at that size as a check, never used to pick it.

## 6. Lighter facts that matter for these strategies

- **Fees:** Standard accounts pay 0 maker and 0 taker. Taker orders wait
  300 ms, maker (post-only) orders don't. A daily strategy should place
  post-only limit orders at the best price, so its real cost is about zero
  plus a little missed price. Our backtest costs (0.015 % to 0.08 % a side)
  are on the safe side. DefiLlama's execution page (last 30 days, as of
  11 Dec 2026) measures the full cost of a $10,000 market order on Lighter,
  spread and slippage included: BTC 0.7 bp, ETH 0.75 bp, SOL 0.64 bp, HYPE
  and NEAR about 1.4 bp, DOGE 2.2 bp, TRUMP 3.7 bp, WLFI 4.8 bp. That is half
  or less of what the backtest charges (1.5 bp for majors, 4 bp for mid
  coins, 8 bp for the rest), and the 2x-cost check doubles ours again. So
  costs are not what will decide a pass at our order sizes.
- **Funding:** paid every hour, same formula as Binance's 8-hour rate
  divided by 8. When the premium is small the base rate is 0.01 % per
  8 hours, about 11 % a year, paid by longs. That base rate is the catch:
  Binance's funding sits below it most of the time, Lighter's (like
  Hyperliquid's) sits on it. BitMEX's Q3 2025 report: BTC funding averaged
  about 6.2 % a year on Binance and 13.1 % on Hyperliquid (ETH 6.6 % against
  13.8 %); Binance was at the base rate about 31 % of the time, BitMEX 78 %.
  Over 2023 to 2026 the gap held: BTC about 14.6 % a year on Hyperliquid
  against 7.4 % on Binance, higher on Hyperliquid in 95 % of 90-day stretches
  (BitMEX Q2 2026 report), which they put down to a retail, long-leaning
  crowd that big arbitrage desks find hard to reach on-chain.
  Our backtests use Binance's history, so on Lighter a long book may pay
  about 4 to 7 % a year more than the backtest charged, and a short book
  earn that much more. For a long-only trend book at about 1x that can be
  half its expected yearly return. Spot-FX traders know the same trap as
  "swap": a trend system that looks good before holding costs can lose
  after them. `funding_gap_1_9.py` (optional) downloads Lighter's real
  funding for the last 12 months, measures the gap against Binance on the
  same days, and reruns every 1.9 test with it. After it has run once, the
  1.9 paper test charges that gap as well, so paper results are closer to
  what Lighter would really cost.
- **When to place orders, for later.** Crypto trading has a daily and
  weekly rhythm: volume and volatility spike in the first minute of each
  hour and at 0, 8 and 16 UTC (old funding times), Saturdays are the
  quietest days, and Binance prices move about 30 % more per dollar traded
  during the East Asian night (Hansen, Kim and Kimbrough 2021). Our books
  decide once a day and hold for days, so a few hours' delay costs almost
  nothing. When real orders come (not in 1.9, and only on your yes), place
  them a few minutes after the daily close, not in its first minute.
- **Limits a live bot would meet, for later.** NautilusTrader's Lighter
  guide (Dec 2026) lists, for a Standard account: 60 REST requests and 60
  order transactions a minute in one shared bucket, at most 30 open orders
  per market and 250 per account, and API key slots 4 to 254. It also says
  API keys can trade, read the account and do some withdrawal steps, so a
  key is never a read-only thing. A daily 20-coin book needs about 20
  orders a day, far under these limits. That framework applies its own
  referral on mainnet at startup; if it is ever used, that is a setting to
  turn off, and it stays your choice.
  Safety parts worth copying when a live version is ever built (from the
  go-trader project, which reports no results of its own): an account-wide
  stop at a set drop, a separate stop per strategy, paper and live risk
  kept apart so one can't halt the other, keys read only from the
  environment, and the status page reachable only from your own machine.
- **Liquidity (CoinGecko snapshot, Dec 2026):** BTC about $760 million a day
  with $97 million open interest; ETH $130 million; SOL and HYPE about $22
  million; spreads about 0.01 %. For a small account this is plenty on the
  top coins; thin alts may cost more than on Binance.
- **Small accounts make small orders.** A 20 %-volatility book on $1,000
  spread over 10 to 20 coins holds about $5 to $130 per coin (fake-data
  check: trend_ensemble_ls held $4 to $38 per coin). Lighter has a smallest
  order per coin (min_quote_amount in its public market list). The 1.9 paper
  test now shows every position in dollars and marks the ones below that
  minimum, so you can see whether a strategy could really be placed at your
  account size before any real money. It also shows the account size at
  which every position held now could be placed. On a 14-coin fake market
  with a $10 minimum that came to about $1,900 for trend_ensemble, $4,000
  for the long/short ensemble, $900 for carver and $300 for tsmom_28_5. So
  the low-leverage books need a few thousand dollars each to run exactly;
  below that, the small positions would have to be skipped or rounded.
  Carver measured what rounding costs a 45-market futures book: Sharpe 1.17
  unrounded against 1.06 rounded at $100,000, and about 0.3 lost at $50,000.
  Carver's fix ("dynamic optimisation": pick the whole positions that track the
  ideal book best) won back nearly all of it (1.19), though Carver later warned
  that the cost numbers there were partly wrong. That fix is a 2.0 idea, not
  in 1.9.
- **Venue risk is real and no backtest shows it.** Lighter was down about
  4.5 hours on 10-11 Oct 2025 during a crash (a sequencer database failed at
  10x normal volume); 2,008 traders lost more than $1,000 and many could not
  manage positions (Crypto Times, 13 Oct 2025, Lighter's post-mortem). On
  25 Feb 2026 a whale's $50 million ARC long blew up and Lighter's
  auto-deleveraging partly closed the winning shorts on the other side
  (CoinAlertNews, 26 Feb 2026). What this means for us: keep real money to
  liquid coins (the 1.9 tests already trade only coins with a long history),
  use leverage low enough that a few hours with no access can't liquidate
  the account (a 20 % volatility book at about 1x can't be), and never keep
  more on the exchange than you are ready to lose.
  How Lighter liquidates (its docs): below the maintenance margin it cancels
  your orders and closes positions at a set "zero price", keeping up to 1 %
  as a fee; below the lower close-out level its pool (LLP) takes the
  positions over, and if the pool can't, winning traders on the other side
  are cut back (auto-deleveraging). For a book at about 1x this needs the
  whole book to lose nearly everything first; at 5x a fall of about 15-20 %
  across the book is enough to start it.
- **A better paper test exists for later: Lighter's testnet.** Hummingbot's
  Lighter page lists a perp testnet (connect `lighter_perpetual_testnet`),
  so orders can be placed, filled and cancelled with no money. Our paper
  tests price fills from candles; a testnet run would also catch order
  sizes, rounding and rejected orders. The catch: testnet prices and depth
  are not mainnet's, so it checks the plumbing, not the profit. Parked for
  2.0 and only with the user's yes, because it needs a testnet API key,
  which the user would create and keep in .env themselves (key slots 0-3
  are reserved; 4 and up are free).
- **Leverage is an output, not a target.** A 20 %-volatility trend book
  holds about 0.5x to 1.5x in total. The 5x minimum from 1.7 was built for
  single trades with tight stops and does not fit a portfolio book. 1.9
  keeps the 30x cap and the per-coin Lighter caps and does not force 5x on
  portfolio books; this needs the user's okay before anything goes live.
  What forcing 5x would do (fake 6-year runs, fat tails, 4,000 paths; a
  20 %-volatility book is about 1x, so 5x is about 100 % volatility):

  | Real edge | Size | Median per year | Worst drop past -50 % | Lost money after 6 years |
  |---|---|---|---|---|
  | Sharpe 0.8 | about 1x (20 % vol) | +15 % | 3 % of runs | 5 % |
  | Sharpe 0.8 | about 2.5x (50 % vol) | +32 % | 80 % | 9 % |
  | Sharpe 0.8 | about 5x (100 % vol) | +34 % | 100 % (median -89 %) | 24 % |
  | Sharpe 0.4 | about 1x | +6 % | 12 % | 23 % |
  | Sharpe 0.4 | about 5x | -11 % | 100 % (median -95 %) | 61 % |

  Going from 1x to 5x more than doubles the median only if the edge is as
  good as measured; if it is half as good, 5x loses money in most runs and
  every run falls more than half at some point. That is why 1.9 does not
  force 5x on portfolio books.
  Funding makes 5x worse still for anything held for weeks. Binance BTC
  funding averaged about 14 % a year over six years (Elm Wealth, Aug 2026),
  paid on the whole position, so a long held at 5x pays about 70 % of the
  account a year in an average year (more if Lighter's funding runs higher,
  section 1). The table above leaves funding out; the backtests charge it.
  In a bear stretch the sign flips: in spring 2026 shorts paid for 47 to 66
  days in a row (K33; CoinEdition), so a leveraged short pays too.
- **Why size by volatility at all, and why keep it simple.** Five studies
  of real-time volatility sizing (Cederburg and others, JFE 2020; Wang and
  Yan 2021; DeMiguel and others, JF 2024; two Erasmus theses and a
  Católica dissertation) agree on one pattern: scaling by recent volatility
  helps momentum and trend books the most (8 of 9 momentum factors
  improved), helps little or nothing elsewhere, and fancier volatility
  forecasts do not beat a simple recent-volatility estimate after costs.
  Sizing the whole book on one volatility number and netting trades across
  strategies worked better than timing each strategy alone (Sharpe 1.06 vs
  0.94 after costs). That is what 1.9 does: one fixed 20 % target for the
  whole book, measured on the book's own daily results with a plain 60-day
  weighted average, and no fitted scaling factor.
- **How small is small enough.** A futures trend system sized at the
  growth-optimal level had a 91 % worst drop; at 0.3 of it 43 %; at 0.1 of
  it 17 % (Datye, KTH 2012). Professionals risk 1-3 % a trade, and a trader
  who sizes to maximise money should expect 40-60 % drops (Ruggiero 2004).
  For "protect money first" that points to the small end.
- **Why 20 % yearly volatility and not more.** For a book with Sharpe S,
  the fastest long-run growth (full Kelly) comes at a yearly volatility of
  about S, so 80 % for a Sharpe-0.8 book. Full Kelly is very rough in the
  short run, and betting twice Kelly grows nothing at all (MacLean, Thorp
  and Ziemba 2010). Half Kelly keeps about 75 % of the growth and raises the
  chance of doubling before halving from 67 % to 89 % (their blackjack
  table). The catch is that S is only an estimate: after a few years of data
  a measured Sharpe of 0.8 could really be 0.3 or 1.3, and errors in the
  expected return matter about 20 times more than errors in volatility
  (Chopra and Ziemba 1993, cited there). If the true Sharpe is 0.4, a 40 %
  target is already full Kelly. So 20 % is about a quarter of Kelly on the
  measured number and about half of Kelly if the edge is half as good as it
  looks. Raising risk to get bigger returns is the step most likely to turn
  a real but small edge into a loss. That is why the 1.9 Monte Carlo now
  picks its suggested size from paths where the average day is cut in half
  (a fake test: a Sharpe-1.2 book went from a suggested 20 % to 10 %).
  A professional cross-check: Robert Carver (ex-Man AHL) sets yearly risk
  at half of Kelly, starts new traders at 12 % (Carver's estimate of Sharpe 0.24
  for a simple system), notes most professional funds run 10 % to 30 %, and
  calls the 100 %+ that many amateurs run "madness". BTC itself has moved
  about 46-47 % a year since 2024 (ChainCatcher, Oct 2026), so 5x BTC is
  roughly 230 % yearly volatility, about 20 times Carver's starting number. The
  same report counts 10 days of 3-standard-deviation moves in 2026 alone,
  more than in all of 2018: calmer on average, not calmer in the tails.
- Who loses on perps, measured: on Hyperliquid (all on-chain trades, Mar
  2025 to Jun 2026, 10 busiest contracts), traders using the app's front end,
  mostly retail, lost about $1.11 billion, market makers made about $208
  million and algorithm takers about broke even (Jia, Moallemi, Wang, Zeng,
  AFT 2026). Their two named reasons are large market orders that cross the
  spread and leveraged liquidations that "exit at prices far worse than any
  voluntary trade". Lighter's zero fees remove one cost, not the spread and
  not liquidations, which is why every 1.9 book sizes from risk and keeps
  liquidation far away instead of picking a leverage number first.
- One seller's backtest (mql5 blog, 10 coins on Binance perps, 2020-2026,
  C grade, promotes the author's own tools) shows the same split: a 1-hour
  breakout day trade lost 99.8 % at 10x and 20x and was still behind just
  holding without fees; a 4-hour version sized at 1 % risk per trade
  survived, but on 14 coins it had not been tuned on its worst drop was
  80 %. Size from risk survives; a fixed leverage slot does not, as 1.0
  found (fixed 10x and 20x were liquidated).

## 7. Full reading catalog

Evidence: A = peer-reviewed or pre-registered with costs and out-of-sample;
B = serious paper or large-sample study, partly missing costs or OOS;
C = practitioner or vendor note; D = blog, anecdote or marketing.
"Costs" = results after trading costs. "OOS" = tested on data not used to
build it.

The table has 326 rows. 12 could not be read (bot check, paywall or a failed page) and 21 are the same source seen twice; that leaves 293 distinct sources read. Rows were checked for repeats on 13 Dec 2026 (again at 20:10 IST, which found 9 more repeats).

| # | Source | Idea | Ev. | Costs | OOS | Period | Fits Lighter | Decision |
|---|---|---|---|---|---|---|---|---|
| 1 | BIS WP1087 Schmeling, Schrimpf, Todorov | crypto carry, crash risk | A | yes | yes | 2018-22 | needs spot | drop (weaker from 2024, negative in 2025) |
| 2 | arXiv 2602.11708 AdaptiveTrend | 6h trend + ATR trailing stop, 150 perps | B | yes | partly | 2022-24 | yes | support for H1 exit; 2026 version: ATR trailing stop is most of the gain, not tested in 1.9 (fixed list), 2.0 idea |
| 3 | arXiv 2009.12155 | BTC moving-average crossovers | B | no | weak | 2011-19 | yes | background |
| 4 | arXiv 2212.06888 He, Manela, Ross, von Wachter | perp-spot arbitrage, funding = momentum | A | yes | yes | 2018-22 | needs spot | drop (insight only) |
| 5 | JFQA 2025 Fieberg et al. CTREND | 28-signal trend score | A | gross | yes | 2015-22 | partly | support for blending; needs a wide coin list and shorts, parked for a wider-coin version |
| 6 | levolytics funding study | negative funding share | D | no | no | - | yes | drop |
| 7 | arXiv 2511.13239 Talyxion | tuned bot, 30 days live | D | no | no | 2025 | yes | drop |
| 8 | osuva "momentum has (not) its moments" | crypto momentum crashes | - | - | - | - | - | not read (bot check) |
| 9 | Coinbase Institutional | cash and carry | C | no | no | 2021 | needs spot | drop |
| 10 | NBER w24877 Liu, Tsyvinski | 1-4 week BTC momentum | A | gross | yes | 2011-18 | yes | support (decayed but alive) |
| 11 | Quantpedia intraday BTC hours | 21-23 UTC | C | no | no | 2015-22 | yes | drop (our test failed) |
| 12 | Shen, Urquhart, Wang 2022 | intraday half-hour momentum | A | gross | partly | to 2020 | weak | drop (breakeven 3-10 bp) |
| 13 | arXiv 2603.23480 | stablecoins predict volatility | B | n/a | 1 yr | 2025 | data missing | drop |
| 14 | Alpha Architect, Barroso and Santa-Clara | volatility-managed momentum | A | yes | yes | 90 yrs stocks | yes | keep as sizing |
| 15 | freqtrade example strategies | 5 toy strategies | D | partly | no | 2018 | yes | drop |
| 16 | nateemma/strategies (GitHub) | many ML/indicator bots | C | yes | partly | - | yes | drop (author: all hit the same ceiling) |
| 17 | Quantpedia 2021 crypto review | blends of factors | C | no | no | 2021 | yes | background |
| 18 | Zarattini, Pagani, Barbon 2025 | Donchian trend ensemble, top 20 | A- | yes | partly | 2015-25 | yes | **H1, H2, H3** |
| 19 | CXO: BTC above 20-day average | simple trend | C | no | no | - | yes | background |
| 20 | arXiv 2502.18625 | market maker's dilemma | A | yes | yes | Binance | no | drop |
| 21 | trend-catcher blog | Donchian ensemble | D | - | - | - | yes | anecdote |
| 22 | MDPI 2026 Zhivkov | cross-exchange funding arbitrage | B | yes | yes | 8 days | no | drop (loses) |
| 23 | arXiv 2510.14435 | crypto factors: 16,468 coins weekly 2014-2025, BTC perp carry 2020-25 | A | no (no costs stated) | partly | 2014-25 | yes | carry Sharpe 6.45 (2020-25), 4.06 from 2024, negative in 2025; 2-week cross-sectional momentum 2.1-2.6 %/week top minus bottom fifth, before costs, in a universe of thousands of coins down to $1M market cap, almost none of which Lighter lists; 12- and 24-week cross-sectional momentum not significant. Our 1.8 test of 7, 14 and 28-day cross-sectional momentum on 20 big coins failed, so the 2-week effect does not reach the coins we can trade |
| 24 | K33 "CME traders" | OI + basis aggressor | C | no | no | - | partly | **H6** |
| 25 | Carver blog "more trading rules" | forecast blending, caps | C | yes | yes | futures | yes | **H7 method** |
| 26 | Quantpedia BTC MAX/MIN (2022 study, rechecked Sep 2024) | buy at a new 10-50 day high (MAX) or low (MIN), daily BTC | C | no (no costs stated) | partly (Feb 2022-Aug 2024 out of sample) | 2015-24 | yes | already max_breakout. Re-read: out of sample MAX held up (the 20-day version better than the 10-day) while MIN lost in the 2022-24 fall; no figures in the text and no costs, so it only supports the direction, not the size |
| 27 | arXiv 1903.06033 Kakushadze, Yu | altcoin reversal | B | partly | no | 2018 | yes | drop |
| 28 | FABA 2025 Rabinovich | halving cycles | B | no | walk-fwd | 2012-24 | yes | drop (3 cycles) |
| 29 | MQL5 blog | 3 BTC strategies | D | no | no | 2017-26 | yes | drop |
| 30 | Block Scholes / Cointelegraph | altseason rotation | C | - | - | - | - | drop (no rule) |
| 31 | IJFS 2026 Zhivkov | funding microstructure | B | n/a | n/a | 2 months | - | execution note |
| 32 | DWF Labs | ETF flows | C | n/a | n/a | 2024-25 | - | drop (flows follow price) |
| 33 | arXiv 2606.00071 review | ML for crypto prices | A | - | yes | - | - | drop ML |
| 34 | Turtle rules (Faith) | 20/55-day breakout, 2N stop | C | no | no | 1980s | yes | max_breakout cousin |
| 35 | Clenow "Following the Trend" | simple CTA rules | C | yes | - | futures | yes | background |
| 36 | Bailey, Borwein, López de Prado, Zhu 2017 | PBO | A | - | - | - | - | **added check** |
| 37 | Caporale, Plastun 2019 | after abnormal days | B | no | no | 2017-19 | yes | drop (inconsistent) |
| 38 | askrubyai blog (incl. 26 Feb 2026 walk-forward post) | funding z-score contrarian; walk-forward 2023-26: +25 bp a trade over 55 trades, 95 % range -25 to +78 bp, fixed version turned negative in 2026 | D | yes | yes | 2022-26 | yes | drop (decayed to negative; ranges cross zero) |
| 39 | Vine 2026 funding carry (pre-registered) | funding factor | A | yes | yes | 2023-26 | yes | drop (PBO 0.81); carry negative in 2026 |
| 40 | arXiv 2512.22476 AutoQuant | tuned 4h breakout | A | yes | yes | 2018-25 | yes | lesson: pre-register |
| 41 | our code | Lighter list bug | - | - | - | - | - | fixed |
| 42 | Goulding, Harvey, Mazzoleni JFE 2023 | blend trend speeds | A | gross | yes | stocks | yes | support H1, H7 |
| 43 | Bloomberg Feb 2026 | trend funds 2025-26 | C | - | - | 2025-26 | - | shorts mattered in 2026 -> H2; +13% in Jan 2026 came from shorts, 2025 whipsawed |
| 44 | Hurst, Ooi, Pedersen (AQR) | century of trend | A | partly | yes | 1880-2016 | yes | background |
| 45 | arXiv 2607.09426, Kim and Hansen (2026) | quarter-hour effect: bursts of algorithm trading at :00/:15/:30/:45 on 6 Binance perps, 2021-2024 | A | yes | yes (10-second target only) | 2021-2024 | yes | drop: the predictable part is about 0.5 bp per quarter-hour mark, against a 5 bp taker fee on Binance; on Lighter fees are zero but the 300 ms taker delay eats a 10-second edge. The 4-12 hour link to opening order imbalance is in-sample only and needs trade-by-trade buy/sell data we don't have |
| 46 | arXiv 2608.21888 (2026) | 15-min reversal: betting against the last 15-minute candle, 183 Binance spot coins vs 187 US stocks | A | yes | yes (walk-forward plus a frozen holdout Feb-Aug 2026) | Jan 2025-Aug 2026 | yes | drop, but the cleanest evidence in the pile: the reversal is real in 90 % of coins (60 % in the holdout) and gone by 4 hours, yet the gross edge peaks near 1.3 bp a trade against 5 bp round-trip cost. Lighter's zero fee doesn't rescue it, because half its spread plus the price drift during our 300 ms taker delay very likely costs more than 1.3 bp (we can't measure Lighter's spread from here); it matches our own 1.3 result (fast trading loses) |
| 47 | arXiv 2602.00776 | 3-second order flow | A | yes | yes | - | no | drop |
| 48 | Keyrock token unlocks | unlock weakness | C | n/a | n/a | 16k events | yes | manual rule only |
| 49 | CME gap articles | gap fill | D | - | - | - | no | drop |
| 50 | arXiv 2412.02654 | risk parity BTC/ETH | B | no | - | - | yes | background |
| 51 | QuantConnect meta-labeling | meta-labeling | C | yes | partly | - | yes | drop |
| 52 | XBTO Trend | long/short trend | D | - | live | 2020-25 | yes | support (marketing) |
| 53 | Lighter docs: funding | hourly formula | - | - | - | - | - | section 6 |
| 54 | Carver "Leveraged Trading" | one-rule starter | C | yes | - | - | yes | single rule weak -> blend |
| 55 | CF Benchmarks, Artemis | 2-3 week XS momentum, low beta | C | no | live | 2025-26 | yes | not re-tested |
| 56 | Vine 2026 anomaly zoo | decay of published edges | A | yes | yes | 2023-26 | yes | 30-day momentum survives |
| 57 | Rogue Quant turtle | turtle | D | - | - | - | - | paywalled |
| 58 | regime vendor blog | momentum by regime | D | no | no | - | yes | support H3 idea |
| 59 | Kaminski and Lo (MIT) | when stops help | A | no | yes | 1993-2011 | yes | slow exits only -> H1 exit |
| 60 | compression breakout page | squeeze | D | - | - | - | - | drop |
| 61 | Fear and Greed papers | sentiment | B | no | no | 1 yr | yes | drop |
| 62 | arXiv 2410.15195 | BTC volatility premium | B | n/a | n/a | - | no | drop |
| 63 | Baltas and Kosowski | trend signal design | A | yes | yes | 1975-2013 | yes | smoother signals, H7 buffer |
| 64 | trend-catcher.pages.dev | Zarattini copy | D | - | - | - | - | no new info (same source as #21) |
| 65 | Coinbase perp carry | cash and carry | C | no | no | 2021 | no | drop |
| 66 | GitHub carry/HL repos | carry, z-score | D | partly | no | short | partly | drop |
| 67 | Hivemind "why crypto trends" | who pays for trend | C | - | - | 2021-24 | - | section 3a |
| 68 | setup4alpha RSI-2 | dip buy in uptrend | D | hidden | no | - | yes | drop (unverified) |
| 69 | tessen dev.to | 13 classics graded OOS | B | yes | yes | 6 yrs | yes | mean reversion fails |
| 70 | Wu, Pinsky JRFM 2026 | session effects | A | yes | yes | 2021-25 | yes | drop; SPA test finds nothing after 300 tries, BTC holdout lost |
| 71 | CERGE WP730 | reversal = liquidity provision | A | yes | yes | - | yes | drop reversal |
| 72 | QuantConnect Carver buffering | 10 % buffer | C | yes | - | - | yes | H7 buffer |
| 73 | Connors/Alvarez | multiple days down (stocks) | C | yes | yes | stocks | no | drop |
| 74 | Vine 2026 paper 2 | extreme funding | A | yes | yes | 2023-26 | yes | drop (same source as #39) |
| 75 | Man Group, Harvey et al. | volatility targeting | A | yes | yes | - | yes | keep (engine) |
| 76 | Lighter docs: fees | 0/0, 300 ms taker | - | - | - | - | - | section 6; Standard account up to 4 sub-accounts, Premium/Plus cost 0.5-2.8 bp |
| 77 | Lighter contract specs | max leverage per coin | - | - | - | - | - | per-coin caps |
| 78 | Concretum intraday BTC | intraday trend | C | no | partly | 2018-25 | weak | drop |
| 79 | Kumar, Jenefer | trend before/after ETFs | B | no | - | 2018-26 | yes | weak support |
| 80 | IJFS 2026 (26 exchanges) | spreads after funding | B | n/a | n/a | 2 months | - | execution note |
| 81 | K33 negative funding streaks | bottoms | C | no | no | 3 cases | yes | drop |
| 82 | AUT/ACFR TSMOM and XSMOM | long-only 28/5 | B+ | yes | partly | 2013-23 | yes | **H5b** is the paper's own rule (index of all coins, long when its 28-day return is in the top third of its history, 5-day hold; Sharpe 1.51 after 15 bp costs, but the 28/5 pair was picked in-sample by the authors); **H5** is our per-coin variant; result depends on the check day (Sharpe 1.09-1.40), see robustness check |
| 83 | CXO summary of Zarattini | exact rules | C | - | - | - | - | H1 settings (same source as #18) |
| 84 | K33 via The Block | after liquidation spikes | C | no | no | - | yes | drop flush |
| 85 | EUR thesis | vol-scaled momentum (stocks) | B | breakeven | sub-sample | 1962-2024 | - | sizing support |
| 86 | Tzouvanas et al. 2019 | 7/7 XS momentum | B | yes | no | 2015-19 | yes | drop |
| 87 | Tzouvanas et al. 2019 | diversification | B | - | - | - | - | context (same source as #86) |
| 88 | Reading "MAX momentum" | - | - | - | - | - | - | not read (bot check) |
| 89 | Alquraishi, Kartsaklas (Brunel) | 52-week high (stocks) | A | no | yes | 1965-2018 | yes | max_breakout who pays |
| 90 | AAU thesis 2026 | equity factors in crypto | B | no | regimes | 2020-25 | - | XS factors weak |
| 91 | Yae, Tian 2021 | BTC-stock correlation | B | no | yes | 2015-20 | data missing | drop |
| 92 | CF Benchmarks OI blog | OI heuristic | C | no | no | - | - | same as H6 |
| 93 | Galvani FRL 2024 | momentum only in up markets | A | - | - | stocks | yes | **H3** |
| 94 | Leong, Kwok JEF 2023; Burggraf, Rudolf FRL 2021 | low volatility | A | no | - | 2013-22 | no | drop (conflict) |
| 95 | Baybutt arXiv 2405.15716 | 63 crypto characteristics | B | no | no | 2018-22 | partly | drop |
| 96 | CoinGecko Lighter markets | liquidity | - | - | - | Dec 2026 | - | section 6 |
| 97 | Macro-Ops position sizing | loss-streak de-risking | D | - | - | - | - | drop |
| 98 | github mhtkrmz/crypto-alpha-comparison | vol-scaled TS momentum vs reversal | C | est. | no | 2022-26 | yes | supports H1-H5; reversal dropped |
| 99 | github codein123-afk Cross_Sectional_Momentum | 7-coin hourly long/short | D | no | split | 2020-24 | no | drop (no costs, 2,000 trades/yr) |
| 100 | github gabrielweich/jesse-strategies | Donchian, RSI2, Bollinger | D | - | - | - | - | code only, no results |
| 101 | arXiv 2605.06405 (2026) | perp market making (Hyperliquid) | C | no | sim | 2025 | no | drop (fill model is everything) |
| 102 | github mkzung/fundarb | cross-venue funding arbitrage tool | D | - | - | - | no | drop ("do not use with real funds") |
| 103 | Man Group "Is this time different?" (2025) | trend drawdowns are normal | B | yes | live | 2000-25 | - | sizing expectations |
| 104 | Quantpedia multi-timeframe BTC MACD (Nov 2025) | 1H MACD entries with a daily MACD filter | C | no | no | 2018-25 | yes | drop (1.8 mtf_macd failed). Re-read: with no costs the hourly MACD alone made 4.6 %/yr over 2,262 trades (Sharpe 0.33); the daily filter lifted it to Sharpe 0.80 with about 1,000 trades. At about 140 round trips a year, even 5 bp of slippage a side costs about 14 %/yr, more than the whole 6.6 %/yr |
| 105 | github paperswithbacktest/awesome-systematic-trading | tool index | - | - | - | - | - | code index only |
| 106 | Springer FMPM 2025 (vol-managed crypto) | volatility-managed portfolios | - | - | - | - | - | not read (page failed) |
| 107 | dev.to "26 days of AI trading" | Hyperliquid breakout bot, $100 | D | - | live | 2026 | - | lesson: test on real data formats, costs |
| 108 | marchantdev blog "three strategies" | MR, momentum, breakout on BTC/ETH/SOL hourly | D | no | no | 2026, 6 weeks | - | drop: too short, no costs |
| 109 | Man Group "Crypto: too hot to handle?" | BTC volatility scaling to 30% | B+ | - | full period | 2012-24 | yes | keep vol-targeted sizing: Sharpe +0.4 |
| 110 | Zhu & Cai, arXiv 2609.04917 | review of AI/ML trading | B+ | - | - | to Aug 2026 | - | drop ML signals: no durable net alpha found |
| 111 | Crypto Briefing, 8 Dec 2026 | BTC longest bear market (peak $126k Oct 2025, about -62% to -68%) | D | - | - | 2025-26 | - | context: holdout year is a bear market |
| 112 | Coin Edition 2026 recap (CoinGlass data) | BTC month by month 2026, -46% to 8 Dec | D | - | - | 2026 | - | context: what to expect from each test in the holdout |
| 113 | Coinbase Institutional, "Trend following in uncertain times" (Sep 2022) | 20-day TSMOM long/short on BTC+ETH | C | no | no | 2021-22 | yes | supports H2: Jan 2021-Aug 2022 long/short +70%, flat-in-downtrends +39%, buy-and-hold -11%; shorts did most of 2022 |
| 114 | Gbadebo, Vilnius Univ. journal 2026 | EMA trend long/short vs XS top-3/bottom-3, 8 coins | C | no | no | 2020-25 | yes | mixed for H2: TS beat XS but lost in 2022-23; gross returns, no holdout |
| 115 | BIT Research, 30 Oct 2026 (BarclayHedge Crypto Traders Index) | crypto hedge funds vs BTC | C | net | live | 2018-Sep 2026 | - | context: funds +9% YTD to Sep 2026 vs BTC -12%; -55% vs -70% in 2022 |
| 116 | Pythagoras funds (The Wealth Advisor, late 2022) | long/short short-term trend fund | D | net | live | 2022 | yes | weak support for H2: about +8% in 2022 while BTC fell about 60% (company figures) |
| 117 | Hedgeweek, 24 Dec 2025 | crypto fund returns by style, 2025 | C | net | live | 2025 | - | context: directional funds -2.5%, long-term/altcoin -23%, market neutral +14% to Nov 2025 |
| 118 | Lo, "The Statistics of Sharpe Ratios", FAJ 2002 | error of a measured Sharpe; serial correlation | A | - | - | - | yes | rule in 4b: paper months check plumbing, not edge; autocorrelation can overstate yearly Sharpe up to 65% |
| 119 | Newfound Research, "rebalance timing luck" posts (2013-2023) | how much results depend on the rebalance day; tranching | B | - | yes | 2000-19 | yes | new decision rule for tsmom_28_5's check day; tranching is a 2.0 idea |
| 120 | Concretum Group research list (Zarattini et al.) | list of papers incl. "The Tranching Dilemma" | - | - | - | - | - | index only, no new numbers (same source as #18 for crypto) |
| 121 | Aronson, "Evidence-Based Technical Analysis" (book, Wiley 2006), ch. 8-9 | data-mining bias; 6,402 rules on the S&P 500 | A- | - | - | - | yes | supports our luck bar: none of 6,402 rules survived the reality check |
| 122 | Sullivan, Timmermann, White, J. Finance 1999 | 7,846 technical rules, Dow 1897-1996, reality check | A | no | yes, 1987-96 | 1897-1996 | yes | best rule worked to 1986, then p = 0.34 out of sample; edges fade, so the holdout matters |
| 123 | Grayscale Research, "The Trend Is Your Friend" (Aug 2023) | BTC 50-day MA, 20/100 cross, 150-day EMA to cash | C | no | no | 2012-23 | yes | supports long-only trend as a drawdown tool: Sharpe 1.7-1.9 vs 1.3; less return than holding in 2020-23 |
| 124 | Chi, Hao, Hu, Ran, "Factor Structure of Cryptocurrencies" (AUT/ACFR) | basis, momentum, basis-momentum, 12 coins, OKEx futures | B | partly | no | 2017-21 | no (needs quarterly futures basis) | drop: basis needs dated futures Lighter lacks; momentum not significant; edge gone by 1-month holds |
| 125 | Cederburg, O'Doherty, Wang, Yan, "On the performance of volatility-managed portfolios" (JFE 2020) | volatility scaling of 103 stock strategies | A | yes | yes | 1926-2016 | yes | caution: vol targeting rarely adds profit (8 of 103 clearly better); we keep it for steady risk only
| 126 | Ferreira, "Volatility-Managed Portfolios: Insights from 153 Factors in Global Markets" (Católica Lisbon thesis) | volatility scaling, 153 factors, 3 regions | C | no | yes | 1926-2023 | no | agrees with Cederburg: out-of-sample gains near zero
| 127 | The Block, 26 Aug 2026, "Bitcoin's historic short squeeze" (K33 data) | record $1.37 billion BTC shorts liquidated 19 Aug 2026, +23% in the week | D | - | - | 2026 | - | context for 4c: the holdout year had a record short squeeze
| 128 | CryptoQuant Quicktake, 20 Aug 2026 | BTC +7.1% day, best since Feb 2026, $1.4 billion shorts liquidated | D | - | - | 2026 | - | context for 4c (same event, second source)
| 129 | MacLean, Thorp, Ziemba, "Good and bad properties of the Kelly criterion" (2010) | Kelly and fractional Kelly sizing | A | - | - | theory and examples | - | section 6: why 20 % volatility; half Kelly keeps ~75 % of growth, 2x Kelly grows nothing
| 130 | Hakobyan, Lototsky, "Optimal Betting: Beyond the Long-Term Growth" (arXiv 2503.17927, 2025) | risk-adjusted Kelly fractions | B | - | - | theory | - | supports betting below Kelly: ~30 % less growth for ~90 % less variance in their example
| 131 | DefiLlama, Lighter execution page (30 days to 11 Dec 2026) | measured cost of $1k-$1M market orders per Lighter market | C | yes | - | Nov-Dec 2026 | - | section 6: real costs 0.6-4.8 bp per $10k, below our backtest costs
| 132 | Carver blog, "Mr Greedy and the tale of the minimum tracking error" (Oct 2021) | rounding positions in small accounts, greedy optimiser | C | yes | partly | futures backtest | yes | section 6: rounding costs 0.1-0.3 Sharpe at small capital; dynamic optimisation parked for 2.0
| 133 | Bloomberg, 27 Feb 2026, "Crypto trend-following trade finds relief after sharp selloff" | XBTO trend fund +13.3% in the month, mostly from shorts | D | yes | - | 2026 | - | context: real trend books made money on shorts in the holdout year after a choppy 2025
| 134 | The Block, The Funding, 1 Jun 2026 (Crypto Insights Group data) | crypto fund returns by style, 2026 to May | C | yes | - | 2025-26 | - | context: quant directional -6.4%, market-neutral +2.2%; managers moving away from funding/basis trades
| 135 | Mroziewicz, Ślepaczuk, arXiv 2602.10785 (Feb 2026), double out-of-sample walk-forward | intraday BTC EMA long/short, walk-forward window search | B | yes (0.1 %) | yes, one untouched run | 2018-21 | partly | support for our method (one untouched holdout); result: edge ~ buy-and-hold out of sample, lower drawdown; intraday dropped
| 136 | github tmr-crypto/wf_optim_crypto and wf_optim_crypto_analysis | code and data for arXiv 2602.10785 | C | yes | yes | 2018-21 | yes | (same source as the row above) all 81 in-sample setups beat buy-and-hold, out of sample only matched it
| 137 | github freqtrade/freqtrade-strategies | free indicator strategies for Freqtrade | D | - | - | - | - | drop: no results; README says "for educational purposes only", not ready to use
| 138 | github robcarver17/pysystemtrade (now pst-group) | Carver's EWMAC/carry futures engine, 3.6k stars | C | - | - | - | - | reference for H7 (Carver's rules); no performance claims; futures, not crypto
| 139 | github globedx/bittrends | notebooks for "a decade of trend following in crypto" (BTC moving averages, walk-forward) | D | - | - | 2010s-2020 | - | background; repo page shows no results
| 140 | Yin, Miki, Lesnichenko, Gural, "Implementation Risk in Portfolio Backtesting" (arXiv 2603.20319, Mar 2026) | 5 backtest engines, same strategy and data | B | yes | - | 15 benchmarks | - | **added check**: second engine in 1.9; engines diverge with costs, 7 hidden bugs found
| 141 | Moskowitz, Ooi, Pedersen, "Time series momentum" (JFE 2012) | 1-12 month trend on 58 futures | A | partly | yes | 1965-2009 | yes | background for H1/H5/H7: persistence 1-12 months, partial reversal later, best in extreme markets
| 142 | Bailey, López de Prado, "The Deflated Sharpe Ratio" (JPM 2014) | correcting Sharpe for many tries and fat tails | A | - | - | - | - | **added check** (DSR column)
| 143 | Crypto Times, 13 Oct 2025, Lighter 5-hour outage (with Lighter's post-mortem) | venue outage during the Oct 2025 crash | C | - | - | 2025 | - | section 6 venue risk: 2,008 traders lost over $1,000
| 144 | CoinAlertNews, 26 Feb 2026, ARC whale liquidation and Lighter auto-deleveraging | ADL closed winning shorts in a thin market | D | - | - | 2026 | - | section 6 venue risk: trade liquid coins only
| 145 | Makarov, Schoar, "Trading and arbitrage in cryptocurrency markets" (JFE 2020; Harvard forum summary) | cross-exchange price gaps, 34 exchanges in 19 countries | A | yes | - | 2017-18 | no | background: gaps under 1 % inside one country, up to 40 % across borders (capital controls); not tradable from Lighter
| 146 | López de Prado, "Advances in Financial Machine Learning" (Wiley 2018; table of contents and chapter 4 page) | triple-barrier labels, meta-labeling, purged and embargoed cross-validation | B | - | yes | - | yes | parked for 2.0: meta-labeling is the right shape for the "agents only filter trades" idea; purging already matches our gap between train and test
| 147 | Berger, LMU master thesis (2019), López de Prado methods on the DAX | CUSUM events, triple barrier, meta-labeling, sample weights, CPCV | C | partly | yes (CPCV) | 1993-2018 | - | sample weights helped random forests; meta-labeling made weights jumpy and costly; no clean numbers, so no change
| 148 | Jansen, "Machine Learning for Algorithmic Trading" and github stefan-jansen/machine-learning-for-trading | ML workflow, features, backtests | C | partly | partly | equities | - | reference only; no crypto edge claimed
| 149 | arXiv 2110.14936, "Exploration of algorithmic trading strategies for the Bitcoin market" | SVM, XGBoost, random forest, Naive Bayes next-day direction | D | no | 3 months | 2015-21 | - | drop: about 56 % accuracy, no costs, unseen test only 3 months and mostly long like buy and hold
| 150 | hummingbot.org Lighter exchange page | Hummingbot spot and perp connectors for Lighter, testnet | C | - | - | 2026 | yes | section 6: Lighter testnet gives real order handling with no money; key slots 0-3 reserved, 4-254 usable
| 151 | Backtrex blog on Pardo's walk-forward efficiency (WFE) | out-of-sample return as a share of in-sample return; Pardo's bar is 50 % | C | - | yes | - | yes | not added: 1.9 rules use fixed pre-registered settings, so there is little in-sample tuning to compare; the untouched holdout does this job
| 152 | arXiv 2510.23150, trend horizons in CTA replication | 20, 60, 125, 250, 500-day trends on futures, 2 bp costs | B | yes | yes (rolling) | 2005-25 | partly | support for blending fast and slow trends: dropping the 125-day layer helped a little (Sharpe 0.77 vs 0.74), dropping 500 days hurt most (0.67)
| 153 | BIT on Target (bit.com research, 30 Oct 2026), BarclayHedge Cryptocurrency Traders Index (same source as row 115) | 100+ crypto hedge funds vs bitcoin | C | yes (net of fees) | live | 2018-2026 | - | section 1 yardstick: +9% to Sep 2026 while BTC -12%; about 22% a year since mid-2018 vs BTC 30%
| 154 | HedgeCo News (6 Oct 2026), SG CTA Index | futures trend funds through Q3 2026 | C | yes | live | 2026 | - | background: classic trend funds +15.7% to Sep 2026 after their worst 12 months to Apr 2025; no crypto figures
| 155 | Hedgeweek (24 Dec 2025), crypto hedge funds in 2025 | crypto fund returns by style, to Nov 2025 | D | yes | live | 2025 | - | background: directional -2.5%, altcoin/fundamental -23%, market neutral +14% in 2025
| 156 | github Jamestilfords/statarb-crypto | 4-hour cross-sectional reversal and momentum, Binance spot | D | yes (20-60 bp) | split at 2024 | - | partly | drop (section 3e): reversal Sharpe 3.6 at 20 bp, 0.16 at 40 bp, -2.9 at 60 bp; best hold picked in-sample; momentum negative at all lookbacks
| 157 | github codein123-afk/Cross_Sectonal_Momentum_Cryptocurrency (same source as row 99) | hourly top-2/bottom-2 momentum with ATR and volume filters, 7 coins | D | no | 7-month test | 2020-24 | partly | drop: Sharpe 2.8 on test but no costs, about 1,369 trades and fills at the open; drawdown -62 % in training
| 158 | github PietroC21/Crypto-PerpetualFutures | two-sided funding z-score carry, 15 perps | D | - | - | 2020- | partly | no results published; funding carry already dropped (section 3e)
| 159 | Erasmus (EUR) master thesis 494850, minute-level crypto momentum | 5-30 minute cross-sectional momentum, 7 coins | C | no | - | Apr 2021 (1 month) | - | background: 22 of 25 momentum settings lose before costs, so the minute-level effect is reversal, too small to pay costs
| 160 | The Block (4 Dec 2025), Lighter rolls out spot trading | spot starting with ETH | C | - | - | 2025 | yes | section 3e: cash-and-carry would need spot; only ETH at launch
| 161 | CoinGecko, Lighter (Spot) exchange page | spot pairs, spread, depth, volume | C | - | - | Dec 2026 | yes | section 3e: 2 pairs (LIT, ETH); ETH spread 0.01 %, about $134,000 depth within +2 %, $141,000 a day
| 162 | Antonacci, "Absolute Momentum: A Simple Rule-Based Strategy and Universal Trend-Following Overlay" (2013) | hold an asset only while its 12-month return beats cash, 8 asset classes | B | partly | no | 1974-2012 | yes | support for H1/H3/H5 (long or cash): median worst drop -54 % to -21 % at about the same return; best lookback differs by asset, so blend lookbacks rather than pick one
| 163 | Alpha Architect summary of Antonacci (Apr 2013) | absolute momentum rule and data | C | - | - | 1973-2012 | - | same source as Antonacci 2013 (no numbers of its own)
| 164 | Greyserman and Kaminski, "Trend Following with Managed Futures" (Wiley 2014), CFA Institute review | centuries of trend data, crisis alpha | C | - | - | 1223-2013 | - | background: trend earns most in crises and dislocations, lags in calm years; the reviewer notes the long test portfolio could not actually be traded
| 165 | Chan, "Algorithmic Trading: Winning Strategies and Their Rationale" (Wiley 2013), ch. 8 preview | Kelly leverage, stop losses, CPPI | C | - | - | - | yes | background: aim for long-run growth, size by Kelly or below; calls stop losses often problematic and offers constant-proportion insurance instead (only the preview was readable)
| 166 | Guidolin and Ionta, "Predictive sorting of cryptocurrencies based on fundamentals and sentiment" (JIFMIM 2026) | weekly long-short sorts of 40 coins on users, hashrate, Google searches and momentum | B | no (gross) | yes | 2015-25 | yes | support for dropping cross-sectional momentum: momentum sorts negative out of sample 2020-25 (Sharpe -0.02 to -0.06 a week); users/hashrate/search sorts Sharpe about 0.24 a week before costs, but need on-chain and search data we don't have: 2.0 idea, not tested in 1.9
| 167 | Han, Newton, Platanakis, Wu and Xiao, "The diversification benefits of cryptocurrency factor portfolios" (RQFA 2024) | 28 long-short crypto factors added to a stock-bond book | B | partly | yes | 2014-21 | yes | background: size and 3-week risk-adjusted momentum helped a stock-bond book up to 2021; sample ends before the 2022-26 period where our own tests saw momentum fade
| 168 | notp1ssed portfolio, "Trend Following Strategy Development - Bitcoin" | BTC long above its 40-day average, else cash | C | yes (0.2 %) | yes | 2010-26, test 2023-26 | yes | support for H1/H3 (long or cash): test years Sharpe 1.62 vs 1.16 holding, worst drop -24 % vs -50 %, 36 % of trades won with winners about 7 times the losers; one coin, one setting, mostly a bull test period
| 169 | lawncegoh research page, "Vol expansion burst + breakout (4h)" | quiet-then-burst volatility filter on a Donchian breakout, SOL perp | D | no | no | unstated | yes | drop: +61 % with a -39 % worst drop on an unstated period, no out-of-sample test
| 170 | paperswithbacktest/awesome-systematic-trading (GitHub list) (same source as row 105) | list of libraries and strategies | - | - | - | - | - | index only: crypto libraries Freqtrade, Jesse, OctoBot, Hummingbot, basana; no new results
| 171 | Wei, Kyriakou, Sermpinis and Stasinakis, "Cryptocurrencies and Lucky Factors" (IJFE 2024) | 7,851 technical rules and 59 outside factors on 12 coins, best 15 picked in-sample | A- | yes (Binance costs) | yes (50/50, 75/25, 90/10) | 2015-22 | yes | warning that backs our luck bar: rules picked for their in-sample Sharpe kept little out of sample (BTC 0.11 to 0.27); "traditional technical analysis rules have no value"; only a one-week price-to-average ratio and hashrate held up. Our H1/H3 are fixed blends chosen before testing, which is the cure the paper points to, not proof they work
| 172 | Gbadebo, "Momentum Trading in Cryptocurrencies: Time-Series vs Cross-Sectional" (BATP 2025) | EMA trend on 8 coins, each coin on its own vs top-3/bottom-3 | C | no (gross) | no | 2020-25 | yes | weak support for trading each coin on its own trend over ranking coins (31.96 % vs 14.59 % a year, worst drop -45 % vs -55 %), before costs and with no untouched test
| 173 | Padysak and Vojtko, "Seasonality, Trend-following, and Mean reversion in Bitcoin" (SSRN 4081000, 2022), via Quantpedia's free strategy page | long BTC 22:00 to 00:00 UTC every day | B- | no | no | 2015-21 | yes | `hour_check_1_9.py`: the fixed rule tested only on the years after the paper (about 33 % a year, Sharpe 1.58, worst drop -34 % in the paper, before costs)
| 174 | Quantpedia, "The Seasonality of Bitcoin" (2023 update) | the same rule on 1.5 more years | C | no | no | 2015-23 | yes | the rule "struggled in 2022 and 2023" (same data source as the row above, but new years)
| 175 | notp1ssed portfolio, "Hourly Seasonality Study - Bitcoin" | BTC 21:00 to 23:00 UTC on Binance | C | no | no (in-sample only) | 2017-26 | yes | warning: Sharpe 1.79 in-sample but failed a shuffle test (p 0.42); the author dropped it
| 176 | Man Group, "In Crypto We Trend" (Man Institute) | moving-average and breakout trend on coins added as they launched, with costs, shorting and liquidity limits | B | yes | no | 2016-2020s | yes | support for H1/H2 universe size: best risk-adjusted results with about 10 to 15 coins for slow trend and about 10 for breakouts; coins move together (correlation about 0.6), and slippage beyond the top 15 outweighs the extra coins. Our 20-coin list charges 4 to 8 bp for coins outside the majors; trying max_breakout on the top 10 is a 2.0 idea, not tested in 1.9
| 177 | Quantpedia, "The Tranching Dilemma" (Hoffstein and others) | how much the rebalance day alone moves a monthly strategy | B | yes | - | 1991-2024 | no | tsmom_28_5 paper test will average its 5 check days (decided before the run): the worst and best schedules of one US momentum book ended at $99 vs $272 from $1; the gap shrinks about as 1 divided by the number of slices
| 178 | Newfound Research, "rebalance timing luck" articles | same idea, many asset classes | C | - | - | - | no | same source as Quantpedia, "The Tranching Dilemma"
| 179 | Swiss Finance Institute RP 25-80 listing (IDEAS/RePEc) of Zarattini, Pagani and Barbon | abstract: Donchian ensemble, top 20 coins, Sharpe above 1.5 net, alpha 10.8 % a year vs bitcoin | - | - | - | - | - | same source as Zarattini, Pagani, Barbon 2025
| 180 | github mamipour/lead-lag-trader | trade 19 altcoins seconds to minutes after a sharp BTC move, regime-filtered | C | yes (2 bp fee + 1 bp slippage) | partly (13 of 14 half-years up) | 2022-26 | yes | drop: +378 % over 25,230 trades is about 6 bp a trade before Lighter's 300 ms delay; our altcoin costs of 4 to 8 bp a side eat it, and the author reports smaller edges in 2025-26. Same family as 1.3's fast trading, which lost
| 181 | cryptoquantix strategy page | 3-model BTC/ETH portfolio, "evaluated blindly" | D | no | unclear | 2022-26 | yes | drop: Sharpe 2.14 with no costs, no rules and a long-only model showing short profits
| 182 | Lempérière, Deremble, Seager, Potters and Bouchaud, "Two centuries of trend following" (arXiv 1404.3274, CFM) | trend on commodities, currencies, stock indexes and bonds since 1800 | A | partly | yes (by era) | 1800-2013 | no | support for H1/H3/H7: t-stat about 10 since 1800, long trends not weaker in recent years while short ones faded; strong signals saturate, which backs capping a signal (Carver caps at 20) rather than betting more on bigger moves
| 183 | Dudler, Gmür and Malamud, "Risk-Adjusted Time Series Momentum" (SFI RP 14-71) | past returns divided by volatility as the trend signal, 64 futures | A- | yes (turnover) | partly | to 2013 | no | support for H7 (Carver scales by volatility): beat plain sign-of-return trend for almost every lookback with about 40 % less trading
| 184 | Bianchi, De Polis and Petrella, "Taming Momentum Crashes" (2022) | size a momentum book by forecast mean, volatility and skew | A- | yes (0-10 bp) | yes | 1927-2020 | no | background for cross-sectional momentum crashes (Sharpe 0.74 to 1.57 in US stocks); not used: we dropped ranking coins, and our book-level volatility target already cuts size when correlation and volatility jump
| 185 | tradingstrategy.ai, Lighter Liquidity Provider (LLP) vault page | Lighter's own market-making pool, data to 16 Mar 2026 | C | yes (net) | live record | 2025-26 | yes | section 1 yardstick: +49 % in the year to Mar 2026, about 6 % a year over its last 3 months, worst drop -8.9 % since Jan 2025; deposits need LIT staked 1:10
| 186 | Chaos Labs, "Yield as a Risk Signal: Part II" | where perp-exchange pool yields come from and their risks | B | - | live record | 2025 | yes | section 1 yardstick: LLP is a risk asset, not cash; -5.35 % on 11 Oct 2025; early Sharpe was boosted by small size and airdrop hunters and fades as money grows
| 187 | Lighter docs, "Funding" page (same source as row 53) | how Lighter's hourly funding is computed | B | - | - | - | yes | section 6: hourly, base rate 0.01 % per 8 h (about 11 % a year paid by longs) when the premium is inside a small clamp; cap 4 %/h; basis for funding_gap_1_9.py
| 188 | BitMEX Research, "Q3 2025 Derivatives Report" (funding across venues) | how often each exchange's funding sits at the base rate, and its yearly average | B | - | live record | Q3 2025 | yes | section 6: BTC funding about 6.2 %/yr on Binance against 13.1 % on Hyperliquid; Binance at the base rate 31 % of the time, BitMEX 78 %; our Binance-based backtest may undercharge Lighter longs by 4-7 %/yr -> funding_gap_1_9.py and a 4b row
| 189 | mql5 forum, trend following on 27 CFD markets with swap included | a simple trend system before and after holding costs | C | yes (swap) | no | about 10 years | yes | support for the funding check: profitable before swap, flat or losing after; the crypto version of swap is funding
| 190 | Chen and Cai, "Optimal vs. Naive Diversification in the Cryptocurrencies Market" (arXiv 2501.12841) | mean-variance, minimum-variance and 1/N on BTC, ETH, XRP, LTC, 50 bp costs, last 30 % out of sample | B | yes (50 bp) | yes | 2015-2023 | no | support for our design: books built on forecast returns lost to 1/N out of sample (deep-learning means worst); only volatility timing beat 1/N, modestly; we size by volatility and never optimise on forecast returns
| 191 | Coinbase Institutional, "A systematic crypto trading strategy using perpetual futures" | BTC cash-and-carry: long spot, short perp, collect funding, up to 10x | C | no fees | no | not stated | no | background for the dropped carry trade (section 3e): about 40 % in a good year, warns funding turns negative and basis gaps can liquidate at high leverage; Lighter has no BTC spot, so not buildable there
| 192 | Survey, "Artificial Intelligence in Equity and Crypto Markets: Progress, Profitability Evidence, and the Limits of Automated Investing" (arXiv 2609.04917) | review of AI and machine-learning trading evidence | B | - | review | to 2026 | yes | support for keeping ML out of 1.9: finds no crypto AI strategy with persistent net-of-cost out-of-sample profit; warns about funding and liquidation being missing from last-price backtests and about search inflation (our luck bar)
| 193 | Bloomberg, "Crypto trend-following trade finds relief after sharp selloff" (27 Feb 2026) (same source as row 133) | how crypto trend funds did in the 2025-26 fall | C | net | live record | 2025-26 | yes | holdout expectation: choppy 2025 hurt trend funds ("violent swings erasing months of positioning"); XBTO's trend fund made +13.3 % in Jan 2026 while BTC fell over 10 %, mostly from going short in the last week. So in our bear holdout the long/short books should do better than long-only ones, and a weak 2025 alone is not proof of no edge
| 194 | CoinDesk, "Digital Assets: Quarterly Review and Outlook Q1" (Apr 2026) | market returns in Q1 2026 | C | - | - | Q1 2026 | yes | holdout context: BTC -22.1 % in the quarter (to $68,228), CoinDesk 20 -27.4 %; the holdout year is a bear year, as section 4c assumes
| 195 | Hansen, Kim and Kimbrough, "Periodicity in Cryptocurrency Volatility and Liquidity" (arXiv 2109.12142) | hour-of-day and day-of-week patterns in BTC and ETH volume, volatility and price impact | A- | - | - | 2019-2021 | yes | section 6 order timing: spikes in the first minute of each hour and at 0, 8, 16 UTC, quiet Saturdays, about 30 % more price impact on Binance in the East Asian night; an execution note, not a strategy
| 196 | Ebadollahyvahed and Umeorah, "Weekend Crypto Volatility and Monday Market Risk" (arXiv 2610.35702) | does weekend crypto volatility predict Monday stock, gold and bond volatility | B | - | yes (forecasts) | 2017-2026 | yes | not used: only after late 2023, forecasts volatility of other markets, no trading test; noted because weekend crypto risk now spills into Monday markets
| 197 | University of St. Gallen, "Survivorship and Delisting Bias in Cryptocurrency Markets" (2022, alexandria.unisg.ch) | how much dropping dead coins inflates crypto returns, 3,904 coins | A- | - | - | 2014-2021 | yes | reason for survivor_check_1_9.py: bias about 0.9 % a year for value-weighted books and about 62 % a year for equal-weighted books of all coins; our 20 big coins sit near the small end, but a long-only book on survivors still overstates
| 198 | Grobys, Sandretto and Äijö, "On survivor cryptocurrency momentum" (Finance Research Letters 92, 2026), via securities.io | momentum among surviving top coins | B | yes (frictions) | partly | 2017-2024 | no | support for dropping cross-sectional ranking (3e): equal-weight survivor momentum earned returns not different from zero; only 9 of the top 100 coins of Dec 2016 were still top 100 in 2024
| 199 | Man Group, "Crypto: too hot to handle?" (same source as row 109) | bitcoin scaled to a fixed 30 % volatility | B | - | partly | 2012-2024 | yes | support for our volatility targeting: about +0.4 Sharpe over holding bitcoin, whatever the half-life, and smaller left-tail losses; bitcoin's volatility range fell from 20-130 % (2010s) to 30-60 % (2020s)
| 200 | Johansson and Boyd, "Simple and Effective Portfolio Construction with Crypto Assets" (arXiv 2412.02654, Stanford) | risk parity and cash dilution to a volatility target with 10 % crypto | B | no costs | no | 2017-2024 | yes | background: simple risk-based sizing beat complex methods; crypto-only risk-parity book Sharpe 0.75 at 6 % volatility; not a strategy for us (needs stocks), but backs sizing by risk instead of forecasts
| 201 | Ilmanen, "Investing Amid Low Expected Returns" (Wiley 2022), AQR book excerpt | long-run style premia and how investors use them | A- | before costs | yes (long history) | 1926-2020 | no | section 1: trend Sharpe 0.89 before costs and fees at about 5 % volatility, best of the styles; warns that known ideas earn less going forward and that chasing recent winners likely does worse than sticking with one mediocre strategy; reason for "keep a pass through its bad months"
| 202 | Advisor Perspectives review of Ilmanen's book (Apr 2022) | the same book, reviewer's summary | C | - | - | - | no | same source as the row above; adds that investors behave like momentum traders at the very horizon where things reverse, so they quit strategies after a few bad years, just before they recover
| 203 | Lighter docs, "Liquidations & LLP (Insurance Fund)" | margin levels, partial and full liquidation, auto-deleveraging | B | - | - | - | yes | section 6: orders cancelled and positions closed below maintenance margin with up to 1 % fee to the LLP; LLP takes over below close-out; auto-deleveraging after that; matches our engine's wipe-out check closely enough at about 1x
| 204 | BitMEX Research, "Q2 Derivatives Report: 3 Sources of Funding Rate Alpha" (2026) | why funding differs by exchange, 2023-2026 | B | - | live record | 2023-2026 | yes | section 6: BTC funding about 14.6 %/yr on Hyperliquid against 7.4 % on Binance, Hyperliquid higher in 95 % of 90-day windows (ETH gap +5.3 %); on-chain venues with a retail crowd pay more, so Lighter longs likely do too; supports funding_gap_1_9.py
| 205 | DeFi Rate, perp funding snapshot (22 Oct 2026) | funding across venues at one moment | D | - | - | one moment | yes | one snapshot: BTC +10.9 %/yr (the base rate) on Hyperliquid and OKX, +21.9 % on Kraken; Lighter not listed; confirms on-chain venues often sit exactly at the base rate
| 206 | Wiecki, Campbell, Lent and Stauth (Quantopian), "All that Glitters Is Not Gold" (SSRN 2745220), via Quantpedia and CXO Advisory | backtest against live paper results of 888 trading algorithms | A- | as run | yes (live paper) | 2010-2016 | yes | support for our luck bar, holdout and "pass goes to paper first": backtest Sharpe explained under 2.5 % of live Sharpe (R² < 0.025); the more backtests an author ran, the bigger the live shortfall; the last in-sample year predicted best, and volatility and drawdown carried information that Sharpe did not
| 207 | Automated Trading Strategies (Substack), "Last Mudder Report of 2024" | 3-month forward test of about 60 futures strategy variants on simulated accounts | D | partly | yes (forward) | Q4 2024 | no | background only: stock-index futures, mostly paywalled; profit factor 1.32 over 1,765 trades; shows forward-testing many variants at once, the same luck problem our luck bar handles
| 208 | "Risk Premia in the Bitcoin Market" (arXiv 2410.15195) | bitcoin variance risk premium from Deribit options | B | - | no | 2017-2022 | no | background: implied variance sits well above realized (premium about 0.14 a year vs about 0.02 for the S&P 500), but no return-prediction or trading test; selling it needs options, not Lighter perps; dropped
| 209 | Bitcoin and Google Trends attention (arXiv 2106.07104), abstract | search interest and BTC returns and volatility | C | - | no | - | no | dropped: two-way link lasting up to 6 days, and volatility drives searches more than searches drive price; no out-of-sample trading test
| 210 | Kang, "Trading bitcoin with on-chain data" (HKUST student project, 2022) | about 30 CryptoQuant on-chain indicators with Bollinger rules | C | no | yes (short) | 2017-2022 | no | dropped on-chain: average Sharpe -0.32 out of sample before costs, MVRV -1.17, SOPR -0.77; the few winners are what many tries produce by chance; data is paid
| 211 | Sanhueza, doctoral thesis (Universidad Diego Portales, 2026) | 141 predictors of bitcoin returns, in and out of sample | A- | partly | yes | to 2025 | no | support for 3a: MVRV not significant even in-sample (R² 0.07-0.71 %); 4 of 141 beat a random walk consistently; an aggregate trend factor was best (out-of-sample R² 0.13 % at 1 day to 0.70 % at 28 days), with its gains mostly in downturns
| 212 | "Time-series momentum in cryptocurrency markets: a pre and post spot bitcoin ETF analysis" (Zenodo 19671502, 2026) | volatility-scaled 12-month TSMOM on BTC, ETH, ETFs, gold, SPY | B- | no | no (split) | 2018-2026 | yes | mild support for 3a: Sharpe 0.82 before the ETFs and 1.22 after (difference not significant, p 0.58), gross of costs; it led buy and hold by about 21 % after the ETFs, mainly by stepping aside in falls
| 213 | andreaisabelmontana/time-series-momentum-rebuild (GitHub Pages) | TSMOM rebuild with Sharpe 2.58 | D | - | no | - | no | ignored: the headline Sharpe comes from synthetic data built to trend, as the page itself says; the same trap as testing on our own fake data
| 214 | cryptoquantix.github.io strategies page (same source as row 181) | BTC 200-day trend, ETH breakout, funding-squeeze short | D | not stated | not stated | 2022-2026 | no | ignored: Sharpe 2.14 and +490 % with no costs, no stated test method and tables that contradict each other (a long-only model with a short column); a sales page, not evidence
| 215 | github azuzxx9-jpg/quant-trade-system-v1 | trend plus pullback book on 6 big coins with walk-forward | C | not stated | yes (9 windows) | 2021-2026 | yes | lesson, not a strategy: +185 % on the full backtest, but the median walk-forward window made -0.10 % and 2022 was flat; a full-period number can hide that most unseen windows earn nothing, which is why our gate also counts 90-day windows that were up
| 216 | github breaded-xyz/alphavec (via awesome.ecosyste.ms) | backtester for perpetual futures from a table of weights | B | yes (fees, slippage, funding) | - | - | no | support for our engine's design: same weights-in idea, charges funding and drops orders below a minimum size, as portfolio_lab and forward_1_9 do; reports no strategy results, so nothing to test
| 217 | NautilusTrader, Lighter integration guide (nautilustrader.io, Dec 2026) | open-source trading framework's Lighter adapter | A- | - | - | 2026 | no | facts for a later live phase (section 6): Standard account 60 REST and 60 order transactions a minute in one bucket, 30 open orders per market, key slots 4-254, keys can do some withdrawal steps; daily books are far below the limits
| 218 | elliottech/lighter-python (official SDK, GitHub, found by search) | Lighter's own Python client and examples | B | - | - | 2026 | no | noted only: the official client a live phase would use; not installed or run in 1.9 (paper only), and no third-party Lighter bot repo was trusted
| 219 | Brook Miles, "Backtesting Traps" (freqtrade notes, 2021) | ten ways a freqtrade backtest lies | B | - | - | - | no | support for our checks: same-candle exits, tight trailing stops (+2,506 % in 11 days on 1h candles) and many tiny wins are fill illusions; our books trade once a day at the close with costs, and delay_check_1_9.py now also tests a one-day delay
| 220 | TrendRider, "Crypto trading bot profitability: real numbers" (dev.to, 2026) | freqtrade bot on Bybit, 15 pairs | D | unclear | no (backtest) | ~6 months | no | ignored: 67.9 % win rate and 1.42 % drawdown are backtest only, fees unclear, written by the seller of the system
| 221 | Carver, "How much risk should we take?" (qoppac blog, Mar 2020) | yearly risk target from expected Sharpe | C | - | - | - | yes | support for 20 % volatility and against forcing 5x: risk target = half of Kelly; 12 % for a new trader with a simple system (Sharpe about 0.24), 10-30 % for most professionals, 100 %+ "madness"
| 222 | CMC Markets Opto, "Trader tales: Robert Carver's Leveraged Trading" (book excerpt) | introduction and chapter 1 of the book | C | - | - | - | no | background only: the excerpt covers data and costs (keep tools cheap); no risk or Sharpe numbers in it
| 223 | ChainCatcher via KuCoin news, "Bitcoin annualized volatility drops to 46 %, but extreme days exceed 2018 bear market" (Oct 2026) | BTC volatility and 3-sigma days | C | - | - | 2018-2026 | yes | facts for sizing: BTC yearly volatility about 46-47 % since 2024 (84 % in 2018), yet 10 three-sigma days in 2026 vs 8 in all of 2018; 5x BTC is about 230 % volatility, and tails stay fat
| 224 | Alternatives Watch, "Trend following hedge funds loss in H1" (Jul 2025), opening paragraph (rest paywalled) | SG Trend Index first half of 2025 | C | after fees | live | 2025 | yes | section 1: big trend funds lost 10.48 % in H1 2025 in sideways markets, wiping out 2024's +2.6 %
| 225 | Top Traders Unplugged, "Trend following performance report, April 2026" | SG Trend Index and trend fund returns | C | after fees | live | 2025-2026 | yes | section 1: SG Trend Index +10.13 % for 2026 by April, +24.37 % over 12 months, worst drawdown since launch -20.61 %; the bad 2025 stretch was followed by a strong recovery
| 226 | "Time Series and Cross Sectional Momentum in the Cryptocurrency Market with IA" (AUT/ACFR), read again in full (same source as row 82) | the paper's own TSMOM rule: value-weighted index, long when its 28-day return is in the top third of its history, 5-day hold | B+ | yes | partly | 2013-23 | yes | showed our H5 was only a per-coin variant; added **H5b** `tsmom_index_28_5`, the paper's own rule (Sharpe 1.51 after 15 bp, lookback/hold picked in-sample), fixed before any real result
| 227 | Guidolin and Ionta, "Predictive sorting of cryptocurrencies based on fundamentals and sentiment" (JIFMIM 2026) (same source as row 166) | users, hashrate, Google search and momentum as predictors, 40 coins, weekly, out of sample | B | no | no | 2015-2025 | yes | momentum helped only early in the sample, then fell below the plain-average benchmark; long/short on it Sharpe -0.02 and -0.06 a week. Warning for cross-sectional momentum, not about trend timing; confirms dropping on-chain and Google signals
| 228 | Crypto Briefing, "Bitcoin's bear market becomes the longest in its history" (8 Dec 2026) | BTC from about $126,200 (6 Oct 2025) to intraday lows near $40,800 (5-8 Dec 2026), nine weekly losses in a row, -22.8 % in two days | C | - | - | 2025-26 | yes | the real holdout ends in a crash; long-only books should be in cash, short books are the only ones that can earn in it
| 229 | CoinEdition, "Bitcoin's 2026 crypto recap" (9 Dec 2026) | 2026 month by month: Jan -10 %, Feb -15 %, Aug +25 %, Oct -7 %, Nov -23 %, Dec about -28 %; about -46 % for the year | C | - | - | 2026 | yes | matches the shape planted in bear_stress_1_9.py; the August rally is the long/short books' worst stretch
| 230 | Tadi and Kortchemski, "Evaluation of dynamic cointegration-based pairs trading strategy in the cryptocurrency market" (arXiv 2109.10662) | cointegrated pairs on BitMEX, minute data, weekly re-pick, half-life from an OU fit | C | yes (0.075 % taker, maker rebate) | partly | Sep 2018-Oct 2019 | yes, but 39 weeks only | Sharpe 6.6-7.9 and 14-17 %/month on minute bars in one year with maker rebates: a figure that high over 39 weeks usually means the fills are too kind (orders assumed filled at the quote), not a real edge; pairs stay dropped (our 1.8 test -0.25)
| 231 | van den Broek, "Cointegration-based pairs trading framework with application to the cryptocurrency market" (Erasmus thesis, 2018) | Engle-Granger pairs on 34 coins, daily | D | no | no | 60 days | yes | 31 of 952 pairs cointegrated, 4 picked by hand, 1-3 trades each, no costs; no evidence for pairs
| 232 | CXO Advisory, bitcoin by day of the week (2025) | average return by weekday, Sep 2014-Jul 2025, gross | C | no | no | 2014-25 | yes | "Monday strongest", but the gaps are small next to daily swings and change from year to year; descriptive only, not tested as a trade; no weekday rule added
| 233 | Mourey, Shahrour, Soiman, "A crypto-stock weekend effect" (Finance Research Letters 86, 2025) | weekend crypto falls predict Monday stock falls | B | - | - | to 2025 | partly (abstract) | crypto to stocks, not a crypto signal; nothing to trade on Lighter
| 234 | Jia, Moallemi, Wang, Zeng, "Who loses and why? Market microstructure of perpetual futures" (AFT 2026, extended abstract) | every Hyperliquid trade, Mar 2025-Jun 2026, 10 busiest perps | A- | yes (fees) | - | 15 months | partly (abstract) | front-end (mostly retail) traders lost about $1.11 billion, market makers +$208 million, algorithm takers about even; losses from crossing the spread and from liquidations; added to section 6 under the 5x answer
| 235 | mql5 blog, "Day trading crypto futures at 10x and 20x: 17 versions, all lost 97 % or more" (2026) | 1-hour and 4-hour breakouts on 10 Binance perps, 2020-2026, 0.05 % taker plus funding | C | yes | no | 6 years | yes | written by a seller of trading tools; 1-hour day trade -99.8 % at 10x/20x; 4-hour at 1 % risk survived but had an 80 % worst drop on unseen coins; supports risk-based sizing and keeping the 5x minimum question open
| 236 | Bloomberg, "Crypto trend-following trade finds relief after sharp selloff" (27 Feb 2026, summary only) (same source as row 133) | real crypto trend funds through 2025 and Jan 2026 | C | yes (real fund) | yes | 2025-26 | partly (summary) | choppy 2025 hurt trend funds; XBTO's trend fund +13.3 % in Jan 2026, more than 7 points in the last days of January, from switching short; real-money support for H2/H7 in a crash and for expecting a bad choppy year first
| 237 | TradingView and etfdb pages on Bitwise BTOP (Trendwise BTC/ETH and Treasuries rotation ETF) | long or Treasuries on a 10/20-day EMA signal on bitcoin, equal BTC and ETH futures | C | yes (0.89 % fee, real fund) | yes | Oct 2023-May 2026 | yes | price -45 % over one year (page undated) and the fund was delisted on 21 May 2026; a fast long-or-cash trend rule still lost badly in real money, so long-only trend is not automatically safe in a choppy bear market
| 238 | github abailey81/Crypto-Statistical-Arbitrage (README) | altcoin cointegration pairs with an ML filter, and BTC funding/basis/calendar trades | D | partly (0.20 % per 4-leg trip; none stated for the BTC part) | one split, Jul 2023-Dec 2024 | 3 years | yes | ignored: BTC part claims Sharpe 5.81, 95 % win rate, 0.89 % worst drop over 44,652 trades at 1x with no costs stated, which looks like look-ahead or free fills; pairs part only 127 trades; one train/test split called walk-forward
| 239 | Coinmonks (Medium), "What's vol got to do with it? Volatility management for cryptocurrency HODLers" (2021) | 25 % volatility target on BTC and on random 5-coin books, 90-day volatility, monthly | C | no | partly | 2015-2021 | yes | about the same return as holding with "more than 3X the Sharpe" and a third of the drawdowns; no costs, small sample; supports the engine's volatility target, adds no new test
| 240 | Landi, "Portfolio optimization with dominant cryptocurrencies" (Padua master thesis, 2025) | minimum variance, max Sharpe, risk parity and others, crypto plus ETFs | C | yes (chapter 6) | yes | 2015-2023 | results not read (page cut) | abstract only: risk-based rules hold up better than return-seeking ones; no numbers seen, so it supports nothing here
| 241 | Shortform summary of Van Tharp, "Trade Your Way to Financial Freedom" (book) | expectancy in R-multiples, "expectunity", percent-risk sizing | C | - | - | - | yes (summary) | support for sizing from the stop (risk a fixed share per trade) as in 1.7; the book's point that a small edge traded often can beat a big edge traded rarely is the reason the bot counts trades, not only Sharpe
| 242 | TraderLion, "R and R-multiples" | R from the stop, expectancy as mean R, size from a shuffled-trade Monte Carlo | C | - | - | - | yes | same method as our Monte Carlo sizing: its example (worst shuffled drop -31R, 30 % limit) gives under 1 % risk per trade, in line with 1.5's 0.5-1 % passes; assumes one trade at a time, which a 20-coin book is not
| 243 | Kaufman, "Trading Systems and Methods" (Wiley, 6th ed.), chapter 8 "Trend Systems" (preview only) | trend rules and choosing their speed | B | - | - | - | partly (preview) | background only: a trend system should work across many markets and conditions, the reason H1 averages 9 lookbacks and H7 4 speeds instead of picking one; no test numbers visible
| 244 | Kubo Evans, "Profitability and risk of market timing strategies using passively managed funds" (Swansea PhD thesis, 2021) | moving-average timing, 5 to 450 days, on stock index funds | C | partly | - | up to 21 years | partly | not crypto; no data-snooping correction seen; adds nothing for 1.9
| 245 | github andreaambrosio/hype-backtesting (README) | 9 strategies on 90 days of Hyperliquid hourly data and 1 year of US stocks | D | said to be built in, not stated | no | 90 days | yes | ignored: no holdout, 1 to 30 trades for several strategies, and numbers that contradict each other (+11.6 % return with profit factor 0.50)
| 246 | Bot LAB (dev.to), "Hyperliquid trading bot: what to backtest first" (2026) | a checklist: net of fees, slippage from depth, funding, out-of-sample, versions tried, liquidation | C | - | - | - | yes | written by a seller of bot audits; every item is already in 1.9 (costs per coin, 2x costs, walk-forward, holdout, luck bar, wipe-out check); its own paper bots at 73-75 % win rates are called too small to judge, which is the right call
| 247 | github richkuo/go-trader (README) | Go and Python trading system for 8 venues, 50+ strategies | C | fee settings only | - | - | yes | no results at all; useful design for a later live bot: account-wide kill switch at a set drop (25 % default), per-strategy breakers, live and paper risk kept apart, keys only from environment variables, status page bound to the local machine
| 248 | Decrypt, Apr 2026, "66-day negative funding streak" (K33, Vetle Lund) | BTC 30-day average funding below zero for 66 days, longest this decade; shorts paid about 12 %/yr carry while open interest rose | D | - | - | 2026 | - | context for 4c: in the holdout, shorts paid funding for months; the engine already charges funding per coin, so long/short books carry this cost |
| 249 | KuCoin repost of CoinEdition, 30 Apr 2026, "funding negative for 47 days" | -0.005 % per 8 h (about -5.5 %/yr), 47 days to 26 Apr 2026; venue not named | D | - | - | 2026 | - | context only: the two articles disagree on size (5.5 % vs 12 %/yr), so check funding on the laptop data before trusting either |
| 250 | arXiv 2606.04574, Lebiedź and Ślepaczuk (Warsaw), Oct 2026: PPO-LSTM on top of cointegrated crypto pairs | Binance perps 1h, 2024 tuned, 2025 test, 0.05 % fee; RL beat its own rule baseline in 4 of 5 seeds, bootstrap p about 0.06 (not significant); funding, spreads and delay not modelled; 10x leverage; drop of 35 % with the risk layer, 65 % without; their plain rule-based pairs baseline made 30 %/yr in 2025 (BTC -6 %) but with a Sortino of only 0.54 at 10x. Their best RL run (one seed) fell from 447 %/yr at zero cost to 63 %/yr at 0.10 % per trade, so a fast strategy lives or dies on slippage even on a zero-fee exchange | B | partly | yes | 2024-25 | partly | drop: not significant, ignores funding, one test year; the risk layer did more than the RL |
| 251 | arXiv 2209.05559, Gort, Liu and others (FinRL team), 2022: deep RL crypto with an overfitting test | 10 coins, 5-min, 3 months tuned, 2 months tested (May-June 2022 crash), 0.3 % fee; agents with lower probability of overfitting did better | B | yes | yes | 2022 | no | support for our luck check (same idea as PBO, row on Bailey); the strategy itself: drop, 2-month test |
| 252 | Digital Finance 2025, Agakishiev, Härdle and others: LSTM regime forecast + PPO agent on CRIX | three regimes (low vol, high vol, distress); no costs; authors: "for out-of-sample data, an improvement could not be detected" | A | no | yes | 2015-22 | no | drop: regime forecasting added nothing out of sample; matches our 1.9 regime filter as a guard only |
| 253 | GitHub nkaz001/hftbacktest (docs read) | tick-level market-making backtester: rebuilds the full order book from L2/L3 feeds, models queue position and order delay; examples only, no results | C | n/a | n/a | - | - | 2.0+ idea only: the Hyperliquid study found market makers were the group that earned; testing that needs order-book tick data we don't have and queue modelling like this; not for 1.9 |
| 254 | Alpha Architect summary of Cederburg, O'Doherty, Wang and Yan (JFE), "On the performance of volatility-managed portfolios" | 103 equity strategies (JFE 2020, paper itself also read): in real time only 45 of 103 improved Sharpe and 31 of 103 the risk-adjusted return, because the scaling fitted on the past shifted; momentum held up best (8 of 9 improved) | A | n/a | yes | stocks | partly | keeps our sizing simple: a fixed 20 % target, never a fitted scaling factor; volatility scaling is kept for trend books only, where it held up |
| 255 | Robot Wealth "Index of Strategies" (crypto part) | 13 crypto strategies: perp basis, broad and extreme carry, trend+momentum ("YOLO", now on Hyperliquid), seasonality, short-term reversal ("real but weak", not profitable alone), others retired with FTX | D | - | - | - | - | context: a working trader shop runs trend+momentum and carry, retired most one-off trades, and calls reversal too weak; same list we tested; no numbers on the page |
| 256 | Elm Wealth (Haghani and White), 4 Aug 2026, "Perpetual futures: mechanics, history and purpose" | Binance BTC perp funding averaged about 14 %/yr over six years (36 % in 2021, 4 % in 2022), about 3x CME's financing cost; 0.01 %/8 h base rate is about 11.6 %/yr by design; insurance funds are not deposit insurance | C | - | - | 2020-26 | - | important for the 5x minimum: a long held for weeks pays funding on the full position, so at 5x it is about 5 x 14 % = 70 %/yr of the account in an average year; the engine already charges this, which is one reason long-held leveraged longs look bad |
| 257 | Kevin Davey, "Building Winning Algorithmic Trading Systems" (Wiley 2014; table of contents and opening chapters) and IBKR Campus interview "It's all about process" | his estimate: 80-90 % of traders lose and over 90 % of systems for sale are junk; his own early tests used 10-20 trades, which he calls a mistake; goals first, simple ideas, one-shot walk-forward test (no changes after), Monte Carlo of trades, then 6 to 12 months of paper "incubation" before money; keeps about 20 of 200 strategies live | C | n/a | yes | futures | - | support for our process: paper first, test once, no edits after seeing results; his 6-12 month incubation is longer than our forward tests have run (days), so no 1.9 result is ready for money yet; his monthly rotation between strategies goes against Ilmanen and SG (rows on switching), we keep the slower rule |
| 258 | Mendeley Data, Kasinski, 1 Oct 2025, "Digital asset funding rates as a distinct risk factor" | BTC/ETH cash-and-carry (own spot, short perp), Binance 2020-2025: about 10.6 %/yr at 1.5 % volatility after 57 bp custody and 10 bp trades; 13.6 % before FTX, 8.1 % after; no holdout, ends Aug 2025 | C | yes | no | 2020-25 | partly | background for 3e carry: the safe version is real but shrinking and needs a spot leg Lighter doesn't list for BTC; 2026's negative funding streaks would have cost it |
| 259 | NOVA SBE master thesis (Bumann, Dec 2025): trend vs machine learning in commodity futures | 1985-2025, test from 1997, no costs: simple linear models on past returns beat 12-month trend (Sharpe 0.84 vs 0.44) and beat the fancier ML; most of the gain was known factors | B | no | yes | commodities | - | background only (not crypto, no costs): supports blending several trend speeds (Carver, H7) over a single 12-month rule, and simple models over complex ones |
| 260 | arXiv 1612.02985, Maier-Paape (RWTH Aachen) 2016, "Risk averse fractional trading using the current drawdown" | Kelly and Vince's optimal f maximise long-run growth but ignore drawdown, giving "tremendous drawdowns"; proposes sizing on the current drawdown, a risk-of-ruin limit, or diversification | B | n/a | n/a | theory | - | support for sizing well below Kelly (section 6: 20 % volatility is about a quarter Kelly); no numbers in the part read |
| 261 | arXiv 2011.03741, Koki, Leonardos and Piliouras 2020: Bayesian hidden Markov models for BTC, ETH, XRP | 4-state HMM with predictors forecast next-day returns better than a random walk (BTC score 1.78 vs 1.98) on only 30 test days; no trading rule, costs or Sharpe | B | no | 30 days | 2014-19 | no | drop: forecast accuracy on 30 days is not a trading edge; adds to 3e regime and ML row |
| 262 | ECGI, Gornall, Rinaldi and Xiao, Mar 2025, "Funding payments crisis-proofed bitcoin's perpetual futures" | small frequent funding keeps perps near spot, cut noise-trader risk and cut drawdowns of common arbitrage trades by more than half | A | - | - | - | - | background for section 6: funding is the price of keeping the perp near spot, so it is a cost to plan for, not an edge by itself |
| 263 | Preprints.org 202603.0831, Malekinezhad and Rafati (Debrecen), Mar 2026: Markov and hidden Markov regimes for bitcoin 2024-2026 | 3-state HMM on 4-hour BTC fits better than 2 states; regimes last about 4 to 6 days; no trading rule, costs or returns; much of the analysis written as what "would be" found | D | no | no | 2024-26 | no | drop: model fit only, not peer reviewed; regimes of 4-6 days are too short for our daily books to use |
| 264 | Ledger N3XT research (Dev, TUM Blockchain Club), Sep 2026, "Keep the carry, hedge the tail: funding-rate options" | Bybit 7.3 years: funding negative 18 % of the time and runs persist (next payment negative about 50 % after a negative one); worst 1 % of 30-day windows cost shorts about 3.7 % of position size; 99th percentile 0.6 % on Binance, 2.7 % Deribit, 7.5 % BitMEX | C | - | - | 2018-26 | - | section 6: funding tail risk differs a lot by venue, so Binance history can understate Lighter's; supports running funding_gap_1_9.py before trusting any short-heavy book |
| 265 | Cornell (Ruan and Streltsov), Feb 2025, "Perpetual futures contracts and crypto market quality" | perps are 93 % of crypto derivatives trading; when Huobi stopped perps after China's 2021 ban, volume and trading costs both fell; leverage brings informed traders, market makers widen spreads | B | - | - | 2021 | - | background: perps are more liquid but costlier to hold; a slow small trader pays the spread and funding that the faster informed traders set |
| 266 | Ruggiero, "The truth about money management", Futures magazine Aug 2004 (PDF) | pros risk 1-3 % of capital a trade; optimal f calls for too much size and swings with the biggest past loss; a trader aiming to maximise money should expect 40-60 % drops; "five sigma" days happen far more often than theory says | C | n/a | n/a | futures | - | support: the user's 2 % risk a trade sits inside the pro range; drops of 40 %+ are what maximising costs, which clashes with "protect money first"; fat tails are why sizing stays under Kelly |
| 267 | KTH master thesis, Datye 2012, "Money management principles for mechanical traders" | Donchian trend on corn and cotton futures 1959-2010: growth-optimal sizing had a 91 % worst drop; at 0.3 of it a 43 % drop (70 % chance of passing -40 %); at 0.1 of it a 17 % drop and almost no chance of -40 %, but 6x instead of 6,183x; underestimating losses is the dangerous error | B | n/a | yes | futures | - | support for section 6 sizing: with "protect money first", the right size is a small fraction of growth-optimal; same shape as our 5x table |
| 268 | arXiv 2402.05272, Shu, Yu and Mulvey (Princeton) 2024: statistical jump model regime switching | in or out of stock indexes 1990-2023 out of sample, 10 bp costs and a 1-day delay: worst drop roughly halved (S&P -55 % to -27 %, Nikkei -79 % to -45 %), Sharpe up 0.14 to 0.20, return up 1-4 %/yr; jump model beat the hidden Markov model | A | yes | yes | stocks | partly | support for H3's purpose: a regime switch mostly cuts drawdowns, it adds little return; stocks, not crypto, so only the shape carries over |
| 269 | arXiv 2407.15236, Inzirillo (CREST-ENSAE) 2024: switching RNNs for bitcoin bull/bear regimes | three neural nets, test Sharpe from -0.81 to +0.91 depending on the net; no costs, no buy-and-hold, test dates not given | B | no | partly | not stated | no | drop: the spread across near-identical nets (-0.81 to +0.91) is the luck problem in one table; adds to 3e ML row |
| 270 | MPRA 90682, Chappell (Birkbeck) 2018: Markov switching volatility regimes in bitcoin | 2 to 7 regime models on 2014-2018 daily BTC; 5 regimes fit best, 6-7 overfit; volatility clusters and jumps; no trading test | B | n/a | no | 2014-18 | - | background: volatility comes in lasting clusters, which is why sizing by recent volatility (all 1.9 books) makes sense; not a trading signal |
| 271 | Wang and Yan, J. Banking and Finance 2021, "Downside risk and the performance of volatility-managed portfolios" | scaling by downside volatility (only the falling days) beat scaling by total volatility in real time: Sharpe up for 70 of 103 equity strategies vs 45 for total volatility; gains shrink with high trading costs | A | partly | yes | stocks | - | 2.0 idea, not tested in 1.9 (list fixed before the run): size the trend books on downside volatility; needs its own pre-registered test on crypto |
| 272 | arXiv 2004.06985, Sadighian (SESAMm) 2020: deep RL market making on BitMEX | 1-second order book, 8 days training, 1 month test; only 15-23 of 84 setups made money; best 17.6 % vs buy-and-hold 16.3 %; one 5 % drop in 200 seconds cost every setup 5-10 %; relied on BitMEX's maker rebate | B | yes | 1 month | 2020 | no | drop and 2.0 note: market making depended on a maker rebate Lighter doesn't pay, and one fast crash wiped the gains |
| 273 | Erasmus master thesis, Gianfranceschi 2024, "Volatility timing using forecasted realized variance" | US equity factors 1976-2022, costs included: fancier volatility forecasts (HAR, machine-learning stacking) did not beat the unmanaged factors after costs | B | yes | yes | stocks | - | support for keeping the simple 30-day volatility estimate; a better forecast is not where the money is |
| 274 | Erasmus bachelor thesis, Barto 2019, "Various volatility-managed portfolios and their performance" | 8 equity factors, no costs: out of sample, volatility management did not beat unmanaged in general, but momentum improved clearly (Sharpe 0.93 vs 0.49) | C | no | yes | stocks | - | same pattern as Cederburg and Wang-Yan: volatility sizing helps momentum and trend most, which is where 1.9 uses it |
| 275 | Católica Portugal dissertation, Ferreira, "Volatility-managed portfolios: insights from 153 factors in global markets" | 153 factors, US, developed and emerging, to 2023, no costs: in sample volatility scaling helps, out of sample the Sharpe gain is near 0 or negative in most windows; momentum helped most | C | no | yes | stocks | - | fourth source with the same pattern: volatility sizing is for risk control in trend books, not an edge of its own |
| 276 | DeMiguel, Martín-Utrera and Uppal, Journal of Finance 2024, "A multifactor perspective on volatility-managed portfolios" | cutting all nine factors together when market volatility rises beat the fixed mix out of sample after costs: Sharpe 1.06 vs 0.94 (13 % better, p 0.006); much of the gain is from netting trades across factors | A | yes | yes | stocks | - | support for H7 / BIG MIX style: size the whole book on one volatility measure and net trades across strategies, rather than time each strategy alone |
| 277 | arXiv 1909.10957, Koki, Leonardos and Piliouras (about 2020): hidden states in bitcoin and ether prices | 2-state Bayesian HMM with macro and blockchain inputs, in-sample only; for ETH "does not mark a well defined hidden process"; no trading test | B | no | no | 2014-19 | no | drop: in-sample description only; adds to 3e regime row |
| 278 | arXiv 2608.29025, Kumar (VNIT Nagpur), Aug 2026: deep hedging of bitcoin options with costs | neural hedgers lost to every classic method and traded almost every step; a simple no-trade band cut costs significantly (2.5 trades vs about 20 an episode) | B | yes (5 bp) | yes | 2023-24 | partly | support for the trade buffer in Carver's book (H7): don't trade small changes; another case where the neural net lost to a simple rule |
| 279 | Digital Finance 2023, Cortese, Kolm and Lindström: sparse statistical jump model for crypto regimes | 5 coins 2018-2022: 3 regimes (bull, neutral, bear) lasting about 16-27 days on average, 19 of 409 features kept; no trading test, no costs | A | no | no | 2018-22 | no | background: crypto regimes last weeks, long enough for daily trend books to follow; no evidence that predicting them pays |
| 280 | Erasmus master thesis, Becker 2022, "Active trading in cryptocurrency markets: momentum vs machine learning" | hourly BTC, ETH, LTC, NEO 2017-2021: simple RL Sharpe 1.5-2.4 vs EMA trend 1.1-1.5 vs buy-and-hold 0.6-0.9; RL made 9,000-14,500 trades, EMA 1-364; net-of-fee returns not shown | C | unclear | yes | 2017-21 | no | drop the RL part: tens of thousands of trades with fees not shown, in a bull run; keep the plain fact that even simple EMA trend beat holding with smaller drops in that period |
| 281 | SSRN 4138685, Fracassi and Kogan 2021, "Pure momentum in cryptocurrency markets" | Coinbase hourly 2018-21: the 24-hour price shown on exchanges moves mechanically each hour and traders react; hourly long-short Sharpe 3.5 before costs, but the authors say it "becomes unprofitable once commissions and price impact are taken into account" (about 4.9 % a day in fees) | A | no | no | 2018-21 | yes | drop: a real effect that costs eat; another hourly reversal-type edge for 3e |
| 282 | Sussex repository record of Tzouvanas, Kizys and Tsend-Ayush (Economics Letters) | abstract only | B | - | - | - | - | same source as row 86 |
| 283 | SSRN 4124576, "An investor's guide to crypto" (2022, abstract page; authors not shown on the page read) | volatility targeting "effective at controlling risk", trend following "performed well"; only 2017-on data treated as representative; correlation with stocks rises in sell-offs | B | - | - | 2017-22 | - | support for 3a and the volatility target; crypto is no hedge in a crash, so the bot's money should be money the user can lose |
| 284 | SSRN 4666898, "Cryptocurrencies: stylized facts and risk based momentum investing" | page failed to load (not read) | - | - | - | - | - | not read |
| 285 | SSRN 2949379, Rohrbach, Suremann and Osterrieder 2017/2019, "Momentum and trend following trading strategies for currencies revisited" (abstract) | trend works better on more volatile currencies; emerging currencies and crypto beat G10; for crypto they preferred cross-sectional over time-series | B | - | - | to 2017 | - | weak and dated; its crypto preference for cross-sectional momentum is contradicted by later work and our 1.8 holdout (-0.67) |
| 286 | ScienceDirect S1544612321004116, "Low-volatility strategies for highly liquid cryptocurrencies" | site blocks automated reading (not read) | - | - | - | - | - | not read |
| 287 | Baz, Granger, Harvey, Le Roux and Rattray 2015, "Dissecting investment strategies in the cross section and time series" (CME PDF) | 87 futures and FX markets 1990-2015, no costs: momentum Sharpe 0.96 as time-series vs 0.42 as cross-sectional (more than doubles); carry about equal both ways; value better cross-sectional | A | no | yes | multi-asset | yes | support for 1.9's choice of time-series trend (H1-H7) over ranking coins against each other; matches our 1.8 result (cross-sectional holdout -0.67) |
| 288 | Nguyen and Chan 2024, "Cryptocurrency trading: a systematic mapping study" (IJIM Data Insights) | 622 crypto trading papers mapped; transaction fees were among the most under-used inputs in trading models | B | - | - | to 2022 | - | support for the experienced trader's filter: most published crypto trading models ignore fees, so a pre-cost result is the norm, not the exception |
| 289 | Gatev, Goetzmann and Rouwenhorst, RFS 2006, "Pairs trading" (OUP abstract page and tradingstrategy.ai paper list) | US stocks 1962-2002: about 11 %/yr excess before costs, much less after; the classic pairs rule | A | partly | yes | stocks | yes | background for the dropped pairs idea (3e): the original evidence is on stocks and old; our 1.8 crypto pairs test -0.25 |
| 290 | EconStor PDF of Krauss 2017, "Statistical arbitrage pairs trading strategies: review and outlook" | bot-check page (Anubis), not bypassed; not read | - | - | - | - | - | not read |
| 291 | Sun (Univ. Warsaw WP 2025-19), "A survey of statistical arbitrage pairs trading with non-ML methods, 2016-2023" (abstract) | 100+ papers in five method groups; abstract gives no profit or cost findings | C | - | - | 2016-23 | - | context only |
| 292 | arXiv 2412.11432, Long and Xiao, Dec 2024: deep learning on factor residuals (withdrawn) | out-of-sample Sharpe "occasionally exceeding 10" on US stocks; withdrawn after the authors found a mistake in which stocks were included | B | no | yes | stocks | - | a textbook warning: a Sharpe of 10 is a bug until proven otherwise; this is why every 1.9 pass is recomputed by a second, plain engine |
| 293 | arXiv 2510.11616, Epstein, Wang, Choi and Pelger, Oct 2025, "Attention factors for statistical arbitrage" | learned factors from company data plus a sequence model on US large stocks, 24 years: Sharpe 2.3 after costs | A | yes | yes | stocks | - | not usable: needs company fundamentals and hundreds of stocks; crypto has neither; context for why stock stat-arb results don't carry over |
| 294 | arXiv 2402.08233, Krause and Calliess 2024: end-to-end stat-arb autoencoder (abstract; result per tradingstrategy.ai list) | US stocks, neural policy trained on risk-adjusted return; best Sharpe 1.81 before costs with high turnover | B | no | partly | stocks | - | not usable here (stocks, pre-cost, high turnover) |
| 295 | Robot Wealth RW Pro posts: "YOLO review" (Jun 2025) and "Investigating crypto reversal effects" (Apr 2024), and its course lesson on crypto seasonality | paywalled (members only), not read; not paid for | - | - | - | - | - | not read |
| 296 | Quantpedia blog, 8 Dec 2026, on Carlos Morales, "Don't Mix What Should Be Separated: Why Combining Value and Momentum Signals Destroys Alpha" | one blended score vs separate value and momentum books on US top-1000 stocks, monthly, dollar-neutral | B | - | yes | 2000-2026 | yes | support for how our H8 combo is built: separate books kept the -0.35 correlation between the two and cut the worst drop from -26.6 % to -17.5 % (Sharpe 0.168 vs 0.157). Our combo already averages each book's own daily results at equal risk rather than blending signals, so nothing changes; stocks only, small edge |
| 297 | Quantpedia blog, 19 Oct 2026, on Josh Molnar, "Bitcoin Runs on a Clock: Why Every Price Indicator Dies and the Halving Clock Doesn't" (SSRN 6977940) | halving timing vs on-chain top/bottom indicators (Pi Cycle, MVRV, Mayer, Puell, 200-week average), 2011-2026 | B | - | single holdout | 2011-2026 | yes (summary) | drop, and a useful warning: every famous top indicator faded cycle by cycle (MVRV peaks 5.88, 4.72, 3.96, 2.74). Tops came 525-546 days after each halving, but that is 3 tops, picked in hindsight, and the authors' own test gives p = 0.21, "indistinguishable from chance". Its predicted bottom window (5 Oct-16 Nov 2026) was followed by a further fall of about 28 % in early December (section 1), so it has not held so far |
| 298 | Quantpedia blog, 6 Nov 2026, "Correlation Acceleration: Detecting Market Stress Through Rising ETF Correlations" | short SPY for one day when the 20-day average correlation of 9 sector ETFs exceeds X times the 60-day one | C | - | no (full sample, 26 thresholds tried) | not stated | yes | drop for now: Sharpe 0.52-0.60 vs 0.52 for holding SPY after trying 26 thresholds, which is within what luck gives. The idea (coins all moving together = stress) could be a 2.0 risk switch for a many-coin book, but big coins already move together much of the time, so it may fire too often; untested here |
| 299 | Quantpedia blog, 14 Oct 2026, "Does More History Help? A Market-Regime HMM and the Trouble with Out-of-Sample Evaluation" | 4-state hidden Markov regime model (calm, normal, correction, crisis) on US stocks, weekly from 1962, test 2010-2023, sealed holdout from 2024 | B | - | yes | 1962-2023 | yes (tables were images) | support for treating H3 as a risk cut, not a timing edge: against a twin held at the same average exposure the regime switch's edge was slightly negative, it did not beat a plain volatility-targeted twin on Sharpe, and a shuffle test could not tell it from luck; it only lowered the worst drop. Also: the choice of test period and score picked the "best" model, which is why our 4b rules were fixed before the run |
| 300 | Quantpedia blog, 22 Sep 2026, "Building and Testing Trend-Following Strategies on One-Minute SPY Data" | long SPY when a minute-level retail-buying measure is above its 20-day average | C | no (costs not stated) | no | not stated | yes (tables were images) | drop: stocks only, no costs, figures not given in the text; the one idea that carries over, blending several windows instead of picking the single best one, is already in H7 (Carver) and H1 (the trend ensemble) |
| 301 | Quantpedia blog, 29 Jul 2026, on Kurth, Eisler, Rej and Bouchaud (CFM), "Is Trend Still Your Friend? A Microstructural Account of the Demise of Short-Term Trend-Following" (arXiv 2607.01550) | about 100 liquid futures, 1995-2025, fast vs slow trend signals | A | yes | yes (30 years, before and after a break) | 1995-2025 | yes (summary; Sharpe figures were images) | support for keeping only slow trend: fast trend (days to weeks) collapsed around 2008-2010 and never came back, while slow trend stayed roughly intact. Their reason is that high-speed market makers pull liquidity in front of predictable trend orders. Crypto perps now have the same kind of fast market makers, so expect fast crypto trend to go the same way; it matches our 1.3 and 1.4 results |
| 302 | Quantpedia blog, 28 Aug 2026, on Suominen and Hjalmarsson, "Boundaries of Time Series Momentum" (SSRN 6867878) | when 12-month stock market momentum fails: near extreme valuations (CAPE, dividend yield, yield curve) big past moves tend to reverse | B | - | partly (out-of-sample regressions) | not stated | yes (summary) | not used: needs valuation measures that crypto doesn't have; the broad lesson, that trend tends to break right after extreme runs, is one more reason for the slow trailing exit in H1 |
| 303 | Quantpedia blog, 2 Sep 2026, "Why Average Strategy Performance Can Mislead Portfolio Research" | spread of yearly results across 21 trend-following strategies (futures, ETFs, funds), 2015-mid 2026 | B | - | live and backtest mix | 2015-2026 | yes | support for the "normal range" warning: in 2022 the same family ranged from about -25.7 % to +27.0 % in one year. So one bad or good holdout year for our trend books says little about the family; it is one draw from a wide range |
| 304 | Quantpedia blog, 2 Jul 2026, "Silicon vs. Satoshi: Tactical Asset Rotation Between NASDAQ-100 and Bitcoin" | hold QQQ or BTC when its close breaks the highest close of the last 5-50 days, otherwise cash; long only, no leverage | C | no (no costs) | no (one 2019-2025 sample) | 2019-2025 | yes | weak support for max_breakout: a breakout-or-cash rule cut bitcoin's worst drop from -76.6 % to about -17 % to -29 % with Sharpe 1.15-1.69 against 0.89 for holding BTC, and worked across 5-30 day lookbacks (the authors suggest blending 10, 20 and 30). But it has no costs, no holdout, and stops before the 2026 bear year; it raised no new setting, so 1.9 stays as fixed |
| 305 | Quantpedia blog, 19 Jun 2026, "Testing an AI-Assisted Research Workflow for Multi-Asset Pullback Strategy Discovery" | buy an ETF after 2-3 down days while it is above its 200-day average, hold 1 day; 6 ETFs (no crypto), 2006-2025 | B | no costs stated | no holdout (sub-periods only) | 2006-2025 | yes | drop for crypto (dip buys fail on crypto after costs, section 3e), but two lessons: volatility sizing cut the worst drop from -25 % to -17 % at almost the same Sharpe (0.95 to 0.98), as in section 6; and the authors picked the 3-day rule after seeing 600 backtests, the kind of choice our pre-registration rules forbid |
| 306 | Quantpedia blog, 23 Jun 2026, "Why Mean-Variance Optimization Breaks Down" | why optimized portfolio weights go wrong: estimation error, extreme weights, turnover | B | - | - | not stated | yes (example data were images) | support for equal-risk weights in H8: fitted optimal weights swing with each month of data and their trading costs eat the gain, while equal weight or risk parity holds up after costs (same finding as Chen and Cai, row 190). No number to use |
| 307 | Quantpedia blog, 15 Jun 2026, "Dual vs. Single Momentum in Commodities: Enhancing Risk-Adjusted Returns through Absolute Trend Filtering" | hold the top 1-3 of 4 commodity ETFs by 3-12 month return, with or without "only if above its average" | C | no (0 bp) | no (full sample) | 2007-2026 | yes | support for absolute trend over ranking: adding the own-trend filter lifted every one of 12 settings above the benchmark Sharpe (0.32-0.63 vs 0.12-0.49 without it) and cut the best drop from -64 % to -30 %. Same pattern as our 1.8 run, where per-coin trend (ts_momentum) beat cross-sectional ranking; no costs, 4 assets, no holdout |
| 308 | Quantpedia blog, 2 Jun 2026, "Building Meta-Strategies with Quantpedia API" | pick the top 10 % of 118 strategies by their last 6 months, rebalance monthly | D | - | no | not stated | yes | drop: no figures in the text and no holdout; the authors themselves warn it can concentrate and drop harder in regime shifts. We keep fixed equal-risk weights in H8 instead of chasing the recent winner |
| 309 | Quantpedia blog, 6 May 2026, "Dual Momentum Allocation Between Physical Gold and Bitcoin (Digital Gold)" | each week hold BTC or gold, whichever rose more over 4-12 weeks and is itself up, else cash; optional 20 % volatility cap | C | no (costs not stated) | no (lookback picked on the full sample) | Dec 2018-Apr 2026 | yes | 2.0 idea, not tested: with the 20 % volatility cap and a 4/8/12-week blend it made about 12 %/yr with a worst drop of -12.3 % (Sharpe 1.37) against BTC's -77.5 %; uncapped it still fell about 49 %. It is the same recipe as our books (own-trend filter, blended lookbacks, 20 % volatility). It needs a gold market with years of history on Lighter, which we don't have (Binance gold history starts in 2025), so it waits |
| 310 | Quantpedia blog, 5 May 2026, on Harin de Silva, "The Attention Factor: The Speculative Risk You May Already Own" (SSRN 6277718) | how tightly bitcoin moves with world stocks, by period | C | - | - | 2020-2025 | yes (summary) | not used: a risk study, no trading test, and it says bitcoin's returns are uncorrelated with how linked it is to stocks; about a quarter of bitcoin's short-term moves were shared with world stocks in the 2020-21 and 2024-25 frenzies |
| 311 | Quantpedia blog, 13 Apr 2026, "Trading as a Small Business: What Beginner Investors and Traders Usually Learn Too Late" | practical expectations for systematic traders | C | - | - | - | yes | support for the honest-ceiling paragraph in section 1: traders with 20-year records often run about 10-20 % a year with a worst drop of similar size (return about equal to drop), and 18-36 month flat stretches happen. Also: paper-trade and walk forward before trusting a model, and keep the active account a small part of your money |
| 312 | Quantpedia blog, 27 Mar 2026, "When Crypto Stopped Diversifying: The ETF Regime Shift" | how BTC and ETH moves line up with US stocks before and after the US crypto ETFs | C | - | - | Oct 2021-2026 | yes | background only: after the ETFs a 1 % crypto move went with about a 0.1 % same-direction S&P 500 move, against about -0.07 % before. For us it means crypto sells off with stock-market panics, so a book that is long many coins is really one big bet; that is why 1.9 sizes the whole book to 20 % volatility, not each coin alone |
| 313 | Quantpedia blog, 22 Jan 2026, on Alistair Milne, "The Optimal Long-term Portfolio Share of Bitcoin is Negative (or Zero)" (SSRN 5176989) | textbook mean-variance mix of S&P 500, bitcoin and cash, assuming no expected excess return from bitcoin | B | - | - | 2014-2025 | yes (summary) | a counter-argument worth keeping in mind: if bitcoin earns no premium over time, the best long-term holding is slightly negative (-1.6 % over 2014-25, -7.3 % over 2020-25). It says nothing about trend timing, but it is why our long-biased books must earn their keep from timing in and out, not from simply holding coins |
| 314 | Quantpedia blog, 6 Mar 2026, "Finding and Integrating Crisis Hedge Strategies: Improving Equity Portfolio Resilience" | strategies that gain when stocks fall, added to a stock portfolio | D | - | - | not stated | yes (figures are in Quantpedia Pro, not paid for) | drop: no numbers in the free text |
| 315 | Quantpedia blog (2025), on Borri, Liu, Tsyvinski and Wu, "Cryptocurrency as an Investable Asset Class: Coming of Age" (SSRN 5612870) | survey: 10 lessons on crypto as an asset class | B | - | - | not stated | yes (summary, no numbers) | background: crypto's Sharpe is ordinary once you adjust for its volatility; size, momentum and value show up across coins but costs, thin trading and dead coins must be handled; big jumps cluster, so risk models need stress tests, not just volatility (our Monte Carlo and bear stress check do this); funding spikes show the real cost of leverage. Nothing changes in 1.9 |
| 316 | Quantpedia blog, 8 Sep 2025, "Surprisingly Profitable Pre-Holiday Drift Signal for Bitcoin" | buy BTC (futures, then the BITO fund) around US holidays, optionally only on a new 5-20 day high | C | no (costs not stated) | no | 2018-2025 | yes (table was an image) | drop: Sharpe "over 0.6" for the best of several variants, no holdout, a handful of trades a year; the part that works is again the new-high filter, which max_breakout already uses every day |
| 317 | Quantpedia blog, 12 Nov 2024, "How To Profitably Trade Bitcoin's Overnight Sessions?" | 10-day new-high rule (MAX) held only through US night sessions on chosen weekdays | C | no (no costs) | partly (post-Oct 2021, one split the authors call "very arbitrary") | 2015-2024 | yes (tables were images) | drop the weekday and session picks (chosen after looking, and our 1.8 tests of hour, weekday and night windows all failed); the plain 10-day MAX rule made over 35 % out of sample with a worst drop near -12 %, before costs, which again backs max_breakout |
| 318 | Quantpedia blog, 13 Mar 2024, "Systematic Hedging of the Cryptocurrency Portfolio" | hold BTC unhedged only while it sits at an x-day high, otherwise short futures 1:1 against it (net flat) | C | no (no costs or funding) | no | 2015-2023 | yes | same as max_breakout in another form (long at a new high, flat otherwise): kept 44-47 % of the 57 % yearly gain while cutting volatility from 67 % to 34-43 % and the worst drop from -77 % to -22 % to -37 %, before costs. Useful only if you hold coins outside the bot; not a new test |
| 319 | Quantpedia blog, 27 Mar 2024, "Cryptocurrency Market Dynamics Around Bitcoin Futures Expiration Events" | BTC price moves around the CME monthly futures expiry (last Friday, 16:00 London), 2017-2024 | D | no | no (the pattern "flipped" after Oct 2021) | 2017-2024 | yes (numbers only in images) | drop: about 75 expiries, no significance test, and the author reports the pattern reversed after the first US futures ETF; a calendar effect that flips sign is noise until proven otherwise |
| 320 | Quantpedia blog, 17 Apr 2024, "Can Google Trends Sentiment Be Useful as a Predictor for Cryptocurrency Returns?" | hold BTC for a month when Google search interest and price moved the same way last month | D | no | no | 2004-2023 (BTC part shorter) | yes (numbers only in an image) | drop: monthly, 4 rule variants with the best pair picked afterwards, no costs and no holdout; search data is also revised by Google, so it can't be rebuilt exactly as it was known at the time |
| 321 | Quantpedia blog, 13 Dec 2021, "Estimating Rebalancing Premium in Cryptocurrencies" | rebalance an equal-weight basket of 27 coins daily or monthly instead of letting weights drift; also a long rebalanced / short drifting pair and 5 % crypto with bonds | D | no | no | Dec 2018 to Oct 2021 (one mostly rising market) | yes (numbers only in images) | background only: daily rebalancing showed higher return and lower volatility than drift, but with no costs, no holdout, and the authors say it only works while no single coin runs away from the rest. Our combo already resets each pot to equal risk every day, so any such premium is in it; not a new test |
| 322 | Quantpedia blog, 21 Jun 2022, "Skewness/Lottery Trading Strategy in Cryptocurrencies" | sort 45 coins on past skewness, long one end and short the other, monthly | D | no | 3 months only, no numbers | Jan 2018 to Mar 2022 | yes | drop: the 30-day rule lost money and was then flipped to the other side after looking; the 360-day rule's best split (terciles, 35 % a year, Sharpe 1.25) is one of 5 splits picked afterwards, with no costs, no shorting limits and only coins that survived from 2018. Our 1.8 cross-sectional tests already failed on cleaner terms |
| 323 | Quantpedia blog, 30 Nov 2022, on Bashchenko, "Bitcoin Price Factors: Natural Language Processing Approach" (SSRN, 2022) | news topics from one crypto news site, scored by a language model, as factors for monthly BTC returns | C | - | no | 2013-2021, 77 months | yes | background for the 1.7 News agent: fundamental news explained about 16 % of monthly moves (about 38 % with all news), adoption news the most, then macro. Explaining a month after it happens is not a trading rule; no test of trading on it. Keeps the agents as filters, not signals |
| 324 | Quantpedia blog, 6 Aug 2021, "Analysis of Systematic Crypto Trading Strategies in 2021" | ranking of Quantpedia Pro's crypto strategies over 1, 12 and year-to-date months | D | - | - | 2021 only | yes (numbers only in images) | background: non-price signals (network data, volume, rates) led in 2021 and trend lagged ("price action in 2021 was not suitable for trending strategies"); the best was a blend of several factor books. One year of a ranking is not evidence; it is a reminder that trend has long flat years and that a mix of unrelated books is steadier |
| 325 | Quantpedia blog, 16 Mar 2020, "Bitcoin in a Time of Financial Crisis" | BTC against stocks, gold, bonds and the dollar in the worst and best stock months | C | - | - | Oct 2014 to Mar 2020 (monthly) | yes | background for the profit ladder: in the worst 10 % of stock months BTC averaged -6.08 % (stocks -3.48 %, gold +2.84 %), so crypto falls with everything in a panic. Our pots all trade crypto, so they can drop together in a crash even if they look unrelated on normal days. The Monte Carlo keeps 20-day blocks together, which keeps some of this, but a size near the top of the safe range leaves less room for it |
| 326 | Quantpedia blog, 11 Feb 2021, on Amiram, Lyandres and Rabetti (2020), "Fake Trading on Crypto Exchanges" | statistical tests (first digits, volume shape, breaks) for faked volume, per exchange and pair | B | - | - | not given on the page | yes (no share of fake volume given) | caution for the order-book recorder: faked trading is lowest on old, popular, partly regulated exchanges and highest where manipulation was reported. We can't check from here how much of Crypto.com's own flow is padded, so read the flow column as a hint, not a count; the book's lean matters more to the filter |
