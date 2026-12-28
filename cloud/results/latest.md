# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-27** (UTC). Run at 2026-12-28 01:11 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 17 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +3.58 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 14 day(s) so far.
- Equity **$999.01** (-0.10 %); worst drop -0.14 %.
- Normal range if the backtest is right: -2.8 % to 3.6 % (down 42 % of the time).
- Held now (0.041x in total):
  - TRX: long 4.1 % of the account ($40.76) from 0.28642

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 14 day(s) so far.
- Equity **$999.64** (-0.04 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.016x in total):
  - AAVE: long 1.6 % of the account ($16.39) from 94.216

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 12 day(s) so far.
- Equity **$999.84** (-0.02 %); worst drop -0.67 %.
- Normal range: no backtest number to compare with.
- Held now (0.042x in total):
  - TRX: long 4.2 % of the account ($42.29) from 0.28642

Fake money only. Nothing here sends an order or uses a key.
