# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-30** (UTC). Run at 2026-12-31 00:59 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 18 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +5.06 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 17 day(s) so far.
- Equity **$994.79** (-0.52 %); worst drop -0.56 %.
- Normal range if the backtest is right: -3.1 % to 4.0 % (down 41 % of the time).
- Held now (0.184x in total):
  - TRX: long 8.3 % of the account ($82.47) from 0.28671
  - ETH: long 3.8 % of the account ($37.40) from 1595.31
  - BTC: long 3.3 % of the account ($32.43) from 49978.6
  - UNI: long 3.0 % of the account ($30.34) from 4.9126

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 17 day(s) so far.
- Equity **$1,000.23** (+0.02 %); worst drop -0.16 %.
- Normal range: no backtest number to compare with.
- Held now (0.03x in total):
  - AAVE: long 2.4 % of the account ($24.01) from 96.7
  - UNI: long 0.6 % of the account ($5.70) from 4.9126

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 15 day(s) so far.
- Equity **$995.47** (-0.45 %); worst drop -1.11 %.
- Normal range: no backtest number to compare with.
- Held now (0.2x in total):
  - TRX: long 8.4 % of the account ($83.32) from 0.28671
  - ETH: long 3.8 % of the account ($37.83) from 1595.31
  - BTC: long 3.3 % of the account ($32.75) from 49978.6
  - UNI: long 3.1 % of the account ($30.66) from 4.9126
  - NEAR: long 1.5 % of the account ($14.93) from 2.55202

Fake money only. Nothing here sends an order or uses a key.
