# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-26** (UTC). Run at 2026-12-27 01:02 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 11 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +3.71 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 13 day(s) so far.
- Equity **$999.10** (-0.09 %); worst drop -0.13 %.
- Normal range if the backtest is right: -2.7 % to 3.5 % (down 43 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 13 day(s) so far.
- Equity **$999.78** (-0.02 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.016x in total):
  - AAVE: long 1.1 % of the account ($10.50) from 94.943
  - LTC: long 0.6 % of the account ($5.60) from 42.142

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 11 day(s) so far.
- Equity **$999.97** (-0.00 %); worst drop -0.66 %.
- Normal range: no backtest number to compare with.
- Held now (0.0x in total):
  - nothing (cash)

Fake money only. Nothing here sends an order or uses a key.
