# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-25** (UTC). Run at 2026-12-26 01:02 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 13 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +4.88 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 12 day(s) so far.
- Equity **$1,000.44** (+0.04 %); worst drop 0.0 %.
- Normal range if the backtest is right: -2.7 % to 3.3 % (down 43 % of the time).
- Held now (0.172x in total):
  - TRX: long 5.9 % of the account ($59.13) from 0.28611
  - LINK: long 3.0 % of the account ($29.71) from 7.94823
  - XRP: long 2.9 % of the account ($29.01) from 0.818395
  - ETH: long 2.8 % of the account ($27.71) from 1588.37
  - BNB: long 2.7 % of the account ($26.71) from 467.791

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 12 day(s) so far.
- Equity **$999.82** (-0.02 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.016x in total):
  - LTC: long 1.1 % of the account ($10.80) from 42.2
  - AAVE: long 0.5 % of the account ($5.10) from 95.516

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 10 day(s) so far.
- Equity **$1,002.35** (+0.23 %); worst drop -0.51 %.
- Normal range: no backtest number to compare with.
- Held now (0.258x in total):
  - TRX: long 7.2 % of the account ($72.67) from 0.28611
  - LINK: long 3.6 % of the account ($36.59) from 7.94823
  - XRP: long 3.5 % of the account ($35.58) from 0.818395
  - ETH: long 3.4 % of the account ($34.08) from 1588.37
  - BNB: long 3.3 % of the account ($32.88) from 467.791
  - SOL: long 1.7 % of the account ($16.74) from 61.336
  - BTC: long 1.6 % of the account ($15.64) from 49895
  - BCH: long 1.5 % of the account ($14.73) from 187.629

Fake money only. Nothing here sends an order or uses a key.
