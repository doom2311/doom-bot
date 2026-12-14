# Doom Bot 2.0 research notes

Written overnight on 13 to 14 Dec 2026 (UTC), while you slept.
Section 4 (the tests and their exact settings) was written down **before**
any of the tests ran on real data. Nobody has seen a real result yet: the real
run happens on your laptop. That is what keeps the tests honest.

## 1. The short version

- About 35 more sources were read tonight, on top of the 293 in
  RESEARCH_1_9.md: papers (arXiv, Financial Innovation, journals), practitioner
  research (Keyrock, DWF Labs, CME, CryptoQuant, Bitwise), blogs, Reddit
  threads, and GitHub strategy repositories. X (Twitter) can't be read from
  here without an account, so X ideas only came in second-hand, through blog
  posts and news that quote them. That is said plainly instead of pretending.
- The big picture did not change. The only family with strong, independent,
  after-cost evidence in crypto is **slow trend following across many coins,
  sized by volatility**. Tonight's reading added three useful things around it:
  1. a **"lottery coin" effect (MAX)**: coins that had one huge up day recently
     kept beating coins that didn't (Li et al. 2021). In crypto this goes the
     opposite way to stocks. It is close to our max_breakout idea but not the
     same trade, so it is worth one test;
  2. **when** trend works: momentum in crypto only pays in bullish markets
     (AUT/ACFR paper), and works better when coins are moving apart rather than
     together. Both can be turned into on/off switches for trades we already
     have, instead of new strategies;
  3. a **panic-buy** setup: buying a coin after funding turns very negative in a
     very volatile week. One blog found Sharpe 3 on 230 BTC trades, in-sample
     only. That is weak evidence, so it gets one test with its own settings and
     no tuning.
- Your "1000 possibilities" idea is now built and tested properly (section 3a):
  for every coin, every day, the bot finds the 1000 most similar past days and
  counts how many went up over the next 3 days. It is graded every night against
  the simplest possible guess. It only becomes a "confidence %" on the dashboard
  if it beats that guess both before and inside the last 12 months.
- 7 new strategy tests plus one combined book = **8 new settings**, plus 2 more
  from a second reading pass (section 4c) = **10**. The luck count goes from 939
  to **949**. Expect most of them to fail. That is normal: 1.6 to
  1.9 tested 939 settings and found 2 to 3 things worth paper-testing.
- Later reading the same night (sections 4c and 7, nothing new tested): the
  funding carry trade has shrunk to roughly 0 to 5 % a year in 2026, news days
  bring bigger moves but no reliable direction, ETF flows follow price instead
  of leading it, and short-horizon momentum across coins is still the factor
  that survives in recent studies. About 15 more sources, so about 50 in all.

## 2. How an experienced trader filters ideas

The same filter as 1.9, applied to tonight's reading:

1. **Independent evidence after costs.** Someone who doesn't sell the strategy
   tested it, out of sample, with fees and slippage. A vendor's backtest with a
   pretty curve counts for almost nothing.
2. **A reason it should keep working.** Someone on the other side is forced or
   paid to lose: leveraged traders getting liquidated, funding payers, people
   chasing lottery tickets. "It worked from 2020 to 2023" is not a reason.
3. **Fits what we have.** Free daily data, Lighter's coins, zero fees but a
   300 ms delay, a laptop. No tick data, no paid feeds, no speed race.
4. **Adds something new.** If it is the same trade as max_breakout with a new
   name, it doesn't diversify anything and only raises the luck bar.
5. **Small number of settings, fixed in advance.** One setting per idea, taken
   from the source, not tuned.

## 3. What was read, and the verdict on each idea

### 3a. Your "1000 possibilities" idea (BUILT, tested every night)

What you described is a **conditional probability distribution**: look at many
possible paths, count how often price goes up, and trust the majority. The
plain version (simulate 1000 random paths from past moves) can't say anything
about direction: random paths only replay the past spread, so P(up) always
comes out near the long-run share of up days. The version that can actually
predict is **"what happened after days that looked like today"** (analog or
nearest-neighbour forecasting, a decades-old method in weather forecasting and
also used for company earnings).

How it is built (signals.py, fixed before any test):
- Six numbers describe a coin-day: 7-day and 28-day move (in units of the coin's
  own volatility), short vs long volatility, distance below the 50-day high,
  7 days of funding, and BTC's 28-day move.
- The 1000 most similar past coin-days are found, using only days whose 3-day
  outcome was already known (no peeking).
- Out of those 1000: how many went up (P(up)), the middle move, and the range
  that held 8 in 10 of them.
- Graded with the **Brier score** (average of (P(up) minus what happened)
  squared; lower is better) against the dumb answer "always say the usual share
  of up days". It must be at least 0.5 % better both before and inside the last
  12 months. Only then does the dashboard show P(up).
- The range (8 in 10 similar days moved between X and Y) is shown either way,
  with how often that range actually held. It is useful for sizing stops even
  when the direction has no skill.

