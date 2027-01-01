# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-31** (UTC). Run at 2027-01-01 01:09 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 17 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +3.76 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 18 day(s) so far.
- Equity **$993.57** (-0.64 %); worst drop -0.69 %.
- Normal range if the backtest is right: -3.2 % to 4.1 % (down 41 % of the time).
- Held now (0.046x in total):
  - ETH: long 4.6 % of the account ($45.60) from 1598.71

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 18 day(s) so far.
- Equity **$999.56** (-0.04 %); worst drop -0.16 %.
- Normal range: no backtest number to compare with.
- Held now (0.052x in total):
  - AAVE: long 2.4 % of the account ($24.39) from 94.511
  - TRX: long 1.6 % of the account ($16.09) from 0.28641
  - UNI: long 1.2 % of the account ($11.69) from 4.8008

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 16 day(s) so far.
- Equity **$993.92** (-0.61 %); worst drop -1.26 %.
- Normal range: no backtest number to compare with.
- Held now (0.045x in total):
  - ETH: long 4.5 % of the account ($44.23) from 1598.71

Fake money only. Nothing here sends an order or uses a key.
