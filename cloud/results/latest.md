# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-24** (UTC). Run at 2026-12-25 01:05 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 11 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: +3.43 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 11 day(s) so far.
- Equity **$1,000.23** (+0.02 %); worst drop 0.0 %.
- Normal range if the backtest is right: -2.6 % to 3.2 % (down 43 % of the time).
- Held now (0.093x in total):
  - TRX: long 4.8 % of the account ($47.71) from 0.2861
  - LINK: long 2.4 % of the account ($23.91) from 7.92487
  - BNB: long 2.2 % of the account ($21.71) from 463.736

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 11 day(s) so far.
- Equity **$999.96** (-0.00 %); worst drop -0.06 %.
- Normal range: no backtest number to compare with.
- Held now (0.016x in total):
  - LTC: long 1.6 % of the account ($15.50) from 42.577

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 9 day(s) so far.
- Equity **$1,001.70** (+0.17 %); worst drop -0.51 %.
- Normal range: no backtest number to compare with.
- Held now (0.172x in total):
  - TRX: long 6.4 % of the account ($64.41) from 0.2861
  - LINK: long 3.2 % of the account ($32.25) from 7.92487
  - BNB: long 2.9 % of the account ($29.25) from 463.736
  - XRP: long 1.7 % of the account ($17.23) from 0.810849
  - SOL: long 1.5 % of the account ($15.33) from 61.194
  - BTC: long 1.4 % of the account ($14.22) from 49203.3

Fake money only. Nothing here sends an order or uses a key.
