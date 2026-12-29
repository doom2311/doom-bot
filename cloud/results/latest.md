# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-28** (UTC). Run at 2026-12-29 01:52 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 17 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +2.99 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 15 day(s) so far.
- Equity **$998.70** (-0.13 %); worst drop -0.17 %.
- Normal range if the backtest is right: -2.9 % to 3.7 % (down 42 % of the time).
- Held now (0.082x in total):
  - AAVE: long 4.1 % of the account ($41.35) from 97.108
  - UNI: long 4.0 % of the account ($40.25) from 4.633

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 15 day(s) so far.
- Equity **$1,000.15** (+0.01 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.023x in total):
  - AAVE: long 2.3 % of the account ($22.70) from 97.108

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 13 day(s) so far.
- Equity **$999.52** (-0.05 %); worst drop -0.7 %.
- Normal range: no backtest number to compare with.
- Held now (0.085x in total):
  - AAVE: long 4.3 % of the account ($42.78) from 97.108
  - UNI: long 4.2 % of the account ($41.68) from 4.633

Fake money only. Nothing here sends an order or uses a key.
