# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-19** (UTC). Run at 2026-12-20 00:58 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 16 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -1.07 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 6 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -1.9 % to 2.3 % (down 45 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 6 day(s) so far.
- Equity **$1,000.20** (+0.02 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.008x in total):
  - LTC: long 0.8 % of the account ($8.40) from 43.826

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 4 day(s) so far.
- Equity **$1,006.60** (+0.66 %); worst drop -0.01 %.
- Normal range: no backtest number to compare with.
- Held now (0.23x in total):
  - TRX: long 3.6 % of the account ($36.24) from 0.28326
  - AVAX: long 1.9 % of the account ($19.33) from 6.138
  - XRP: long 1.8 % of the account ($18.42) from 0.793195
  - ADA: long 1.8 % of the account ($18.42) from 0.13355
  - LINK: long 1.8 % of the account ($18.02) from 7.90533
  - ETH: long 1.6 % of the account ($16.51) from 1563.82
  - BNB: long 1.6 % of the account ($16.41) from 454.404
  - SOL: long 1.6 % of the account ($15.90) from 60.271
  - LTC: long 1.6 % of the account ($15.70) from 43.826
  - DOGE: long 1.5 % of the account ($14.90) from 0.050155
  - DOT: long 1.4 % of the account ($14.39) from 0.59563
  - AAVE: long 1.4 % of the account ($14.39) from 96.37
  - UNI: long 1.3 % of the account ($13.09) from 4.5547

Fake money only. Nothing here sends an order or uses a key.
