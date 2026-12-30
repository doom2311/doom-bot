# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-29** (UTC). Run at 2026-12-30 01:02 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 15 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +1.02 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 16 day(s) so far.
- Equity **$994.86** (-0.51 %); worst drop -0.56 %.
- Normal range if the backtest is right: -3.0 % to 3.9 % (down 42 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 16 day(s) so far.
- Equity **$998.64** (-0.14 %); worst drop -0.16 %.
- Normal range: no backtest number to compare with.
- Held now (0.023x in total):
  - AAVE: long 2.4 % of the account ($23.47) from 90.607

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 14 day(s) so far.
- Equity **$995.53** (-0.45 %); worst drop -1.1 %.
- Normal range: no backtest number to compare with.
- Held now (0.0x in total):
  - nothing (cash)

Fake money only. Nothing here sends an order or uses a key.
