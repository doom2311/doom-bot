# Leverage check: $15 account, BTC only (history test + Monte Carlo)

Made 2026-12-18 13:28 UTC. History 2023-08-09 to 2026-12-17 (1227 days). BTC held on 14 % of days.
Lighter's real BTC rules: smallest order $10, maintenance margin 1.2 %. Analysis only: 2.2's live settings are unchanged.
Worst BTC fall inside one day in this history: -21.1 %.

## History

| Size | Total | Per year | Worst drop | Hit the 30 % stop | Liquidated |
|---|---|---|---|---|---|
| Current (one $10 order) | +42.3 % | +11.1 % | -8.0 % | no | no |
| 2x | +166.9 % | +33.9 % | -27.8 % | no | no |
| 3x | +264.0 % | +46.9 % | -38.7 % | no | no |

## Monte Carlo, one year: As tested

| Size | Typical year | Bad year (1 in 20) | Losing year | Hit the 30 % stop | Lose 90 %+ | Liquidated |
|---|---|---|---|---|---|---|
| Current (one $10 order) | +11.3 % | -7.7 % | 19 % | 0.0 % | 0.00 % | 0.00 % |
| 2x | +29.7 % | -30.1 % | 24 % | 5.3 % | 0.00 % | 0.00 % |
| 3x | +37.3 % | -33.2 % | 30 % | 17.7 % | 0.00 % | 0.00 % |

## Monte Carlo, one year: Cautious: half the edge

| Size | Typical year | Bad year (1 in 20) | Losing year | Hit the 30 % stop | Lose 90 %+ | Liquidated |
|---|---|---|---|---|---|---|
| Current (one $10 order) | +4.6 % | -13.4 % | 35 % | 0.0 % | 0.00 % | 0.00 % |
| 2x | +6.6 % | -32.0 % | 43 % | 15.5 % | 0.00 % | 0.00 % |
| 3x | -0.7 % | -34.7 % | 50 % | 35.2 % | 0.00 % | 0.00 % |

Liquidation distance (whole $15 account behind one position, maintenance 1.2 %): at 2x BTC has to fall about 49 % in a day, at 3x about 33 %. The 30 % total stop is checked only once a day, so a big fall inside a day can go past it.
