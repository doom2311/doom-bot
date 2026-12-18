# Sizing study: breakout book (Monte Carlo, history test)

Made 2026-12-18 03:37 UTC from 1227 days (2023-08-09 to 2026-12-17). Realised yearly volatility at the 10 % target: 12.8 %. Most leverage used at 10 %: 1.58x.

5,000 one-year paths, 20-day blocks. Scaling is linear (costs scale too); the 30x and margin caps were never close at these sizes.

## As tested

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +15.0 % | -3.9 % | 12 % | 0.0 % | 0.0 % |
| 15 % | +22.7 % | -6.0 % | 13 % | 0.3 % | 0.0 % |
| 20 % | +30.5 % | -8.1 % | 13 % | 4.0 % | 0.0 % |
| 30 % | +46.7 % | -12.7 % | 14 % | 26.2 % | 2.9 % |

## Cautious: half the edge

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +5.8 % | -11.5 % | 34 % | 0.3 % | 0.0 % |
| 15 % | +8.4 % | -17.0 % | 35 % | 9.2 % | 0.1 % |
| 20 % | +10.5 % | -22.2 % | 36 % | 29.8 % | 2.9 % |
| 30 % | +14.3 % | -31.9 % | 37 % | 71.5 % | 25.5 % |

Reading: the safety line suggested on Dec 13 was a chance of a 30 % drop below about 5 %. Paper books stay at 10 % until forward days confirm the edge; this table only says how far size could go later.
