# Doom Bot cloud: paper results (fake money)

- Last whole day: **2026-12-16** (UTC). Run at 2026-12-17 01:00 UTC.
- Prices: **Lighter** (18 coins). Tried: Lighter ok (18 coins, 11 s).
- Funding unit: percent. Self-tests: passed.

- For comparison, BTC held since 2026-12-14: -7.47 %.

## champion/max_breakout  (max_breakout {'lookback': 20, 'variant': 'max'}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 3 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range if the backtest is right: -1.4 % to 1.6 % (down 46 % of the time).
- Held now (0.0x in total):
  - nothing (cash)

## champion/tsmom_28_5  (tsmom_28_5_sliced {}, 10 % yearly volatility)

- Started 2026-12-14 with $1,000; 3 day(s) so far.
- Equity **$1,000.00** (+0.00 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.0x in total):
  - nothing (cash)

## challenger/mb_ensemble_10_20_50  (combo {'parts': [['max_breakout', {'lookback': 10, 'variant': 'max'}], ['max_breakout', {'lookback': 20, 'variant': 'max'}], ['max_breakout', {'lookback': 50, 'variant': 'max'}]]}, 10 % yearly volatility)

- Started 2026-12-16 with $1,000; 1 day(s) so far.
- Equity **$999.97** (-0.00 %); worst drop 0.0 %.
- Normal range: no backtest number to compare with.
- Held now (0.016x in total):
  - TRX: long 1.6 % of the account ($16.10) from 0.27985

Fake money only. Nothing here sends an order or uses a key.
