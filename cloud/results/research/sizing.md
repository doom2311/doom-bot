# Sizing study: breakout book (Monte Carlo, history test)

Made 2026-12-16 03:37 UTC from 1225 days (2023-08-09 to 2026-12-15). Realised yearly volatility at the 10 % target: 12.8 %. Most leverage used at 10 %: 1.58x.

5,000 one-year paths, 20-day blocks. Scaling is linear (costs scale too); the 30x and margin caps were never close at these sizes.

## As tested

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +15.1 % | -4.0 % | 12 % | 0.0 % | 0.0 % |
| 15 % | +22.9 % | -6.3 % | 12 % | 0.3 % | 0.0 % |
| 20 % | +30.9 % | -8.6 % | 13 % | 4.0 % | 0.0 % |
| 30 % | +47.1 % | -13.2 % | 13 % | 25.2 % | 3.2 % |

## Cautious: half the edge

| Target volatility | Typical year | Bad year (1 in 20) | Chance of a losing year | Chance of a 20 % drop | Chance of a 30 % drop |
|---|---|---|---|---|---|
| 10 % | +5.9 % | -11.7 % | 34 % | 0.3 % | 0.0 % |
| 15 % | +8.5 % | -17.3 % | 35 % | 9.5 % | 0.1 % |
| 20 % | +10.9 % | -22.6 % | 35 % | 29.5 % | 3.1 % |
| 30 % | +14.6 % | -32.4 % | 37 % | 71.3 % | 25.0 % |

Reading: the safety line suggested on Dec 13 was a chance of a 30 % drop below about 5 %. Paper books stay at 10 % until forward days confirm the edge; this table only says how far size could go later.
