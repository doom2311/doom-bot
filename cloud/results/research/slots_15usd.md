# Size check: $15 account, fixed $10 positions (history test + Monte Carlo)

Made 2026-12-15 14:49 UTC. History 2023-08-09 to 2026-12-14 (1224 days), 18 coins, research prices.
Assumptions are in slots_mc.py. Maintenance margin is assumed, not read from Lighter.

## History (no Monte Carlo)

| Case | Daily stop | Total | Worst drop | Days holding | Avg / max leverage | Days a stop hit |
|---|---|---|---|---|---|---|
| 1 position | none | +118.8 % | -30.0 % | 50 % | 0.34x / 0.85x | 0 |
| 1 position | $0.30 | +63.6 % | -32.0 % | 50 % | 0.34x / 0.81x | 185 |
| 2 positions | none | +88.9 % | -45.3 % | 50 % | 0.55x / 1.63x | 0 |
| 2 positions | $0.30 | +53.8 % | -29.2 % | 50 % | 0.55x / 1.53x | 370 |
| 3 positions | none | +147.0 % | -41.0 % | 50 % | 0.71x / 2.38x | 0 |
| 3 positions | $0.30 | +33.9 % | -37.2 % | 50 % | 0.70x / 2.12x | 426 |
| 5 positions | none | +338.1 % | -26.5 % | 50 % | 0.93x / 3.86x | 0 |
| 5 positions | $0.30 | -47.2 % | -82.2 % | 50 % | 0.91x / 3.86x | 446 |
| BTC only, 1 position | none | +42.3 % | -8.0 % | 14 % | 0.09x / 0.80x | 0 |
| BTC only, 1 position | $0.30 | +34.9 % | -11.2 % | 14 % | 0.09x / 0.80x | 27 |

## Monte Carlo, one year: As tested

| Case | Daily stop | Typical year | Bad year (1 in 20) | Losing year | 30 % drop | 50 % drop | Lose over 90 % | Liquidated |
|---|---|---|---|---|---|---|---|---|
| 1 position | none | +31.4 % | -56.0 % | 29 % | 51.9 % | 18.8 % | 1.12 % | 0.98 % |
| 1 position | $0.30 | +13.2 % | -55.2 % | 40 % | 48.1 % | 14.5 % | 0.30 % | 0.00 % |
| 2 positions | none | +24.7 % | -100.0 % | 37 % | 76.7 % | 41.8 % | 8.32 % | 7.26 % |
| 2 positions | $0.30 | +10.7 % | -58.6 % | 41 % | 57.7 % | 19.3 % | 0.44 % | 0.04 % |
| 3 positions | none | +38.9 % | -100.0 % | 35 % | 82.4 % | 49.4 % | 13.94 % | 12.78 % |
| 3 positions | $0.30 | +5.1 % | -74.3 % | 46 % | 72.1 % | 30.0 % | 1.30 % | 0.08 % |
| 5 positions | none | +85.2 % | -100.0 % | 29 % | 83.0 % | 50.4 % | 16.80 % | 15.38 % |
| 5 positions | $0.30 | -17.0 % | -85.9 % | 63 % | 84.9 % | 47.9 % | 2.96 % | 0.16 % |
| BTC only, 1 position | none | +11.5 % | -8.3 % | 18 % | 0.0 % | 0.0 % | 0.00 % | 0.00 % |
| BTC only, 1 position | $0.30 | +9.3 % | -9.8 % | 22 % | 0.0 % | 0.0 % | 0.00 % | 0.00 % |

## Monte Carlo, one year: Cautious: half the edge

| Case | Daily stop | Typical year | Bad year (1 in 20) | Losing year | 30 % drop | 50 % drop | Lose over 90 % | Liquidated |
|---|---|---|---|---|---|---|---|---|
| 1 position | none | +13.7 % | -75.9 % | 41 % | 65.6 % | 29.9 % | 2.76 % | 2.20 % |
| 1 position | $0.30 | +3.7 % | -65.2 % | 47 % | 58.9 % | 21.4 % | 0.76 % | 0.14 % |
| 2 positions | none | +10.6 % | -100.0 % | 45 % | 82.6 % | 49.3 % | 12.20 % | 10.38 % |
| 2 positions | $0.30 | +2.6 % | -67.7 % | 48 % | 66.2 % | 26.5 % | 0.96 % | 0.06 % |
| 3 positions | none | +14.5 % | -100.0 % | 44 % | 88.1 % | 59.7 % | 20.70 % | 18.08 % |
| 3 positions | $0.30 | -0.1 % | -79.3 % | 50 % | 76.1 % | 34.1 % | 2.20 % | 0.04 % |
| 5 positions | none | +22.6 % | -100.0 % | 45 % | 92.1 % | 67.5 % | 31.18 % | 29.52 % |
| 5 positions | $0.30 | -9.7 % | -82.5 % | 58 % | 81.1 % | 41.6 % | 1.80 % | 0.12 % |
| BTC only, 1 position | none | +5.2 % | -14.6 % | 35 % | 0.1 % | 0.0 % | 0.00 % | 0.00 % |
| BTC only, 1 position | $0.30 | +4.1 % | -15.0 % | 37 % | 0.0 % | 0.0 % | 0.00 % | 0.00 % |

## Per position: liquidation distance and how often history got there

Isolated $2 margin at 5x on a $10 position: liquidated when the price falls 20 % minus the maintenance margin (about 19 % for BTC/ETH, 18 % for 20x coins, 15 % for 10x coins).

| Case | Positions opened | Worst fall from entry | Fell 10 %+ | Fell 15 %+ (10x coins liquidated) | Fell 19 %+ |
|---|---|---|---|---|---|
| 1 position | 403 | -61.3 % | 12 | 4 | 3 |
| 2 positions | 642 | -61.3 % | 25 | 7 | 5 |
| 3 positions | 797 | -61.3 % | 31 | 12 | 7 |
| 5 positions | 986 | -61.3 % | 39 | 14 | 9 |
| BTC only, 1 position | 82 | -8.2 % | 0 | 0 | 0 |
