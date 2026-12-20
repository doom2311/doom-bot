# Confidence test: do breakouts where more signals agree win more?

Made 2026-12-20 08:21 UTC, plan in strategies/confidence_test_plan.md (written first). History 2023-08-09 to 2026-12-17, research prices.

## All 20 coins (main test)

- Trades: 1289. Score 4-5: 469 trades, average +0.97 %, 36 % won. Score 0-2: 416 trades, average +1.33 %, 38 % won.
- Score vs result (Spearman): -0.067, luck p = 0.993. Shuffled inside each month: -0.067, p = 0.997.

| Score | Trades | Average result | Won |
|---|---|---|---|
| 0 | 1 | -0.60 % | 0 % |
| 1 | 115 | -0.02 % | 30 % |
| 2 | 300 | +1.86 % | 41 % |
| 3 | 404 | +1.13 % | 38 % |
| 4 | 399 | +0.84 % | 34 % |
| 5 | 70 | +1.71 % | 46 % |

## BTC only (the live bot's coin)

- Trades: 82. Score 4-5: 38 trades, average +1.52 %, 39 % won. Score 0-2: 17 trades, average -0.07 %, 24 % won.
- Score vs result (Spearman): +0.011, luck p = 0.462. Shuffled inside each month: +0.011, p = 0.469.

| Score | Trades | Average result | Won |
|---|---|---|---|
| 1 | 3 | -1.73 % | 0 % |
| 2 | 14 | +0.29 % | 29 % |
| 3 | 27 | +0.52 % | 33 % |
| 4 | 32 | +1.63 % | 38 % |
| 5 | 6 | +0.94 % | 50 % |

## How much the five points move together (all coins)

| | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| 1. RSI above 50 | 1.00 | 0.10 | 0.08 | -0.02 | -0.01 |
| 2. above 200-day average | 0.10 | 1.00 | 0.42 | -0.02 | -0.01 |
| 3. also at 50-day high | 0.08 | 0.42 | 1.00 | 0.08 | -0.01 |
| 4. volume above 20-day average | -0.02 | -0.02 | 0.08 | 1.00 | 0.04 |
| 5. funding below its 30-day median | -0.01 | -0.01 | -0.01 | 0.04 | 1.00 |

Each point on its own (all coins): average result with the point vs without it.

- RSI above 50: +1.16 % with (1281 trades) vs -1.58 % without
- above 200-day average: +0.99 % with (817 trades) vs +1.40 % without
- also at 50-day high: +1.47 % with (680 trades) vs +0.77 % without
- volume above 20-day average: +1.29 % with (842 trades) vs +0.85 % without
- funding below its 30-day median: +0.19 % with (253 trades) vs +1.37 % without

## Verdict

- **NO EDGE.** High-score breakouts did not win clearly more than low-score ones (plan: p < 0.05 on all coins and a positive link on BTC). Step 2 (2x/3x/4x by score) is not run.
