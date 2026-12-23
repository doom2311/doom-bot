# Research (history tests, fake money)

Updated 2026-12-23 05:38 UTC. Prices: Hyperliquid (cached), 2023-01-01 to 2026-12-22, 20 coins. Ideas tested: 50. Strict luck bar for 50 ideas: p < 0.0010.

Funding: real Lighter funding on 84 % of coin-days; the rest assume longs pay 10 %/year.

| Idea | vs | Sharpe | Champion | Last 365 d | Champion 365 d | Worst drop | p | Verdict |
|---|---|---|---|---|---|---|---|---|
| mb_btc_regime | max_breakout | 1.69 | 1.30 | 1.12 | 0.86 | -5.9 % | 0.39 | NO EDGE |
| combo_regime_200 | max_breakout | 1.60 | 1.30 | 1.15 | 0.86 | -10.6 % | 0.71 | NO EDGE |
| mb_sma200 | max_breakout | 1.54 | 1.30 | 0.98 | 0.86 | -8.7 % | 0.51 | NO EDGE |
| mb_liquid_top8 | max_breakout | 1.53 | 1.30 | 1.07 | 0.86 | -5.2 % | 0.84 | NO EDGE |
| mb_50d | max_breakout | 1.45 | 1.30 | 0.28 | 0.86 | -10.2 % | 0.63 | NO EDGE |
| mb_ensemble_10_20_50 | max_breakout | 1.44 | 1.30 | 0.90 | 0.86 | -8.2 % | 0.10 | NO EDGE |
| mb_10d | max_breakout | 1.42 | 1.30 | 1.18 | 0.86 | -7.4 % | 0.55 | NO EDGE |
| mb_btc_regime_200 | max_breakout | 1.41 | 1.30 | 1.06 | 0.86 | -5.9 % | 0.88 | NO EDGE |
| ts_btc_regime_200 | tsmom_28_5 | 1.36 | 0.90 | 0.81 | -0.13 | -11.4 % | 0.30 | NO EDGE |
| mb_band_1 | max_breakout | 1.30 | 1.29 | 1.06 | 0.86 | -4.8 % | 0.51 | NO EDGE |
| mb_funding_rise | max_breakout | 1.30 | 1.30 | 0.86 | 0.86 | -8.0 % | 1.00 | NO EDGE |
| mb_volume_confirm | max_breakout | 1.28 | 1.30 | 0.90 | 0.86 | -10.9 % | 0.35 | NO EDGE |
| mb_funding_filter | max_breakout | 1.28 | 1.30 | 0.82 | 0.86 | -8.9 % | 0.56 | NO EDGE |
| mb_downvol | max_breakout | 1.27 | 1.30 | 0.82 | 0.86 | -8.1 % | 0.82 | NO EDGE |
| mb_pyramid_10 | max_breakout | 1.23 | 1.29 | 0.85 | 0.86 | -7.8 % | 0.76 | NO EDGE |
| mb_mkt_mom_7 | max_breakout | 1.21 | 1.29 | 0.74 | 0.86 | -9.5 % | 0.97 | NO EDGE |
| mb_weekday_hold | max_breakout | 1.21 | 1.30 | 0.62 | 0.86 | -10.1 % | 0.84 | NO EDGE |
| mb_no_spike_25 | max_breakout | 1.18 | 1.29 | 0.60 | 0.86 | -9.8 % | 0.93 | NO EDGE |
| mb_small_tilt | max_breakout | 1.17 | 1.29 | 0.66 | 0.86 | -7.0 % | 0.63 | NO EDGE |
| mb_pyramid_5 | max_breakout | 1.17 | 1.29 | 0.81 | 0.86 | -8.4 % | 0.61 | NO EDGE |
| combo_mb_ts | max_breakout | 1.15 | 1.30 | 0.28 | 0.86 | -13.4 % | 0.77 | NO EDGE |
| mb_funding_filter_real | max_breakout | 1.12 | 1.29 | 0.86 | 0.86 | -8.0 % | 0.91 | NO EDGE |
| mb_bear_short_breakdown | max_breakout | 1.11 | 1.30 | 1.44 | 0.86 | -8.5 % | 0.77 | NO EDGE |
| mb_volmanaged | max_breakout | 1.11 | 1.29 | 0.82 | 0.86 | -8.6 % | 0.95 | NO EDGE |
| mb_top3 | max_breakout | 1.06 | 1.30 | -0.25 | 0.86 | -10.0 % | 0.92 | NO EDGE |
| mb_smooth_half | max_breakout | 1.05 | 1.30 | 0.66 | 0.86 | -14.9 % | 0.51 | NO EDGE |
| mb_hold7 | max_breakout | 0.95 | 1.30 | 0.26 | 0.86 | -16.5 % | 0.91 | NO EDGE |
| ts_ewmac_8_32 | tsmom_28_5 | 0.95 | 0.87 | 0.15 | -0.20 | -14.5 % | 0.32 | NO EDGE |
| mb_weekday_flat | max_breakout | 0.94 | 1.30 | 0.95 | 0.86 | -5.5 % | 0.96 | NO EDGE |
| ts_weekday_hold | tsmom_28_5 | 0.90 | 0.90 | -0.19 | -0.13 | -12.9 % | 0.48 | NO EDGE |
| mb_funding_rise_real | max_breakout | 0.89 | 1.29 | 0.14 | 0.86 | -8.3 % | 0.97 | NO EDGE |
| ts_ma50_breadth | tsmom_28_5 | 0.84 | 0.87 | 0.10 | -0.22 | -18.9 % | 0.52 | NO EDGE |
| ts_56d | tsmom_28_5 | 0.83 | 0.90 | 0.26 | -0.13 | -12.6 % | 0.57 | NO EDGE |
| ts_skip5 | tsmom_28_5 | 0.81 | 0.87 | -0.25 | -0.21 | -13.5 % | 0.62 | NO EDGE |
| mb_turtle_20_10 | max_breakout | 0.81 | 1.30 | 0.27 | 0.86 | -17.0 % | 0.96 | NO EDGE |
| mb_bear_short_trend | max_breakout | 0.78 | 1.30 | 1.52 | 0.86 | -11.0 % | 0.87 | NO EDGE |
| ts_tstat_28_1 | tsmom_28_5 | 0.75 | 0.87 | -0.98 | -0.21 | -18.1 % | 0.63 | NO EDGE |
| ts_blend_7_14_28_56 | tsmom_28_5 | 0.74 | 0.90 | -0.17 | -0.13 | -16.0 % | 0.80 | NO EDGE |
| mb_squeeze_20_120 | max_breakout | 0.67 | 1.30 | 0.69 | 0.86 | -10.1 % | 1.00 | NO EDGE |
| mb_trail_3 | max_breakout | 0.61 | 1.29 | 0.27 | 0.87 | -15.6 % | 0.97 | NO EDGE |
| ts_rsi_pullback | tsmom_28_5 | 0.58 | 0.90 | 0.07 | -0.13 | -7.3 % | 0.74 | NO EDGE |
| ts_weekday_flat | tsmom_28_5 | 0.54 | 0.90 | -0.29 | -0.13 | -12.4 % | 0.97 | NO EDGE |
| mb_near_52w_high | max_breakout | 0.52 | 1.30 | -0.60 | 0.86 | -18.6 % | 0.97 | NO EDGE |
| carry_neg_7 | tsmom_28_5 | 0.44 | 0.82 | -0.99 | -0.07 | -16.3 % | 0.74 | NO EDGE |
| mb_long_short | max_breakout | 0.43 | 1.30 | -0.52 | 0.86 | -14.1 % | 0.97 | NO EDGE |
| ts_low_vol_5 | tsmom_28_5 | 0.41 | 0.90 | -1.24 | -0.13 | -20.2 % | 0.88 | NO EDGE |
| pair_eth_btc | tsmom_28_5 | 0.32 | 0.90 | 1.18 | -0.13 | -16.5 % | 0.83 | NO EDGE |
| mb_relative_btc | max_breakout | 0.31 | 1.30 | -1.36 | 0.86 | -25.7 % | 0.96 | NO EDGE |
| ts_xs_top4 | tsmom_28_5 | 0.29 | 0.90 | -1.22 | -0.13 | -22.7 % | 0.98 | NO EDGE |
| ts_mop_365_21 | tsmom_28_5 | 0.13 | 0.87 | -1.47 | -0.22 | -19.6 % | 0.95 | NO EDGE |

Weekend days move 77 % as much as weekdays (weekend_check.md).

A NEW CHALLENGER only starts a fake-money paper book. Promotion needs 28+ forward days and the strict check in weekly_review.md.
