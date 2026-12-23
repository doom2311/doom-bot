# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-22** (UTC). Run at 2026-12-23 01:06 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 14 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +0.95 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 9 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -2.3 % to 2.8 % (down 44 % of the time).
- Held now (0.028x in total):
  - TRX: long 2.8 % of the account ($27.80) from 0.28338

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 9 day(s) so far.
- Equity **$999.95** (-0.00 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.024x in total):
  - LTC: long 2.4 % of the account ($23.90) from 42.485

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 7 day(s) so far.
- Equity **$1,002.66** (+0.27 %); worst drop -0.39 %.
- Normal range: no backtest number to compare with.
- Held now (0.111x in total):
  - TRX: long 5.2 % of the account ($52.44) from 0.28338
  - BNB: long 1.6 % of the account ($15.64) from 461.18
  - SOL: long 1.5 % of the account ($15.04) from 60.381
  - BTC: long 1.4 % of the account ($14.24) from 48025.1
  - DOGE: long 1.4 % of the account ($13.64) from 0.051249

Fake money only. Nothing here sends an order or uses a key.
