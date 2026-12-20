# Three tests: more profit at the same ~5 % stop chance ($15, Lighter rules)

Made 2026-12-20 10:37 UTC. History 2023-08-09 to 2026-12-17. Plan: strategies/three_tests_plan.md. Analysis only: 2.2.1 unchanged.
Stop chance = chance of hitting the 30 % stop in a year (Monte Carlo). Size = largest of 2x-4x with a stop chance of at most 5.5 %.

| Version | Size | Per year (history) | Worst drop | Sharpe | Typical year (MC) | Stop chance | Stop chance, half edge |
|---|---|---|---|---|---|---|---|
| Today: BTC, daily stop check | 2x | +27.3 % | -15.9 % | 1.16 | +31.8 % | 5.2 % | 14.9 % |
| 1. Hourly stop check (1 % slip), same size | 2x | +27.3 % | -15.9 % | 1.16 | +31.6 % | 8.2 % | 19.2 % |
| 1. Hourly stop check (2 % slip), same size | 2x | +27.3 % | -15.9 % | 1.16 | +31.6 % | 8.2 % | 19.2 % |
| 2. 10/20/50-day blend on BTC, sized to ~5 % | 2x | +26.6 % | -12.0 % | 1.17 | +31.1 % | 2.5 % | 6.5 % |
| 3. BTC + ETH, half each | none fits | | | | | over 5.5 % at 2x | |

## Pass or fail (ideas 2 and 3: beat today's BTC 2x on return and Sharpe, luck p < 0.025)

- 2. 10/20/50-day blend on BTC at 2x: +26.6 %/yr vs +27.3 %, Sharpe 1.17 vs 1.16, luck p = 0.616. **NO EDGE**
- 3. BTC + ETH: no size keeps the stop chance near 5 %. NO EDGE.

## Size search (stop chance as tested)

- 1. Hourly stop (1 % slip): 2x 8.2 %, 2.5x 15.9 %, 3x 23.7 %, 3.5x 31.1 %, 4x 37.0 %
- 2. Blend: 2x 2.5 %, 2.5x 6.5 %, 3x 11.2 %, 3.5x 16.1 %, 4x 21.0 %
- 3. BTC + ETH: 2x 11.5 %, 2.5x 19.6 %, 3x 26.9 %, 3.5x 33.0 %, 4x 37.9 %
- Today's BTC, daily check: 2x 5.2 %, 2.5x 10.9 %, 3x 16.7 %, 3.5x 22.7 %, 4x 26.9 %

## Notes
- Hourly stop: it hits the stop MORE often (8.2 % vs 5.2 % at 2x), because it also sells on dips inside a day that
  were back up by the close. The slip size only changes how much is lost when it hits, not how often. This model uses
  each day's lowest price; real hourly checks see hourly prices and miss some of the sharpest dips, so the true number
  is somewhere between 5.2 % and 8.2 %. Either way it is not lower, so it gives no room for more size.
- GitHub: standard runners are free with no minute limit for public repos, so an hourly check would cost $0. GitHub
  starts scheduled runs late at busy times (the 2.2 runs have started 40-56 minutes late), so "hourly" would be uneven.
- Blend: at 2x the blend has about the same return (+26.6 % vs +27.3 %/yr) with a smaller worst drop (-12.0 % vs
  -15.9 %) and half the stop chance (2.5 % vs 5.2 %). At 2.5x its stop chance is 6.5 %, above the bar. The return
  difference is luck-sized (p = 0.62). The same blend is already in paper testing on all coins.
- BTC + ETH: ETH swings more than BTC and mostly breaks out at the same time, so splitting raises the stop chance
  (11.5 % at 2x) instead of lowering it.
