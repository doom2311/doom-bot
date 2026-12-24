# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-23** (UTC). Run at 2026-12-24 01:03 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 12 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -1.09 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 10 day(s) so far.
- Equity **$1,000.06** (+0.01 %); worst drop 0.0 %.
- Normal range if the backtest is right: -2.4 % to 3.0 % (down 43 % of the time).
- Held now (0.028x in total):
  - TRX: long 2.8 % of the account ($27.80) from 0.2843

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 10 day(s) so far.
- Equity **$999.82** (-0.02 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.02x in total):
  - LTC: long 2.0 % of the account ($19.90) from 42.264

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 8 day(s) so far.
- Equity **$1,001.51** (+0.15 %); worst drop -0.51 %.
- Normal range: no backtest number to compare with.
- Held now (0.037x in total):
  - TRX: long 3.7 % of the account ($36.96) from 0.2843

Fake money only. Nothing here sends an order or uses a key.
