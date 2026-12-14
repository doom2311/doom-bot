# Doom Bot 1.8 research notes

## Why 1.8 looks somewhere new

Every strategy from 1.0 to 1.7 traded one coin at a time with entry signals,
and the best real result was a Sharpe of about 0.9. That is below the "luck
bar": after 900 settings have been tried, a Sharpe this high can happen by
chance (Bailey and López de Prado, "The Deflated Sharpe Ratio", 2014).

Profit is Sharpe times risk. You can buy more profit with more risk, but a
low Sharpe makes the drops bigger and more frequent. So 1.8 looks for
**different** sources of profit and **mixes** them. When two strategies
don't move together, mixing them raises the Sharpe, and so the profit at the
same risk.

## The rules every idea had to pass

- Our costs: spread and slippage per coin (0.015 % majors, 0.04 % mid coins,
  0.08 % others, each side), plus funding at every payment. Every idea is
  also run at 2x costs and has to stay profitable.
- Walk-forward: pick settings on 365 days, trade the next 90 days unseen,
  then move on.
- Holdout: the last 12 months are never used for picking. The settings
  picked just before them are frozen and run once. An idea that loses there
  fails, however good it looked before.
- Luck bar: every setting ever tried counts (920 including 1.8).
- Gross leverage is capped at 30x, and a liquidation check runs on the worst
  move inside every candle.

## The ideas and where they come from

| Family | What it does | Source and evidence |
|---|---|---|
| xs_momentum | long the coins that rose most, short the ones that fell most | Liu, Tsyvinski and Wu, "Common Risk Factors in Cryptocurrency", Journal of Finance 2022 (momentum is one of three crypto factors) |
| ts_momentum | each coin long or short by its own trend, sized by its volatility | Moskowitz, Ooi and Pedersen, "Time Series Momentum", JFE 2012; volatility sizing: Moreira and Muir, "Volatility-Managed Portfolios", JF 2017 |
| trend_fast | hourly trend on BTC, ETH, SOL and others | Zarattini, Pagani and Barbon, "Catching Crypto Trends: A Tactical Approach for Bitcoin and Altcoins" (2025) |
| carry | short the coins whose longs pay the most funding, long the cheapest | Schmeling, Schrimpf and Todorov, "Crypto Carry", BIS Working Paper 1087 (later in Management Science): carry is large and crash-prone |
| funding_extreme | per coin: short when funding is far above its own past (crowded longs), buy when far below | exchange notes (e.g. Kraken's funding-rate guide). Anecdotes only, no published test, so it is treated as a long shot |
| reversal | the opposite of the last 1 to 3 days' winners and losers | Zaremba et al., "Up or down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets", IRFA 2021 |
| pairs | two related coins (ETH vs BTC and others): bet that their gap returns to normal | standard statistical arbitrage; works only while the pair stays linked |
| max_breakout | buy a coin at its new 10, 20 or 50-day high (optionally also at a new low) | Quantpedia, "Trend-following and Mean-reversion in Bitcoin" and "Revisiting Trend-following and Mean-reversion Strategies in Bitcoin": the MAX rule held up after 2022, the MIN rule did not. Their figures are before costs |
| overnight_max | at a 10-day high, hold only outside US stock hours | Quantpedia, "How to Profitably Trade Bitcoin's Overnight Sessions?" (most of the gain came outside 10 am to 4 pm New York) |
| night_window | hold from 21:00 to 23:00 UTC, optionally only in high-volatility months | Quantpedia, "The Seasonality of Bitcoin" (weaker in 2022 to 2023) |
| mtf_macd | hourly MACD buy only when the daily MACD agrees | Quantpedia, "How to Design a Simple Multi-Timeframe Trend Strategy on Bitcoin" (Sharpe 0.33 without the daily filter, 0.80 with it, before costs) |
| weekday | hold each coin on the weekdays that did best over the past year | Quantpedia's day-of-the-week articles on crypto |
| hours | hold during the hours of the day that did best over the past year | same idea, hour by hour |
| lead_lag | after a big BTC hour, hold the other coins in BTC's direction for 1 to 4 hours | mixed evidence: arXiv 2205.00974 (2022) finds altcoins lead BTC at 4 hours, not the other way round |
| flush | after a fast fall while open interest drops (forced selling), buy | liquidation-cascade idea; uses Binance open interest, BTC/ETH/SOL from 2021-12 |

## Ideas that were checked and not added

- **Kronos** (github.com/shiyu-coder/Kronos, MIT licence, arXiv 2508.02739):
  a model trained on candles that predicts the next candles. Its paper's
  backtest is on Chinese stocks with no costs. An independent 5-minute BTC
  test found its forecasts no better than a random walk. It is in
  `kronos_check.py` as an optional test on the holdout only, because it
  needs torch and a download from Hugging Face.
- **Perp vs spot basis** ("Fundamentals of Perpetual Futures", He, Manela,
  Ross and von Wachter, arXiv 2212.06888): the strongest result in the
  papers, but it needs a spot leg (buy spot, short the perp). Lighter is
  perps only, so the bot can't trade it.
- **Paid data** (CoinGlass liquidations, order-flow feeds): left out, as
  agreed.

## How to size what passes

`montecarlo.py` builds 10,000 one-year paths by gluing random 20-day blocks
of each strategy's real out-of-sample days. For sizes from 10 % to 80 %
yearly volatility it reports the typical year, the worst 5 % of years and the
chance of a 20, 30 or 50 % drop. The suggested size is the largest where a
30 % drop happens in fewer than 5 % of years. The 1.6 champions
(mix_funding, smc_trendline) get the same table at 1, 2 and 3 % risk per
trade.

## What "edge" means here

An idea only counts if it passes every test above **and** the holdout.
Even then, if its Sharpe is under the top of the luck bar, it may be luck.
The forward paper test (`forward_1_8.py`) is the real judge.
