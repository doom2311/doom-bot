# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-21** (UTC). Run at 2026-12-22 01:03 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 12 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -5.37 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 8 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -2.2 % to 2.7 % (down 44 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 8 day(s) so far.
- Equity **$999.61** (-0.04 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.018x in total):
  - LTC: long 1.8 % of the account ($18.29) from 41.681

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 6 day(s) so far.
- Equity **$1,002.66** (+0.27 %); worst drop -0.39 %.
- Normal range: no backtest number to compare with.
- Held now (0.0x in total):
  - nothing (cash)

Fake money only. Nothing here sends an order or uses a key.
