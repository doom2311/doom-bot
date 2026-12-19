# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-18** (UTC). Run at 2026-12-19 00:59 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 12 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -3.89 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 5 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -1.8 % to 2.1 % (down 45 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 5 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.004x in total):
  - LTC: long 0.4 % of the account ($4.20) from 41.767

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 3 day(s) so far.
- Equity **$1,003.66** (+0.37 %); worst drop -0.01 %.
- Normal range: no backtest number to compare with.
- Held now (0.175x in total):
  - TRX: long 3.6 % of the account ($35.73) from 0.28085
  - AVAX: long 1.9 % of the account ($19.07) from 6.0553
  - ADA: long 1.8 % of the account ($18.17) from 0.1311
  - LINK: long 1.8 % of the account ($17.76) from 7.83644
  - ETH: long 1.6 % of the account ($16.46) from 1515.52
  - LTC: long 1.5 % of the account ($15.46) from 41.767
  - DOT: long 1.4 % of the account ($14.25) from 0.58342
  - AAVE: long 1.4 % of the account ($13.95) from 96.367
  - UNI: long 1.3 % of the account ($12.95) from 4.3548
  - FIL: long 1.2 % of the account ($12.04) from 0.46736

Fake money only. Nothing here sends an order or uses a key.