Honest expectation: most published tests find daily direction in liquid markets
is close to a coin flip. A Brier skill of 1 to 2 % would already be good. If it
shows "no forecasting skill found", the system is working as designed, not
broken.

H2 below turns the same forecast into a trade, as one pre-registered test.

**The news-day version (added about 20:30 UTC, `event_odds.py`).** Your original
question was about one chart and one news release. That version is now on the
dashboard as "Big US news coming": every past CPI, Fed decision and jobs report
(official BLS dates, 2019 to 2026), BTC's 4- and 24-hour move after each, resized
to this week's jumpiness, 2000 draws. It shows the range and the chance of a big
move; it shows a direction only when the 95 % margin of past events excludes 50 %.
It is a description for sizing and stops, not a trade rule, so it adds nothing to
the luck count. On random prices it correctly reports "coin flip" and "about 1x a
normal day"; with a planted +4 % jump after every CPI it reports up in over 90 in
100 and more than 3x a normal day (both are self-tests).

### 3b. Ideas KEPT for a test

| Idea | Source | Why a pro would take it | Why it might fail |
|---|---|---|---|
| MAX / lottery-coin effect | Li et al. 2021, Financial Innovation (highest-MAX coins beat lowest by about 3 %/week, 2 % risk-adjusted) | Retail chases coins after a huge day; in crypto that chase keeps going for weeks | Weekly study of 2014-2020 coins; may be mostly small illiquid coins we can't trade |
| Momentum only when coins move apart | AUT/ACFR TSMOM paper (momentum only in bullish states); equity research on dispersion | Cross-coin momentum needs winners and losers to separate; when everything moves together it's just noise and costs | Our 1.8 xs_momentum already failed; a filter can't fix a dead signal |
| BTC regime, then alts or BTC | Cointelegraph/CryptoQuant (BTC-to-alt rotation volume at its weakest since 2021); classic BTC 200-day rule | Alts only outperform in strong risk-on phases; the rest of the time BTC holds up better and cash beats both in bear markets | Few regime switches in 6 years, so the result rests on a handful of trades |
| Panic buy: very negative funding in a very volatile week | askrubyai funding-crowding blog (Sharpe 3.06 on 230 BTC trades, in-sample only) | When shorts pay a lot to hold, and volatility is high, the crowd is already short; squeezes follow | One blog, in-sample, BTC only; their own ETH test didn't transfer |
| Implied volatility (DVOL) as a trend filter | Deribit DVOL index; Bitcoin risk premia paper (arXiv 2410.15195: negative return-to-variance-premium link, unlike stocks); Unexpected Correlations blog | Trend trades do best in calm-to-normal markets; a high fear gauge warns of choppy, two-way moves | The blog evidence is vendor-made and even contradicts itself on direction; DVOL only starts in 2021 |
| Gate max_breakout by the six trend checks | Our own dashboard bar; "trend filter on entries" is in Clenow and Carver | Buying a new high only when every time frame agrees avoids buying the first spike in a downtrend | It may just remove trades without improving them |
| Similar-days forecast as a trade | Section 3a | Uses many features at once, which no single rule does | Daily direction is close to random; probably fails |

### 3c. Ideas DROPPED, with the evidence

| Idea | Why it is dropped |
|---|---|
| Low-volatility coins beat high-volatility coins (a famous stock anomaly) | In crypto it runs the other way: high-beta coins won (Bitwise Europe study; Sydney study "high risk doesn't equal reward" found no clean premium either). The stock version exists because many investors can't use leverage; crypto traders can. Spending a test on it would only raise the luck bar. |
| RSI-2 dip buys in an uptrend (Connors style) | A promotional backtest claimed Sharpe near 2 (setup4alpha), but an independent after-cost grading of 13 classic strategies on 6 years of crypto found Connors RSI-2 positive before costs and negative after (-3.7 basis points per trade over 12,141 trades). RSI mean-reversion, Bollinger fades and stochastic dips all lost. Trend rules (ADX, Bollinger breakout) came closest to passing. Matches what 1.9 found. |
| Buying right after a liquidation cascade | An independent lab report found the bounce after big long liquidations is no longer significant (gone within seconds, taken by faster bots). Two 2026 papers find cascade warning signs differ from event to event and can't time a single crash. Our 1.8 "flush" family already failed. |
| Spot ETF flows | DWF Labs, 694 trading days: flows follow price (0.54 correlation with the previous week) but barely lead it (0.09 next day, 0.03 next week). After the biggest inflow days, BTC was up 20 days later only 51 % of the time vs 57 % on a random day. Useful as mood, useless as a signal. |
| Token unlocks (short before big unlocks) | Keyrock studied 16,000+ unlocks: about 90 % push prices down, the drop starts about 30 days ahead, team unlocks are the worst (around -25 %). A real effect with a real reason. But free historical unlock data for our coins doesn't exist (CoinMarketCap's free API unlock data is unconfirmed, see 1.9), and Keyrock sells market making, so their numbers are unaudited. Kept on the list for when data exists; not testable now. |
| Stablecoin supply as a buy signal | The one serious paper found tonight (arXiv 2603.23480) shows stablecoin activity helps forecast crypto **volatility**, not direction. Our volatility sizing already reacts to volatility within days. |
| Options skew (puts vs calls) | CME's Feb 2026 article shows deep put skew near a bottom, but gives no forward-return test. Interesting for a discretionary trader; no tested rule exists, and skew history isn't free. |
| Weekend / Monday effect | Already tested in 1.8 (weekday family, failed). A 2026 paper on weekend volatility is about risk, not a tradable edge. |
| Hourly trend on 150 coins (AdaptiveTrend, arXiv 2602.11708) | OOS Sharpe 2.41 before costs, 1.62 at 12 bps; but its bear-market Sharpe was -0.31 and it re-tunes by grid search every month (overfitting risk). Our 1.8 trend_fast tested the same idea on our coins and failed. |
| Level funding carry (long low-funding, short high-funding) | Already our "carry" family. An independent GitHub study (bryanvine) found plain carry dead and the cross-sectional version "alive but thin" (OOS Sharpe 0.39, PBO 0.81). No new test. |
| Order flow, tick data, market making | Needs data we don't have and a speed race we can't win (300 ms delay). Same verdict as 1.9. |

