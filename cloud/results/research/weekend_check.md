# Weekend check

Question (the user's view): do Saturday and Sunday move sideways?

Average size of one coin's daily move (up or down), all coins, by UTC day:

| Day | Since 2023-01-01 | Last 365 days |
|---|---|---|
| Mon | 3.05 % | 2.45 % |
| Tue | 2.74 % | 2.36 % |
| Wed | 3.08 % | 2.44 % |
| Thu | 3.02 % | 3.15 % |
| Fri | 3.17 % | 3.09 % |
| Sat | 2.20 % | 2.01 % |
| Sun | 2.46 % | 2.12 % |

Weekend days move 77 % as much as weekdays (all data).

Champion books' average profit per day, by the day a position was held:

| Book | Mon-Fri avg | Sat-Sun avg |
|---|---|---|
| max_breakout | +0.037 % | +0.057 % |
| tsmom_28_5 | +0.019 % | +0.037 % |

The tests mb_weekday_* and ts_weekday_* in latest.md answer whether skipping weekends would have made more or less money.
