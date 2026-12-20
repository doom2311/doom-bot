# Adding to winners: live BTC bot on $15 (history test + Monte Carlo)

Made 2026-12-20 08:26 UTC. History 2023-08-09 to 2026-12-17. Plan: strategies/pyramid_test_plan.md part B. Analysis only: 2.2.1 unchanged.

## History

| Size | Per year | Worst drop | Sharpe | Hit the 30 % stop |
|---|---|---|---|---|
| Plain 2x (today) | +27.3 % | -15.9 % | 1.16 | no |
| 2x, add at +5 %, up to 4x | +29.1 % | -18.7 % | 1.14 | no |
| 2x, add at +10 %, up to 4x | +26.6 % | -16.1 % | 1.12 | no |

## Monte Carlo, one year: As tested

| Size | Typical year | Bad year (1 in 20) | Hit the 30 % stop | Liquidated |
|---|---|---|---|---|
| Plain 2x (today) | +31.8 % | -30.1 % | 5.2 % | 0.00 % |
| 2x, add at +5 %, up to 4x | +33.9 % | -30.3 % | 5.8 % | 0.00 % |
| 2x, add at +10 %, up to 4x | +30.7 % | -30.1 % | 5.2 % | 0.00 % |

## Monte Carlo, one year: Cautious: half the edge

| Size | Typical year | Bad year (1 in 20) | Hit the 30 % stop | Liquidated |
|---|---|---|---|---|
| Plain 2x (today) | +10.3 % | -32.0 % | 14.9 % | 0.00 % |
| 2x, add at +5 %, up to 4x | +10.7 % | -32.1 % | 15.9 % | 0.00 % |
| 2x, add at +10 %, up to 4x | +9.2 % | -32.0 % | 15.1 % | 0.00 % |