### 3d. Books (from background knowledge, not re-read tonight)

Rob Carver (*Systematic Trading*, *Leveraged Trading*), Andreas Clenow
(*Following the Trend*), Ernie Chan (*Algorithmic Trading*), Marcos López de
Prado (*Advances in Financial Machine Learning*). The lessons used here: size
by volatility, prefer few rules that work across many markets, filter entries
with a slower trend, count every setting you ever tried, and keep a holdout.
These were not re-read tonight; they are listed so you know where the rules
come from.

### 3e. Reddit and blogs: the lessons that keep coming up

From r/algotrading threads and developer blogs (several of them selling bots,
so read with care):
- Think in expected value per trade, not win rate. A 78 % win-rate bot was flat
  for six years because its losses were much bigger than its wins.
- Normalize everything (rolling z-scores or percentiles), test walk-forward,
  and expect live results to be worse than the backtest.
- Avoid high leverage on perps; it turns a normal losing streak into a wipe-out.
- Trend rules survive costs more often than mean-reversion rules.

None of these is new to us; they are the rules this project already follows.

## 4. Pre-registered tests (settings fixed before any real run)

Every test: daily data, the same 18 to 20 coins as 1.9 (only those Lighter
lists), walk-forward before the holdout, **holdout = the last 12 months,
untouched**, costs per coin and again at 2x costs, Lighter's per-coin leverage
limits, book scaled to **20 % yearly volatility**. One setting each. Nothing in
this section may be changed after the results come in.

**H1 max_effect** (Li et al. 2021). Each coin's MAX = its largest single-day
return over the previous 28 days. Every 7 days: long the third of coins with the
highest MAX, short the third with the lowest, equal weight inside each side,
half the book on each side. Coins need 28 days of history.

**H2 similar_days_book** (your idea, section 3a). Every 3 days, for each coin,
the similar-days forecast (K = 1000, 3 days ahead, the six fixed features,
only past outcomes). Long coins with P(up) >= 55 %, short coins with
P(up) <= 45 %, each sized by 1 / its 30-day volatility, held 3 days. The first
forecast is made after 2 years of data, so the neighbours have enough history.

