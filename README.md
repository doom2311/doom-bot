> **Cloud paper bot (new, Dec 14 2026):** the `cloud/` folder runs the two paper books
> (max_breakout and the 28-day trend) on GitHub Actions every day at 5:45 AM IST, with no
> laptop. Results: `cloud/results/latest.md`. How it works: `cloud/README.md`.
> Fake money only; no keys anywhere in this repo.

# Doom Bot 2.0

A crypto perpetuals research bot for the Lighter exchange that **tests itself
before it trusts itself**. It trades **fake money only**: it never sends an
order and never needs an exchange key.

## Start here (Windows)

Unzip this over your old folder (your `results\` folder stays). Then, in the
black window (`cmd`) inside the `trading-bot` folder:

```
pip install -r requirements.txt
python app.py
```

That is all. Keep the black window open. The dashboard opens at
http://127.0.0.1:8050. If `python` isn't found, use `py` instead.

The first start tidies old files away (they are moved into `archive\`, never
deleted), then starts every paper test and the first automatic re-test. The
re-test takes a few minutes; the dashboard keeps working while it runs.

## What you see

1. **Open positions** (top): every fake-money position right now, with live
   prices, entry price and profit or loss. "Hedged" rows belong to the funding
   harvest test: they earn funding, so they have no price profit.
2. **Signal strength**: one headline bar first (the share of all trend checks,
   across all coins, that say up, and which coins have 5 or 6 of 6), then for
   each coin, six trend checks (is the price higher
   than 7, 14, 28, 56 and 112 days ago, and at a 20-day high?). The bar is
   how many agree. **It is agreement, not a chance of winning.** Under it:
   - whether strong readings were followed by better days in the past;
   - your "1000 possibilities" idea: the 1000 most similar past days and
     where the price went 3 days later (the range that held 8 in 10 of them).
     An up-or-down chance (P(up)) is shown **only** if it beat a plain guess
     both before and inside the last 12 months. Until then you see the range
     only.
3. **Big US news coming**: the next CPI, Fed decision and US jobs report, and
   how big BTC's moves were after past events of the same kind (resized to
   this week's jumpiness). Direction is shown only when past events lean
   clearly one way; usually it says "coin flip". Use it for stop distance and
   size, not to pick a side.
4. **Paper tests so far**: each fake-money account, how it is doing, and
   whether that is inside the normal range for its backtest.
5. **Automatic testing**: what the last nightly re-test found. "Run tests
   now" starts it early.
6. **Data feeds**: which data sources answer, and the log.

## What runs by itself (while `app.py` is open)

| when | what |
|---|---|
| all the time | the 1.7 paper tests (mix_funding and smc_trendline at 1, 2, 3 % risk) |
| every hour | the 1.9 paper tests (max_breakout and the 28-day trend at half size) and the 2.0 automatic paper tests |
| every minute | Crypto.com order-book recorder (paper filter only) |
| every day, 6:10 AM India | nightly re-test: new data, signal strength, the 1000-similar-days check, past news-day moves, any 2.0 research test not run yet |
| once a week | every 1.9 and 2.0 test again from scratch on the newest data |
| 1st of the month | the monthly report, `results\doom_bot_report_<date>.md` |
| when a 2.0 test passes | it gets its own fake-money account the next day (at most 4), settings frozen that day |

If the laptop was off, the paper tests catch up on the missed hours when it
starts again, and the nightly re-test runs at start-up if the last one is over
20 hours old.

## Commands you might still want

```
python nightly.py --full       redo the weekly part now
python nightly.py --monthly    write the monthly report now
python monthly_report.py       the same report, on its own
python test_backtester.py      the self-tests (all should say PASS)
python research_2_0.py         the 2.0 research by hand
python service.py              the dashboard for a server (needs a password, see DEPLOY.md)
```

The old 1.2 and 1.5 forward tests no longer run by themselves. Their files
stay in `results\`; `python forward_test.py --catch-up` still runs them.

## What 2.0 tests (all written down before any real result)

See `RESEARCH_2_0.md`. Ten new settings: seven ideas from the reading
(lottery coins, your 1000-similar-days idea traded, panic buying after very
negative funding, new highs only when the trend checks agree, BTC/ETH trend
only when option fear is low, coin-vs-coin momentum only when coins spread
out, alts-or-BTC-or-cash), a combined book, a funding harvest (short the perp,
hold the coin, collect funding; no direction bet) and coin-vs-coin momentum
with BTC's part removed. Most will fail. That is the normal result: from 939
settings tried in 1.0 to 1.9, two or three were worth a paper test.

The rules: the last 12 months are never used to pick anything; costs are
counted, and again at double; a "luck bar" counts all 949 settings ever tried;
Deflated Sharpe and PBO check for overfitting. Passing means a paper test, never
real money. Real money only ever starts on your own yes, with your own key, run
by you (see `REAL_MONEY.md`).

## Files

- `app.py`, `web\` - the dashboard. `live.py` - what it shows.
- `autorun.py`, `side_jobs.py`, `nightly.py` - what runs by itself.
- `event_odds.py` - how BTC moved after past CPI, Fed and jobs-report days (`python event_odds.py`).
- `signals.py` - signal strength and the 1000-similar-days forecast.
- `research_2_0.py`, `RESEARCH_2_0.md` - the 2.0 tests and the reading behind them.
- `forward_1_9.py`, `forward_2_0.py`, `forward_test.py` - the paper tests.
- `monthly_report.py` - the monthly report.
- `service.py`, `DEPLOY.md`, `AMPLE_PLAN.md` - running it on a server (a plan only; nothing is set up).
- `archive\` - older versions' files, kept so nothing is lost. `archive\README_1_9.md` is the
  old readme with the full 1.0 to 1.9 story.
  To run an old script again, copy it from `archive\` back into the main folder and
  run it there (from inside `archive\` it can't find the bot's other files).
- `CHANGELOG.md` - what changed in every version.

## Safety

- Fake money only. No code here sends an order or reads an exchange key.
- Optional keys (for example a free CoinGecko key) are read only from a local
  `.env` file, never from chat, code, a web address or a log.
- The dashboard listens only on your own computer unless you run
  `service.py`, which refuses to start without a password.
