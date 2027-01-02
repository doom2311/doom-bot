# Doom Bot cloud: paper results (fake money)

- Last whole day: **2027-01-01** (UTC). Run at 2027-01-02 01:00 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 17 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -0.47 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 19 day(s) so far.
- Equity **$992.07** (-0.79 %); worst drop -0.84 %.
- Normal range if the backtest is right: -3.2 % to 4.3 % (down 41 % of the time).
- Held now (0.049x in total):
  - NEAR: long 4.9 % of the account ($48.61) from 2.58948

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 19 day(s) so far.
- Equity **$998.49** (-0.15 %); worst drop -0.17 %.
- Normal range: no backtest number to compare with.
- Held now (0.145x in total):
  - TRX: long 3.3 % of the account ($33.25) from 0.2849
  - AAVE: long 2.5 % of the account ($24.86) from 92.157
  - UNI: long 1.8 % of the account ($17.97) from 4.6486
  - ADA: long 0.8 % of the account ($7.99) from 0.12234
  - ETH: long 0.7 % of the account ($7.39) from 1549.45
  - BNB: long 0.7 % of the account ($7.29) from 449.477
  - SOL: long 0.7 % of the account ($7.09) from 58.595
  - LTC: long 0.7 % of the account ($7.09) from 39.217
  - XLM: long 0.7 % of the account ($6.89) from 0.10447
  - DOT: long 0.7 % of the account ($6.49) from 0.50936
  - BTC: long 0.6 % of the account ($6.39) from 47347.8
  - BCH: long 0.6 % of the account ($6.19) from 180.354
  - FIL: long 0.5 % of the account ($5.49) from 0.42938

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 17 day(s) so far.
- Equity **$992.45** (-0.76 %); worst drop -1.41 %.
- Normal range: no backtest number to compare with.
- Held now (0.046x in total):
  - NEAR: long 4.6 % of the account ($45.65) from 2.58948

Fake money only. Nothing here sends an order or uses a key.
