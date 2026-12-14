# Doom Bot research notes (1.5, December 2026)

What the evidence says about making money with a trading bot, and what
Doom Bot takes from it. Short on purpose. "Read" means I read the paper or
page itself; "known" means a standard reference I did not re-read tonight.

## 1. What actually earns money (with real evidence)

**Trend following / time-series momentum.** The best-documented edge in
futures markets.
- Moskowitz, Ooi, Pedersen, "Time Series Momentum" (2012, Journal of
  Financial Economics; SSRN 2089463). Read (abstract). In 58 futures
  markets, the last 1 to 12 months of return predict the next month; it
  partly reverses later, and it does best in extreme markets.
- Hurst, Ooi, Pedersen, "A Century of Evidence on Trend-Following
  Investing" (2017). Known. Positive in every decade for over 100 years,
  across many markets, and it tends to make money in crashes.
- Rozario et al., "A Decade of Evidence of Trend Following Investing in
  Cryptocurrencies" (2020, arXiv 2009.12155). Read. Trend rules on crypto
  did well in walk-forward tests. Their headline return is far larger than
  anything we can trust, because crypto's early years were extreme.
- Liu and Tsyvinski, "Risks and Returns of Cryptocurrency" (2021, Review
  of Financial Studies). Known. Strong time-series momentum in crypto.
- Books: Robert Carver, *Systematic Trading* (2015); Andreas Clenow,
  *Following the Trend* (2013). Known. Both say the same practical things:
  trade many markets, keep rules simple, size by volatility, expect long
  flat periods.

**What this means for Doom Bot.** doom_mix is already a trend system
(200-period trend filter, breakouts, ATR stops). 1.4 showed its edge
needs time: the passing setup held trades for about 57 hours on average,
and a forced 24-hour close cut its Sharpe from 0.81 to 0.03. That matches
the research: trend profits come from the few long moves.

## 2. What does NOT earn money (for people like us)

- **High leverage and fast trading.** The CFTC's 2024 study of retail
  futures traders (read): the median trader lost money, about the 60th
  percentile only broke even, the more often people traded the more they
  lost, and bigger margin went with bigger losses. A public blog that ran
  17 versions of a crypto day-trading bot at 10x and 20x lost 97 % or more
  in every one (read, mql5 blog). Industry surveys put first-year retail
  crypto losers at about 84 % (read, nftevening; a survey, weak source).
- **Our own tests agree.** 1-minute limit-order trading lost even before
  costs (1.3). All five one-day ideas had no edge (1.4). Fixed 10x and 20x
  were liquidated in 1.0; fixed 5x lost 65 %.
- **Famous "profitable algos" you can buy or copy.** Results shown online
  are picked from many tries (the losers are not shown), usually backtests
  without real costs, often over-fitted. I found no public bot with an
  audited multi-year live record on crypto perps. Funds that do well
  (trend-following CTAs) use exactly the boring recipe above.

## 3. How much to risk (position sizing)

- **Volatility targeting.** Harvey, Hoyle, Korgaonkar, Rattray, Sargaison,
  Van Hemert, "The Impact of Volatility Targeting" (2018, Journal of
  Portfolio Management). Read. Scaling positions down when markets get
  wild raises Sharpe a little for risky assets (US stocks about 0.40 to
  about 0.5), does little for others, and consistently cuts the worst
  losses and drawdowns. Moreira and Muir, "Volatility-Managed Portfolios"
  (2017, Journal of Finance). Known. Similar result.
- **Kelly sizing.** The Kelly formula gives the bet size that grows money
  fastest, but only if you know your edge exactly. We never do, so
  practitioners use a quarter to a half of it (Thorp; MacLean, Thorp,
  Ziemba; Carver). Over-betting is far worse than under-betting: at twice
  Kelly, expected growth is zero.
- **What Doom Bot does.** Risk a fixed small part of the account per trade
  (1 % now), with the stop 3 x ATR away and leverage capped at 5x. 1.5
  tests 0.5 %, 1 %, 1.5 %, 2 % and volatility targeting at 20/30/40 % a
  year (`python sizing_research.py`). The rule for picking, fixed in
  advance: the smallest risk whose Sharpe is within 0.05 of the best
  passing one. Money first.

## 4. The luck problem (the most important honest point)

- Bailey and Lopez de Prado, "The Deflated Sharpe Ratio" (2014). Known.
  Harvey, Liu, Zhu, "...and the Cross-Section of Expected Returns" (2016).
  Known. When you try many strategies, the best backtest looks good by
  luck alone. After about 486 settings over roughly 6 years of test data,
  a worthless strategy can show a Sharpe of about 0.85 (if our tries act
  like ~30 separate ideas) to 1.25 (if every try were independent).
- Our best setup shows 0.80, below that luck bar. So the backtest alone
  does **not** prove an edge. That is why every new version has to run on live prices with fake
  money first (the forward tests), and why real money waits for at least
  a few months of forward results.

## 5. Rules Doom Bot follows because of this research

1. Trend following on several coins (BTC, ETH, SOL), not one.
2. Let winners run; no forced time exit. Book part of the profit at 2R so
   a winner cannot turn into a loss; the stop never moves.
3. Risk about 1 % per trade, leverage never above 5x.
4. Every change is tested on unseen data, then on live prices with fake
   money, before it can touch real money.
5. Count every try, and be suspicious of good numbers.
