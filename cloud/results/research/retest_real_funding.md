# Re-score with real funding in the costs (Dec 22 2026)

Made 2026-12-22 13:39 UTC. Guess = Lighter funding where known, else 10 %/yr. Real = Lighter where known, else Hyperliquid's real funding (from June 2023), else 10 %/yr.

| Idea | Sharpe guess (champ) | Sharpe real (champ) | p guess | p real | Verdict guess | Verdict real |
|---|---|---|---|---|---|---|
| mb_weekday_hold | 1.20 (1.29) | 1.14 (1.23) | 0.84 | 0.83 | NO EDGE | NO EDGE |
| mb_weekday_flat | 0.93 (1.29) | 0.88 (1.23) | 0.96 | 0.96 | NO EDGE | NO EDGE |
| ts_weekday_hold | 0.86 (0.86) | 0.82 (0.82) | 0.48 | 0.46 | NO EDGE | NO EDGE |
| ts_weekday_flat | 0.51 (0.86) | 0.47 (0.82) | 0.96 | 0.96 | NO EDGE | NO EDGE |
| mb_10d | 1.42 (1.29) | 1.35 (1.23) | 0.54 | 0.53 | NO EDGE | NO EDGE |
| mb_50d | 1.45 (1.29) | 1.36 (1.23) | 0.63 | 0.64 | NO EDGE | NO EDGE |
| mb_sma200 | 1.53 (1.29) | 1.43 (1.23) | 0.51 | 0.53 | NO EDGE | NO EDGE |
| mb_btc_regime | 1.68 (1.29) | 1.59 (1.23) | 0.39 | 0.40 | NO EDGE | NO EDGE |
| mb_funding_filter | 1.12 (1.29) | 1.10 (1.23) | 0.91 | 0.86 | NO EDGE | NO EDGE |
| mb_long_short | 0.42 (1.29) | 0.40 (1.23) | 0.97 | 0.96 | NO EDGE | NO EDGE |
| ts_56d | 0.79 (0.86) | 0.75 (0.82) | 0.58 | 0.57 | NO EDGE | NO EDGE |
| ts_xs_top4 | 0.27 (0.86) | 0.24 (0.82) | 0.98 | 0.98 | NO EDGE | NO EDGE |
| ts_rsi_pullback | 0.53 (0.86) | 0.60 (0.82) | 0.75 | 0.69 | NO EDGE | NO EDGE |
| combo_mb_ts | 1.12 (1.29) | 1.07 (1.23) | 0.79 | 0.78 | NO EDGE | NO EDGE |
| ts_blend_7_14_28_56 | 0.68 (0.86) | 0.65 (0.82) | 0.83 | 0.82 | NO EDGE | NO EDGE |
| mb_turtle_20_10 | 0.79 (1.29) | 0.72 (1.23) | 0.96 | 0.96 | NO EDGE | NO EDGE |
| mb_bear_short_breakdown | 1.11 (1.29) | 0.99 (1.23) | 0.77 | 0.80 | NO EDGE | NO EDGE |
| mb_bear_short_trend | 0.79 (1.29) | 0.62 (1.23) | 0.86 | 0.89 | NO EDGE | NO EDGE |
| mb_volume_confirm | 1.27 (1.29) | 1.22 (1.23) | 0.35 | 0.33 | NO EDGE | NO EDGE |
| mb_near_52w_high | 0.51 (1.29) | 0.44 (1.23) | 0.97 | 0.97 | NO EDGE | NO EDGE |
| mb_ensemble_10_20_50 | 1.44 (1.29) | 1.37 (1.23) | 0.10 | 0.10 | NO EDGE | NO EDGE |
| ts_btc_regime_200 | 1.35 (0.86) | 1.23 (0.82) | 0.27 | 0.33 | NO EDGE | NO EDGE |
| mb_btc_regime_200 | 1.41 (1.29) | 1.30 (1.23) | 0.88 | 0.88 | NO EDGE | NO EDGE |
| combo_regime_200 | 1.59 (1.29) | 1.47 (1.23) | 0.70 | 0.72 | NO EDGE | NO EDGE |
| ts_low_vol_5 | 0.34 (0.86) | 0.41 (0.82) | 0.89 | 0.83 | NO EDGE | NO EDGE |
| pair_eth_btc | 0.24 (0.86) | 0.27 (0.82) | 0.84 | 0.81 | NO EDGE | NO EDGE |
| mb_smooth_half | 1.05 (1.29) | 0.99 (1.23) | 0.51 | 0.53 | NO EDGE | NO EDGE |
| mb_relative_btc | 0.32 (1.29) | 0.28 (1.23) | 0.95 | 0.95 | NO EDGE | NO EDGE |
| ts_ma50_breadth | 0.83 (0.86) | 0.77 (0.82) | 0.52 | 0.55 | NO EDGE | NO EDGE |
| mb_squeeze_20_120 | 0.67 (1.29) | 0.61 (1.23) | 1.00 | 0.99 | NO EDGE | NO EDGE |
| mb_liquid_top8 | 1.52 (1.29) | 1.41 (1.23) | 0.84 | 0.85 | NO EDGE | NO EDGE |
| mb_hold7 | 0.95 (1.29) | 0.89 (1.23) | 0.91 | 0.90 | NO EDGE | NO EDGE |
| mb_downvol | 1.27 (1.29) | 1.21 (1.23) | 0.82 | 0.81 | NO EDGE | NO EDGE |
| ts_tstat_28_1 | 0.75 (0.86) | 0.68 (0.82) | 0.63 | 0.66 | NO EDGE | NO EDGE |
| mb_top3 | 1.06 (1.29) | 0.98 (1.23) | 0.92 | 0.92 | NO EDGE | NO EDGE |
| ts_skip5 | 0.81 (0.86) | 0.77 (0.82) | 0.62 | 0.59 | NO EDGE | NO EDGE |
| mb_funding_filter_real | 1.12 (1.29) | 1.10 (1.23) | 0.91 | 0.86 | NO EDGE | NO EDGE |
| mb_funding_rise_real | 0.89 (1.29) | 0.90 (1.23) | 0.97 | 0.96 | NO EDGE | NO EDGE |
| mb_volmanaged | 1.10 (1.29) | 1.05 (1.23) | 0.95 | 0.94 | NO EDGE | NO EDGE |
| ts_ewmac_8_32 | 0.95 (0.86) | 0.90 (0.82) | 0.32 | 0.33 | NO EDGE | NO EDGE |
| mb_mkt_mom_7 | 1.21 (1.29) | 1.14 (1.23) | 0.97 | 0.97 | NO EDGE | NO EDGE |
| mb_pyramid_5 | 1.17 (1.29) | 1.10 (1.23) | 0.61 | 0.63 | NO EDGE | NO EDGE |
| mb_pyramid_10 | 1.23 (1.29) | 1.16 (1.23) | 0.76 | 0.78 | NO EDGE | NO EDGE |
| mb_no_spike_25 | 1.18 (1.29) | 1.12 (1.23) | 0.93 | 0.93 | NO EDGE | NO EDGE |
| mb_band_1 | 1.30 (1.29) | 1.23 (1.23) | 0.51 | 0.52 | NO EDGE | NO EDGE |
| ts_mop_365_21 | 0.11 (0.86) | 0.17 (0.82) | 0.95 | 0.93 | NO EDGE | NO EDGE |
| mb_small_tilt | 1.17 (1.29) | 1.13 (1.23) | 0.63 | 0.59 | NO EDGE | NO EDGE |
| mb_trail_3 | 0.61 (1.29) | 0.55 (1.23) | 0.97 | 0.97 | NO EDGE | NO EDGE |

- Verdicts that changed: none.
