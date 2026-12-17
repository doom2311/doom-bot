# Sizing study: breakout book (Monte Carlo, history test)

Made 2026-12-17 03:37 UTC from 1226 days (2023-08-09 to 2026-12-16). Realised yearly volatility at the 10 % target: 12.8 %. Most leverage used at 10 %: 1.58x.

5,000 one-year paths, 20-day blocks. Scaling is linear (costs scale too); the 30x and margin caps were never close at these sizes.

## As tested

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +15.0 % | -3.9 % | 12 % | 0.0 % | 0.0 % |
| 15 % | +22.8 % | -6.0 % | 13 % | 0.3 % | 0.0 % |
| 20 % | +30.7 % | -8.3 % | 13 % | 4.2 % | 0.0 % |
| 30 % | +46.5 % | -12.7 % | 14 % | 25.9 % | 3.1 % |

## Cautious: half the edge

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +5.9 % | -11.6 % | 34 % | 0.2 % | 0.0 % |
| 15 % | +8.4 % | -17.0 % | 35 % | 9.3 % | 0.1 % |
| 20 % | +10.7 % | -22.3 % | 36 % | 30.2 % | 3.1 % |
| 30 % | +14.2 % | -32.0 % | 37 % | 71.0 % | 25.8 % |

Reading: the safety line suggested on Dec 13 was a chance of a 30 % drop below about 5 %. Paper books stay at 10 % until forward days confirm the edge; this table only says how far size could go later.