**H3 panic_long** (askrubyai funding crowding). Per coin, each day: funding
z-score = (today's daily funding minus its 90-day mean) / its 90-day standard
deviation. Volatility = 21-day standard deviation of daily returns. Long the
coin for the next day when the z-score is below -1 **and** its volatility is at
or above the 75th percentile of its own last 365 days. Long only. Coins in the
trade share the book by 1 / volatility; the book is bigger when more coins
qualify (same rule as max_breakout).

**H4 strength_gated_breakout** (our bar + Clenow/Carver entry filter).
max_breakout with a 20-day lookback ("max" variant, the 1.8 rule), but a coin
may only be held while at least 5 of the 6 trend checks say up (the same six
checks as the dashboard bar).

**H5 dvol_gate** (Deribit DVOL). BTC and ETH only. Long a coin when its 28-day
return is positive **and** its DVOL (from Deribit's free history, daily close)
is below its own median of the previous 365 days. Otherwise cash. Sized by
1 / 30-day volatility. If the DVOL download fails, this test is reported as
"skipped (no data)" but still counts toward the luck total.

**H6 dispersion_xs_mom** (AUT/ACFR + dispersion research). The 1.8
cross-sectional momentum rule with fixed settings: 28-day return, long the top
third, short the bottom third, rebalanced every 7 days. It only trades on days
when the cross-coin spread of 28-day returns (standard deviation across coins)
is above its own median of the previous 365 days; otherwise cash.

**H7 btc_regime_alts** (rotation research + BTC 200-day rule). Every 7 days:
- if BTC is above its 200-day average **and** the median alt's 28-day return
  beats BTC's 28-day return: hold all alts, equal weight;
- else, if BTC is above its 200-day average: hold BTC only;
- else: cash.
Long only.

**H8 2.0 combo book**. Every test from H1 to H7 that passes the gate **and**
has a positive holdout, mixed at equal risk with the two 1.9 paper books
(max_breakout and tsmom_28_5), then scaled to 20 % volatility. Shown only if
at least one 2.0 test passes. It is reported, never tuned.

## 4b. What happens after your run (decided now)

The same bar as 1.9, so results can't be argued into passing:
- **no edge**: fails the gate (Sharpe 0.8, positive at 2x costs, most 90-day
  parts up, worst drop under 30 %, never wiped) or the holdout lost money.
- **paper at half size (failed only the drop check)**: everything passed
  except the worst drop, and the holdout made money. A drop that is too deep at
  20 % volatility is a size problem, not a missing edge (the same rule as 1.9).
- **paper at half size**: passes the gate and the holdout, but its Sharpe is
  not above the luck bar, or its Deflated Sharpe is under 0.95, or it moves
  together with a 1.9 paper book (correlation above 0.7, so it adds nothing).
- **CANDIDATE**: passes everything above. That still means a 3-month paper test
  first, and real money only on your yes.
- If **nothing** passes: that is the answer. No new variants of these ideas get
  tested to "rescue" them.

## 4c. Second batch (added 13 Dec, about 19:55 UTC, before any real result)

A second reading pass after the first batch was written. Two more ideas made it
through the filter in section 2. One setting each, fixed here, never tuned.
They raise the luck count from 947 to **949** (10 settings in 2.0).

**H9 funding_harvest** (He, Manela, Ross and von Wachter, "Fundamentals of
Perpetual Futures", arXiv 2212.06888: BTC spot-perp arbitrage Sharpe about 1.8,
about 6.4 % a year after high trading costs, 2020 to 2024, shrinking about 11 %
a year; Ethena runs the same trade at scale). This is a different kind of
trade: it does not bet on direction. For each coin it holds a short perp **and**
the same amount of the coin itself (spot), so price moves cancel and what is
left is the funding that leveraged longs pay. Rule: each day, hold the pair on
every coin whose average funding over the last 30 days is above 5 % a year
**and** whose average over the last 3 days is above zero. Money is split
equally across the coins held, and the whole account is used: for every $1 of
coin bought, the short needs $0.20 of margin (5x), so $1 of account holds
$0.83 of each leg. No volatility scaling, because a smooth line scaled to 20 %
volatility would mean extreme leverage. Costs are charged twice (two legs).
Because the backtest leaves out basis and exchange risk, H9 can earn at most
"paper at half size", however good its numbers look.
Honest limits, written now: the history uses Binance funding. Binance and
Lighter both build an "interest" part of 0.01 % per 8 hours into funding (Lighter
docs, funding page), so in calm markets shorts on both earn about 11 % a year;
the backtest is therefore not as far from Lighter as it first looks. But the
real-world benchmark is lower: Ethena, which runs this exact trade with
billions, paid about 4.5 to 5 % a year in late 2025 and most of 2026 (about 10 %
on average since 2024), after its own costs and with part of its money parked
in stablecoins. Lighter's own funding is what the paper test uses.

*Added about 20:45 UTC, after the H9 rule was fixed (the rule did not change):*
two 2026 market reports say the carry has shrunk. Cobo (Nov 18, 2026) puts BTC
basis and perp funding at about 20 to 40 % a year in early 2024, falling to
about 3 to 5 % in 2026, "around or below short-term U.S. Treasury yields". The
BitMEX blog calls the crypto carry trade arbitraged away since 2025. So the
honest expectation for H9 today is about 3 to 5 % a year, and many weeks the
funding will sit below the 5 % entry bar, so the paper account will mostly be
flat. Treat any backtest number above that as coming from the 2021-2024 years.
A third source, read about 21:05 UTC, is harsher: a 2026 walk-forward study of 30
Binance perps found the *median* coin's funding fell from about +13 % a year (2024)
to about +0.6 % (2026). So the "about 11 % in calm markets" above is what the
formula pays only while the perp trades close to spot; many coins now trade below
spot often enough to pull their funding far under it. (Lighter's docs, read again
at about 23:10 UTC, confirm the same formula as Binance: hourly, 0.01 % per 8 hours
"interest" part, small clamp 0.05 %, big clamp 4 %.) BTC itself is closer to the
anchor than most altcoins, which fits Cobo's 3 to 5 %. The same study found funding does **not** predict price
(rank correlation -0.005 with the next 7 days), and a long-low / short-high funding
ranking kept only a thin edge (out-of-sample Sharpe 0.39, worst drop -35 %).
https://bryanvine.github.io/alpha-research/paper2.html
The original academic paper on this trade (Christin et al., 2022) shows the same
decay already starting: BTC carry fell from about 39 % a year (late 2020) to about
8 % (2022). https://www.andrew.cmu.edu/user/azj/files/CarryTrade.v1.0.pdf

Basis moves between spot and perp, the cost of holding spot on another
exchange, and exchange risk are **not** in the backtest. If it passes, it is a
"steady pot", not a profit engine, and it is kept out of the H8 combo for the
same reason. A real-money version would need a place to hold the spot leg
(Lighter only lists a few spot coins), and that is a decision for you.

**H10 residual_momentum** (Blitz, Huij and Martens 2011 in stocks; crypto
theses on idiosyncratic momentum; Baybutt 2024 finds short-term momentum is
one of the few crypto signals that replicates). Plain coin-vs-coin momentum
failed in 1.8, partly because when BTC moves, every coin moves with it and the
ranking mostly reflects beta. This removes BTC's part first: each coin's beta
to BTC over the last 90 days; residual daily return = coin return minus beta x
BTC return; score = sum of residual returns over 28 days divided by their
standard deviation over the same 28 days. Weekly: long the top third, short
the bottom third, half the book each side, 20 % yearly volatility. Coins need
90 days of history.

Second-pass sources: He, Manela, Ross, von Wachter (arXiv 2212.06888, perpetual
futures arbitrage); Lighter docs (funding formula: hourly, premium pulled toward
an interest rate of 0.01 % per 8 hours, capped at 4 % per 8 hours); The Block
(Nov 2025: USDe yield fell to about 5.1 %, TVL halved as leveraged loops
unwound); Stablecoin Insider (sUSDe yield 4.5 to 4.75 % in Oct 2026, about
10.3 % since launch); a 2026 MDPI paper on cross-exchange funding arbitrage
(8 days of data, 12 of 20 trades lost after costs: cross-exchange versions are
not worth it for us); Baybutt 2024 (arXiv 2405.15716, 63 crypto
characteristics, only 6 significant, all price-based); Garfinkel et al.
(abnormal volume); Liu, Tsyvinski and Wu (common crypto risk factors: market,
size, momentum). Blogs checked and set aside: two dev.to bot write-ups, one a
company's sales post with cherry-picked coins and no drawdowns, the other a
backtest-only "62 % win rate" from one month of data. Neither changes anything.

Read and **dropped** in this pass: abnormal trading volume (Garfinkel et al.:
high abnormal volume predicts lower next-day returns, but the effect disappears
once a coin can be shorted on margin, and every Lighter coin can be shorted);
high-beta and idiosyncratic-skewness sorts (Baybutt 2024: significant weekly
spreads, but no costs, no shorting limits and no out-of-sample test; high beta
in up markets is mostly leverage we already get from volatility sizing);
volatility-managed momentum (our books already scale by recent volatility, so
the idea is already in every test).

The rules in 4b apply to H9 and H10 unchanged.

## 5. Automatic testing (no manual runs)

- **Every night** (while app.py is running): nightly.py downloads new days,
  re-checks the signal bar and the similar-days forecast, and grades them.
- **Once a week**: it also re-runs research_1_9.py, verdict_1_9.py and
  research_2_0.py on the newest data. The holdout moves forward with the data,
  so each week's newest days are checked by rules that were fixed earlier.
- It runs as a separate, low-priority program, so the dashboard stays fast.
- Results show on the dashboard under "Automatic testing". You never have to
  run anything by hand. A "Run tests now" button is there if you want it.
- Re-running the same tests on new days does **not** add to the luck count
  (no new settings are tried).
- **A pass starts its own paper test** (forward_2_0.py, rule fixed Dec 13
  before any real result): an idea with the verdict "CANDIDATE" (at 20 % yearly
  volatility) or "paper at half size" (at 10 %) gets $1,000 of fake money from the
  next day on, by itself. At most 4 such accounts. Its settings freeze on that day;
  later research runs never change it, and if the research later says "no edge",
  the dashboard says so next to it. Fake-data runs never start anything. Real money
  still needs 3 months of paper and your yes.
- On the 1st of each month the nightly run also writes the monthly report.
- For running this 24/7 without your laptop, see AMPLE_PLAN.md (a plan only;
  nothing is set up until you say yes).

## 6. Full reading list for tonight

Read in full or in a fair summary:
- Li, Y. et al. (2021). The MAX effect in cryptocurrency markets. *Financial Innovation* 7. https://ideas.repec.org/a/spr/fininn/v7y2021i1d10.1186_s40854-021-00291-9.html
- AdaptiveTrend: hourly trend on 150 perpetuals. arXiv 2602.11708.
- Bitcoin risk premia. arXiv 2410.15195.
- AUT/ACFR time-series vs cross-sectional momentum in crypto (TSMOM 28/5, Sharpe 1.51 after 15 bps; momentum only in bullish states).
- Zarattini, Pagani, Barbon (2025). Catching Crypto Trends (via CXO Advisory). Tested in 1.9 as trend_ensemble.
- bryanvine, funding carry study on GitHub (level carry dead; cross-sectional OOS Sharpe 0.39, PBO 0.81).
- askrubyai, funding-crowding blog (contrarian long when funding z < -1 in high volatility; in-sample).
- Bitwise Europe, low-beta anomaly in crypto (no anomaly; high beta won).
- Cointelegraph / CryptoQuant, BTC-to-alt rotation volume and number of large alts (about 106 down to about 50).
- r/algotrading, "from gambling to trading" lessons thread.
- Deribit API docs, public/get_volatility_index_data (DVOL history).
- Keyrock, "From locked to liquidity: what 16,000+ token unlocks teach us". https://keyrock.com/from-locked-to-liquidity-what-16000-token-unlocks-teach-us/
- Unexpected Correlations, "The VIX of crypto". https://unexpectedcorrelations.substack.com/p/the-vix-of-crypto-and-how-options
- Stablecoins and crypto volatility. arXiv 2603.23480.
- "We graded 13 famous trading strategies on 6 years of data; all 13 failed". https://dev.to/tessen/we-graded-13-famous-trading-strategies-on-6-years-of-data-all-13-failed-26o4
- "The death of the easy bounce" lab report. https://dev.to/howiprompt/the-death-of-the-easy-bounce-hypothesis-lab-report-3lp3
- setup4alpha, "This is how an algorithmic crypto RealTest" (promotional). https://setup4alpha.substack.com/p/this-is-how-an-algorithmic-crypto-realtest
- DWF Labs on ETF flows, via Forklog. https://forklog.com/en/dwf-labs-questions-whether-etf-flows-predict-bitcoins-future-price-moves/
- CME, "Bitcoin options: volatility spikes and recovery signals" (Feb 2026). https://www.cmegroup.com/articles/2026/bitcoin-options-volatility-spikes-and-recovery-signals.html

Seen by title or abstract only (not counted as evidence):
- Weekend crypto volatility and Monday market risk, arXiv 2610.35702.
- Liquidation-cascade early warning signals, arXiv 2607.27070 and 2608.03616; CryptoSlate coverage.
- "Cryptocurrency momentum has (not) its moments" (University of Vaasa). The page is behind a bot check, so it was not read.
- Alpha Architect, "Avoiding momentum crashes".
- Volatility-managed momentum in crypto (Springer, 2025). The page could not be loaded.
- KNN analog forecasting (LuxAlgo concept page; Columbia/INSEAD "Forecasting earnings using k-nearest neighbors").
- GitHub strategy collections: OctoQuant, Crypto-Statistical-Arbitrage, crypto-alpha-comparison, Cross_Sectional_Momentum_Cryptocurrency, alphatest.
- Liu, Tsyvinski, Wu, "Common risk factors in cryptocurrency".

## 7. Ideas for later versions (read tonight, NOT tested, NOT in the luck count)

These are written down so a later version can pre-register them properly. None of
them changes 2.0, and none was run on any data.

- **Overnight-only trend (Quantpedia).** Hold BTC only from the US stock close to the
  next US open, and only when BTC sits at a 10-day high. The article reports about
  +35 % with a -12 % worst drop after Oct 2021, but the split is "very arbitrary"
  in the author's own words, costs are not stated and the trade count is small.
  Worth one fixed setting on hourly data in a later version. Our 1.4 "one-day
  ideas" found no edge, so the bar is high.
  https://quantpedia.com/how-to-profitably-trade-bitcoins-overnight-sessions/?a=6080
- **Options expiry "max pain".** CryptoQuant logged 34 of 46 Deribit expiries
  settling within 2 % of max pain, but the last four missed by 6-9 % during a slide.
  "Within 2 %" over a few days is close to what BTC does anyway, so this is not
  evidence of an edge yet. A fair test would compare against random days.
  https://cryptoquant.com/insights/quicktake/6afbb1c6cd57dd300eaac44e-Max-Pain-Held-on-34-of-46-Bitcoin-Expiries-the-Last-Four-Missed-by-6-to-9
- **Coinbase premium (US spot demand).** Widely watched on CryptoQuant and
  TradingView, but tonight I found no study showing it predicts daily returns. The
  one academic paper on cross-exchange lead-lag (UCLA) works at under one second
  and loses money after fees. Kept only as a dashboard "context" idea, not a signal.
  https://www.math.ucla.edu/~mihai/fragmentation_bitcoin_markets_arXiv.pdf
- **Stablecoin activity.** arXiv 2603.23480 finds stablecoin volume helps forecast
  crypto *volatility* (2020-2024), not returns. That fits the sizing side (our
  volatility target), not the direction side. A later version could test it as a
  volatility input, once a free daily history is confirmed.
  https://arxiv.org/html/2603.23480v1
- **CME weekend gaps.** Seen only in trader posts; no study found tonight. Left out.
- **ATR trailing stop on a trend book (added about 20:45 UTC).** arXiv 2602.11708
  ("AdaptiveTrend") trades 150+ Binance perps on 6-hour bars: momentum entries,
  exit on a trailing stop at price minus a multiple of ATR, 70 % long / 30 % short.
  It reports out-of-sample Sharpe 2.41 (2022-2024, costs and funding included),
  and its own ablation says the trailing stop added the most. Be careful: the
  coins are picked each month by a past-Sharpe threshold chosen by grid search,
  and the paper's own dates disagree (2024 in the text, 2025 in a figure). Its
  plain 1-month time-series momentum baseline got Sharpe 0.65, close to what our
  tsmom found. Idea for a later version: one fixed ATR trailing exit on the
  max_breakout paper book, tested as a single pre-registered setting.
  https://arxiv.org/html/2602.11708v1
  Note for live use later (read about 00:10 UTC Dec 14 in the NautilusTrader
  docs for Lighter): Lighter has stop-market and stop-limit orders but no
  trailing stop order, so a trailing exit would have to be moved by the bot
  itself. A standard Lighter account allows about 60 requests a minute and pays
  0 fees; the faster premium tiers pay small fees.
  https://nautilustrader.io/docs/nightly/integrations/lighter/
- **Two public "grade the classics" write-ups agree with our 1.x results.** One
  graded 13 famous rules out-of-sample with fees on 6 years of crypto data: none
  passed every check; the trend rules (ADX, breakout, MACD) were small positives
  after costs, and every mean-reversion rule (RSI, Bollinger reversion, RSI-2)
  lost money after fees even with win rates near 48-49 %. A second post ran 49
  strategies on BTC 2023-2026 with no out-of-sample test; its winners were trend
  rules in a bull market, and its best "Sharpe 1.5" came from 2 trades. Lessons we
  already apply: win rate misleads, fees eat small edges, and many tries make
  luck look like skill.
  https://dev.to/tessen/we-graded-13-famous-trading-strategies-on-6-years-of-data-all-13-failed-1aci
  https://dev.to/maymay5692/i-backtested-49-crypto-trading-strategies-heres-every-single-result-4gg5
- **Spot ETF flows (added about 20:50 UTC).** DWF Labs looked at 694 trading days
  since the US spot ETFs started (Jan 2024): flows had a 0.54 correlation with the
  *past* five days' price change and 0.03 with the *next* five. Flows follow price;
  they don't lead it. Not worth a signal.
  https://cointelegraph.com/news/bitcoin-etf-flows-follow-price-trends-dwf-labs
- **Day of the week.** CXO Advisory's look at BTC from 2014 to July 2025: Monday
  averages highest, but the gaps are small next to daily swings and change from year
  to year. Not a trading test, and our 1.4 calendar checks found the same. Left out.
  https://www.cxoadvisory.com/calendar-effects/bitcoin-day-of-the-week-effects

- **On-chain "users" and hashrate factors (added about 21:00 UTC).** Guidolin and
  Ionta (2026) report out-of-sample R2 of about 5-6 % for weekly BTC returns from
  an active-users factor and a hashrate factor, and about 3 % from Google search
  interest (2018-2025). Two cautions: they build weekly returns from *averaged*
  daily prices, which by itself makes returns look predictable (an averaged series
  carries over part of last week's move), and no trading costs are modelled. Worth
  a later look only if a free daily history of active addresses and hashrate is
  confirmed, and tested on plain close-to-close returns.
  https://iris.unibocconi.it/retrieve/ca0d5636-301d-4177-b28c-1e88a6b6cdb1/Guidolin%20and%20Ionta%20JIFMIM%202026.pdf
- **Exchange inflows.** Chi, Chu and Hao (arXiv 2411.06327, 2017-2023) find BTC
  flowing into exchanges does *not* predict BTC returns (except one 4-hour test),
  but it does go with calmer prices; USDT flowing into exchanges predicts higher BTC
  returns at hourly steps. Hourly on-chain data is not free, so this is noted only.
  https://arxiv.org/abs/2411.06327

- **News days, checked against a study (added about 21:05 UTC).** A 2025 KSE thesis
  (104 CPI and Fed days, 2020 to May 2025, daily bars) finds BTC swings clearly
  bigger on the day (about +0.8 to +1.0 points of daily range) but **no reliable
  direction** before or after. That is exactly what the new news card shows: a
  size warning, usually "coin flip" for direction. A later version could split
  events by *surprise* (actual minus forecast), which this thesis did not do; that
  needs a free history of the forecasts, not confirmed yet.
  https://kse.ua/wp-content/uploads/2026/05/illia-nazaruk_268722_assignsubmission_file_nazaruk_final_thesis.pdf

- **What this means for the running "Funding mix" paper test.** It trades when
  price trend and funding agree. The 2026 study above found funding by itself says
  nothing about the next week's price, so most of mix_funding's edge, if real, is
  the trend part. Nothing changes tonight (its paper test keeps running as frozen),
  but if it lags the plain trend books over the next months, that is the likely
  reason.

- **A 2025 survey of crypto as an asset class (arXiv 2510.14435).** After 2020,
  short-horizon cross-coin momentum still works (about 2 % a week long-short,
  t 3.7), size and "value" weakened, longer momentum (12 and 24 weeks) and
  volatility sorts were not significant, and the perp carry trade decayed from
  Sharpe 6.45 (2020-2025 whole) to negative in 2025. Correlation with world stocks
  rose from about 1 % to 39 %. This backs keeping our momentum books and treating
  carry as a small extra, not a main engine.
  https://arxiv.org/pdf/2510.14435

- **"Stop for the day/week after a loss" rules (added about 23:10 UTC).** Asked
  because daily stop rules came up on Dec 13. A Journal of Portfolio Management
  study by Samir Varma (about 30 years, dozens of ETFs) finds fixed drawdown
  cut-offs (stop at -10, -15, -20 %) rarely help and often lock in a string of
  small losses by stepping out and back in. Harvey et al.'s *Strategic Risk
  Management* (2021) has a chapter on the same question; only its outline was
  readable here. What does have support is what the bot already does: size every
  position by recent volatility, so risk shrinks when markets get wild without
  switching the system off. A daily stop is still fine as a personal rule for
  manual trading, to limit tilt; it is just not expected to add profit.
  https://samirvarma.substack.com/p/the-stop-loss-that-stops-gains

- **How slow trend has done lately (added about 23:20 UTC).** Three sources,
  read to set expectations for the max_breakout and tsmom paper accounts:
  - A Mar 2026 working paper (BTC and ETH, 2018 to Mar 2026, monthly
    vol-scaled time-series momentum) finds Sharpe 0.82 before the spot ETFs and
    1.22 after, but says itself the difference is not significant (p = 0.58).
    https://zenodo.org/records/19671502
  - Bloomberg (27 Feb 2026): choppy markets in 2025 hurt crypto trend funds;
    one fund (XBTO) then made +13.3% in January 2026 by turning short in the
    last week of the sell-off, with Bitcoin down more than 10%.
    https://www.bloomberg.com/news/articles/2026-02-27/crypto-trend-following-trade-finds-relief-after-sharp-selloff
  - Artemis' cross-coin momentum factor made +11% in Feb 2026 while the market
    factor fell 23%, mostly from shorts in small coins (ARB, OP, LDO), which
    are harder to trade at size than BTC/ETH/SOL.
    https://about.artemis.ai/resources/artemis-crypto-factor-model-analysis-march-2026-update
  What this means for us: it matches the 1.9 holdout (max_breakout made money
  in the bear year). It also says the normal pattern is months of small losses
  in sideways markets, then a few big months when a trend breaks. So a flat or
  slightly red first month on paper is expected and is not a reason to switch
  the book off. Nothing changed in the code.

- **The "1000 similar charts" idea in research (added about 00:05 UTC Dec 14).**
  This is the closest published cousin of your "1000 possibilities" idea, and
  of the similar-days forecast in `signals.py`.
  - Chen, Liu, Wu and Zhou (Nov 2026), US stocks 1993-2025: turn each stock's
    last 20 days into a chart picture, find the 1,000 most similar past charts
    with a vision model, and average what happened next. Out of sample
    (2001-2025) the best version ranks stocks well (equal-weighted Sharpe 6.4
    before costs, about 4.1 after their cost estimate). But: most of the edge is
    in small, hard-to-trade stocks (value-weighted Sharpe is much lower), it
    needs a library of millions of charts across thousands of stocks (using
    only the stock's own history cut the Sharpe to 1.38), and it is one
    backtest from one team, not yet repeated.
    https://arxiv.org/pdf/2611.23723
  - A smaller 2025 paper (S&P 500, five nearest past days by news and macro)
    shows the weak side: on 2024 test data its accuracy was 45-51%, about a
    coin flip, with no costs counted. https://arxiv.org/html/2511.09754v2
  What this means for us: the idea is real, and our K of 1,000 matches theirs.
  Its strength comes from ranking thousands of assets against each other, and
  crypto has perhaps 100-200 coins liquid enough on perps, so expect a much
  weaker version. That is why the dashboard only shows a "chance of up" when
  the forecast proved skill in both test periods, and why it filters no trade
  unless its own pre-registered test in `research_2_0.py` passes on your data.
  A chart-picture version would need a large extra install (torch), so it
  waits for your yes and a later version.

The honest pattern from tonight's reading: most popular "signals" are either too
fast for a laptop bot (sub-second), already priced in after fees, or shown only on
charts picked after the fact. The ideas that keep surviving real tests are slow:
trend over weeks, carry (funding), and sizing by volatility. That is why 2.0 tests
those, and why the paper accounts matter more than new ideas for the next month.
