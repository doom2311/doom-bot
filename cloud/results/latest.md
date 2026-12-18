# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-17** (UTC). Run at 2026-12-18 01:00 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 13 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -5.80 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 4 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -1.6 % to 1.8 % (down 46 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 4 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.0x in total):
  - nothing (cash)

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 2 day(s) so far.
- Equity **$999.88** (-0.01 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.084x in total):
  - AVAX: long 2.1 % of the account ($21.30) from 5.916
  - LTC: long 1.7 % of the account ($17.30) from 41.102
  - DOT: long 1.6 % of the account ($16.00) from 0.56993
  - UNI: long 1.5 % of the account ($15.40) from 3.9783
  - FIL: long 1.4 % of the account ($14.00) from 0.42907

Fake money only. Nothing here sends an order or uses a key.
