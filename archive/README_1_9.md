# Doom Bot 1.9

A BTC perpetuals bot for the Lighter exchange that **tests itself before it
trusts itself**. It trades **paper money only**: it never sends an order and
never needs an exchange key. (1.7's optional Claude and tradingdigits keys
go in a local `.env` file, never in chat or code.)

## Start here (Windows)

1. Install Python 3.11 or newer from python.org. Tick **"Add python.exe to PATH"** in the installer.
2. Open this folder, click the address bar, type `cmd`, press Enter. A black window opens.
3. Type these, one at a time:

```
pip install -r requirements.txt
python run_all.py
python app.py
```

If `python` isn't found, use `py` instead (`py run_all.py`).

- `run_all.py` downloads BTC and ETH history, runs the self-tests, tests every
  strategy honestly, and writes `results\report.md`. The first run takes a while
  (downloads plus testing); later runs only download what's new.
- `app.py` opens the dashboard in your browser at http://127.0.0.1:8050.
  Keep the black window open while you use it. Ctrl+C closes it.

Once a month:

```
python monthly_report.py
```

It downloads the newest data, re-tests everything, summarises last month's
paper trading and daily learning, and writes one file:
`results\doom_bot_report_<date>.md`. Send that file back in the chat; it's
what the next version (1.1, 2.0, ...) is built from.

## The dashboard

- **Live BTC price and candles** (1m to 4h). Price comes from Lighter's live
  stream; if that's blocked it switches to Binance's live stream, then to
  asking the app every 3 seconds. The label next to the price says which.
- **Start / Stop paper trading**, with a Mode list:
  - **3-coin forward test** (1.2, the default): the frozen 1.1 portfolio on
    live BTC, ETH and SOL prices with fake money. Its card shows each coin,
    every trade and a chart of the bot against simply holding the 3 coins.
    It needs 30 days or more before the result means much.
  - **BTC only, UNPROVEN**: the best BTC strategy even though it didn't pass.
  - **BTC only**: starts only with a strategy that passed every check.
- **Run full test** = `run_all.py` from a button. **Run today's learning** =
  the daily learning step now instead of waiting.
- **Position sizing**: risk per trade, leverage cap (max 20x), volatility
  target, daily loss limit. Bad values are refused.
- Paper account, open position with live PnL, equity curve, trade list with
  markers on the chart, the strategy test table, what each part of the Doom
  mix earned, daily learning decisions, market regime, and a live log.

## How Doom Bot decides (and why)

### What's in the mix

Doom Bot doesn't copy one trader's setup. It starts from ideas that have
published evidence on BTC, plus your ingredients (RSI, 200-day average,
supply/demand zones, trend lines, news) as candidate parts. Each part votes
long, short or flat. Every test window, each part's weight is set from how
well it did on the year before (never on the period being tested). Parts
that lost money get zero weight, so they are dropped automatically.

| part | idea | evidence |
|---|---|---|
| trend_30d, breakout_14d, ema_100_400 | follow long trends (weeks, not hours) | strongest evidence for BTC; Sharpe about 1.1 to 1.35 in research, but uneven year to year ([arXiv 2009.12155](https://ar5iv.labs.arxiv.org/html/2009.12155)) |
| sma200_daily | your 200-day average as a trend filter | classic long-trend filter |
| trendline_7d | your trend lines, as a 7-day regression slope | trend following |
| swing_zones | your supply/demand zones, as confirmed swing highs/lows | support/resistance |
| rsi_dips | your RSI, buying dips only in an uptrend | hourly BTC returns show short-term reversal ([Ledger](https://ledger.pitt.edu/ojs/ledger/article/view/213)) |
| calm_bands | Bollinger reversion only when the market is calm | reversion works in quiet markets, fails in trends |
| funding_fade | fade extreme funding | weak evidence ([BraveNewCoin](https://bravenewcoin.com/insights/testing-theory-is-perpetual-swap-funding-rate-predictive)); kept small |
| news filter | no new trades 2 h around FOMC and US jobs reports | crypto reacts to FOMC ([NY Fed](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr1052.pdf)) |

There's also a machine-learning model (`ml_boosting`, gradient boosting on
returns, RSI, distance from averages, volatility and funding), trained only
on past data in every window.

All of these, plus the single rules, are tested the same way. The report says
which parts earned weight and whether the news filter helped.

### The checks (the "gate")

Every number is **out of sample**: settings are picked on one year, then traded
on the next 3 months they never saw, repeated across the whole history. A
strategy passes only if:

1. Sharpe ratio at least 0.8
2. Profitable in at least 60 % of the 3-month test periods
3. Still profitable when all costs are doubled
4. Worst drop from a peak smaller than 35 %
5. Better Sharpe than simply buying and holding BTC
6. The same rules, re-tuned the same way, also pass on **ETH**

128 settings get tried, so one of them can look good by luck. The ETH check is
there to catch that.

### How it learns

- **Every day** (while paper trading, or with the button): each strategy that
  passed the gate re-picks its settings on data that ends 30 days ago and is
  scored on the last 30 days. If something beats the current **champion**, it
  becomes the **challenger** and paper trades in the shadow. It replaces the
  champion only after 14 days, if it made more than the champion over those
  days, still beats it on the unseen 30 days, and passes the ETH check. Every
  decision is logged (`results\learning.json`) and goes into the monthly report.
- **Every 30 days**: the whole test runs again on new data. If the champion
  no longer passes, it's replaced by the new candidate, or paper trading pauses.
- Between promotions the strategy's settings never change. A bot that rewrites
  itself after every trade mostly learns noise.

### Leverage

The bot chooses leverage itself, from risk rather than a fixed number: it
risks a set % of the account per trade (default 1 %), so leverage = risk ÷
distance to the stop, capped (default 5x, max 20x) and kept below the level
where Lighter would liquidate before the stop. The report also shows what
fixed 1x, 5x, 10x and 20x would have done; with hourly BTC moves, fixed 20x
usually gets liquidated.

## 1.9: fewer tests, fixed in advance, stricter checks

Run these after unzipping 1.9 over your folder (your `results\` stays):

```
python test_backtester.py
python research_1_9.py
python verdict_1_9.py
python forward_1_9.py
python orderbook.py --once
python coin_rank.py
python app.py
```

The two middle checks take a few seconds each: `orderbook.py --once` shows
whether Crypto.com's order book can be read from your laptop, and
`coin_rank.py` does the same for CoinGecko. If either prints a problem,
send it to me; nothing else depends on them.

- `research_1_9.py` reuses the 20 coins 1.8 downloaded and only adds new
  days (a few minutes). It runs 9 tests that were written down, with their
  settings, before any result was seen (see `RESEARCH_1_9.md`, section 4).
  If it stops, run it again. `--fresh` starts over.
- New checks: **Deflated Sharpe** (does the result beat the best of 939
  lucky tries?) and **PBO** (how often "pick the best backtest" picks a dud).
- Lighter's own leverage limit per coin is now respected in every test
  (BTC/ETH 50x, SOL 25x, most others 10x to 20x).
- The Lighter market-list error from 1.8 is fixed.
- A second, independent engine recomputes each passing test day by day;
  the report prints both Sharpe numbers, which should match.
- The Monte Carlo suggests a size only if it stays safe when the real edge
  is half what the backtest shows. Backtests usually look better than live
  trading, so this keeps the suggested size from being too big.
- **Profit ladder** (top of the report and on the dashboard): the same
  edges at bigger sizes, with the typical month, the typical year and the
  drop that comes with each. The arrow marks the largest size where a 30 %
  drop stays under 5 % even if the edge is only half as good. It is the
  honest way to make more from what we have: size is not a new test, so it
  does not raise the luck bar.
  When the marked size sits within a point of the 5 % line, the report
  says "borderline" and names the next size down as the cautious choice
  (a different random draw could have moved the arrow).
- `forward_1_9.py` paper-tests whatever passed, plus max_breakout at half
  size, each with its own $1,000 of fake money. The dashboard updates it
  every hour. mix_funding at 2 % risk keeps running in the 1.7 test.
  Each position shows its dollar size; a * means it is below the smallest
  order Lighter takes, so it could not be placed at that account size.
  Under each strategy it also shows the account size that would let every
  current position be placed.
  It also shows a normal range: where 90 % of results should be by now if
  the backtest is right. A loss inside that range is normal; below it,
  something may be broken.
- **Order book (new, from Crypto.com):** while `python app.py` runs (the page need not be open) it
  records the BTC, ETH and SOL perpetual order books from Crypto.com's free
  public data every minute (no key, no account) into `results\orderbook\`,
  and shows the live lean (buyers vs sellers waiting) and trade flow.
  `python orderbook.py` records without the dashboard; `--once` takes one
  snapshot to check it works. Free order-book history does not exist, so
  this is our own history, starting today. A separate paper test runs the
  best 1.9 strategy twice, plain and with a book filter (skip a buy when
  sellers outweigh buyers by more than 0.3, and the other way round for a
  sell). It is Crypto.com's book, not Lighter's, and it needs several weeks
  of recording before it means anything. It does not change any backtest,
  pass or the luck count.
- **Coin ranks (new, from CoinGecko):** once a day the dashboard reads
  each coin's market-cap rank from CoinGecko's free public data (no key
  needed) into `results\coin_rank\`. From the first saved day on, the 1.9
  paper tests stop holding a coin that falls out of the top 100. This fixes,
  going forward, the backtest's flattering habit of using only coins that
  are big today. `python coin_rank.py` reads today's ranks and prints ours.
  If CoinGecko ever refuses without a key, a free demo key goes in `.env`
  as `COINGECKO_API_KEY=...`. Paper tests only; no backtest changes.
- **Data feeds table:** the dashboard's 1.9 card shows whether each outside
  feed is working (Crypto.com book, CoinGecko ranks). CoinMarketCap token
  unlocks are not built in 1.9 (see the changelog).
- After 2 or more weeks of recording: `python orderbook_check.py` asks
  whether the book's lean pointed the right way for the next hour and the
  next day, with a pass rule written before any data existed.
- Optional: `python gate_check_1_9.py` runs the same checks on hundreds of
  fake markets, to show how often they raise a false alarm and how often
  they find a real edge.
- Optional: `python bear_stress_1_9.py` plants a 2026-shaped crash year on
  fake coins, with and without sudden short squeezes, and shows what each
  test does in it (about 1 minute).
- Optional: `python hour_check_1_9.py` tests one published rule (buy BTC
  at 22:00 UTC, sell at 00:00) only on the years after its 2022 paper, at
  0 to 4 bp of spread. I expect it to fail; it costs a few seconds to check.
- After research_1_9.py (and again after any optional check): `python verdict_1_9.py`
  prints one line per test with the final answer under the rules in
  RESEARCH_1_9.md 4b (candidate, paper only and why, half size, or no edge).
  The dashboard's 1.9 table shows the same verdicts.
- Optional: `python delay_check_1_9.py` reruns every 1.9 test with each
  trade made one day late (your laptop asleep, a slow candle). A real slow
  trend edge should barely change; a pass that collapses is paper only.
- Optional: `python survivor_check_1_9.py` adds coins that later died
  (LUNA, FTT and others) and reruns every 1.9 test. Our 20 coins are all
  still alive, so the backtest never held a coin that went to zero; this
  shows whether a pass depends on that (a few minutes the first time).
- Optional: `python funding_gap_1_9.py` downloads Lighter's funding for the
  last 12 months (public data, no key) and reruns every 1.9 test with
  Lighter's funding instead of Binance's. Longs likely pay a few % a year
  more on Lighter; this shows whether any pass survives that (a few minutes).
  After it has run, the paper test charges Lighter's funding too.

## 1.8: many coins at once, a holdout and a Monte Carlo

Run these after unzipping 1.8 over your folder (your `results\` stays):

```
python test_backtester.py
python research_1_8.py
python forward_test.py --catch-up
python app.py
```

- `research_1_8.py` downloads 20 coins (about 30 to 60 minutes the first
  time) and tests 15 strategy families. If it stops, run it again and it
  carries on where it left off. `--fresh` starts over. It prints a ranked
  table and writes `results\research_1_8.md`.
- **Holdout**: the last 12 months are never used to pick settings. A
  strategy has to make money there too, or it fails.
- **Monte Carlo**: 10,000 made-up years for each winner. It shows the chance
  of a 20, 30 or 50 % drop at each size, and suggests the largest size where
  a 30 % drop happens in under 5 % of years.
- Whatever passes starts a fake-money paper test (`forward_1_8.py`) that
  runs every hour while the dashboard is open.
- Optional: `python kronos_check.py` tests the Kronos AI forecaster. It
  needs `pip install torch einops huggingface_hub safetensors tqdm` and a
  copy of github.com/shiyu-coder/Kronos in this folder.
- Sources for every idea are in `RESEARCH_1_8.md`.

## 1.7: zones, the news rule, agents

```
python research_1_7.py
python forward_test.py --catch-up
python app.py
```

- `research_1_7.py` tests supply/demand zones (4H zones with 15m entries,
  and 15m zones) and the news rule with the usual gate and luck check, at
  1, 2 and 3 % risk, leverage 5x to 30x. It downloads 1-minute candles
  since 2023 the first time (about 15 to 30 minutes). `--no-1m` is faster
  and less exact. Results: `results\research_1_7.md`.
- `forward_test.py --catch-up` now also catches up the zone paper test,
  runs the agents once and (with a key) saves the tradingdigits levels.
- The dashboard has a **Zones** card (draw, drag, delete, on/off), an
  **All paper tests** table and the **agents** sidebar on the left. While
  it is open it runs the agents every 15 minutes and the zone paper test
  every hour.

Optional keys: copy `.env.example` to `.env` in this folder and fill in
what you want. `ANTHROPIC_API_KEY` lets News and World read the news
(also run `pip install anthropic`); each ask costs money, every 4 hours by
default. `TRADINGDIGITS_API_KEY` turns on the heatmap feed. Without keys
everything still runs.

## 1.6: smart-money ideas, market data and higher risk levels

```
python smc_research.py
```

Tests order blocks, fair value gaps, liquidity sweeps, break of structure /
change of character, supply/demand zones, trendline breaks, the "black box"
setup, the value-area trap and the sniper entry from the four videos you
sent, your liquidation heatmap idea (an estimated map built from open
interest, see `liqmap.py`), open interest (including a liquidation proxy)
and funding, alone and combined with doom_mix. Your 5 strategies (black
box, value-area trap, sniper entry, liquidation heatmap, order blocks) are
also tested in all 26 mixes and as filters on the 1.5 setup, in one ranked
table. Every rule is written exactly in `smc.py` and only uses candles
that have closed. Same walk-forward, costs, double-cost check and gate as
everything else, on BTC, ETH and SOL together, with the 1.5 setup in the
same run. Then it shows the per month return, worst month and worst drop at
0.5, 1, 2, 3 and 5 % risk per trade (cap 5x). About 1 to 3 hours; if the
laptop stops, run it again and it carries on. Results:
`results\smc_research.md`.

## 1.5: two forward tests side by side

1.4 showed that closing trades within a day removes the edge, so 1.5 drops
the one-day rule (the bot never goes past 5x and risks 1 % a trade). The
only setting that passed in 1.4 now runs as a second fake-money forward
test next to 1.2:

```
python forward_test.py --catch-up
```

- **1.2** (`results\forward\`): the frozen rules from 12 December, unchanged.
- **1.5** (`results\forward_1_5\`): the same mix, a 3 ATR stop that never
  moves, about a third of the trade closed at 2R, no time limit.

Run it once a day: it replays the hours the laptop was off for both tests,
and starts 1.5 the first time. The dashboard's forward-test mode runs both
and shows a card for each. Read nothing into either before 30 days.

### How much to risk per trade

```
python sizing_research.py
```

"1 %" is the money lost if the stop is hit, not the stop distance. The stop
is 3 x ATR away (wider when the market is wild). This tests 0.5 %, 1 %,
1.5 %, 2 % and volatility targeting, cap 5x, and picks the smallest risk
that is as good as the best. About 10 to 25 minutes. Results:
`results\sizing_research.md`.

### Running in the cloud

`python service.py` runs both forward tests 24/7 behind a password, with
the daily learning and the monthly report built in. See `DEPLOY.md`. Real
money: see `REAL_MONEY.md`. Research behind the choices: `RESEARCH.md`.

## 1.4: one-day trades and the fund guard (retired in 1.5)

1.4 trades last a few minutes up to about a day. Five ideas are tested
(intraday momentum, session opening-range breakouts, time-of-day effects,
drift around funding payments, and doom_mix), each with three ways of
booking profit and with the fund guard on and off. doom_mix is also tested
with three one-day limits: no cap, a hard 24 h close, and the **24h review**
(after a day the trade is closed unless it already reached its booking
point; if it did, it stays open at no more than 3x leverage, stop unchanged):

```
python intraday_research.py
```

- **Booking profit, stop never moved.** Every trade has its stop from the
  start (its own, or 3 ATR). At 1R or 2R in profit (R = the stop distance)
  the bot closes just enough of the position that the booked profit covers
  what the rest would lose at the original stop, plus costs: about half at
  1R, a third at 2R. After that the trade can no longer lose money; the rest
  rides to its exit.
- **Fund guard** (values in `config.py`, fixed before testing):
  1. down 3 % in a UTC day: no new trades until tomorrow
  2. 4 losses in a row: no new trades for 24 hours
  3. more than 15 % below the peak: half size until back within 7.5 %
  4. no entry whose liquidation is not at least 3x farther than its stop
  5. no new trade in the 15 minutes before a funding payment it would pay
  6. no position around big US news
  7. paper trading only: skip an entry if the spread is over 3x its usual size
  8. paper trading only: no fresh price for 2 minutes = close the paper position and stop
- The frozen forward test keeps its 1.2 rules (no guard), so it keeps
  measuring the same thing. Run it once a day and it replays the hours the
  laptop was off: `python forward_test.py --catch-up` (or just start it as
  usual; it catches up first).

## Costs counted

Lighter's Standard account has 0 % fees, but the tests still charge spread,
slippage, the 300 ms taker delay, and hourly funding. The paper trader
measures Lighter's real spread so you can check the assumption.

## Files

| file | what it does |
|---|---|
| `run_all.py` | the one command: self-tests, data, every test, ETH check, research, report |
| `research.py` | one multi-market portfolio through the same gate (also run by `run_all.py`) |
| `portfolio.py` | the portfolio test: BTC, ETH, SOL (and gold), equal risk per market |
| `scalp.py`, `scalp_research.py` | 1.3: fast limit-order trades on 1-minute candles, strict fill rules, same gate. `--optimistic` prints an upper bound only |
| `intraday.py`, `intraday_research.py` | 1.4: trades of a few minutes up to 1 day (5 ideas), partial profit booking, the fund guard, same gate |
| `smc.py`, `smc_research.py` | 1.6: smart-money rules, your 5 strategies and their mixes, open interest and funding, confluence with doom_mix, per month return at 0.5 to 5 % risk |
| `zones.py`, `research_1_7.py` | 1.7: supply/demand zones, risk-based leverage 5x to 30x, the zone and news-rule research |
| `zone_store.py`, `zone_forward.py` | 1.7: your zone edits from the dashboard, and the zone paper test |
| `event_rule.py` | 1.7: the news rule (wait for the first hour after CPI/FOMC/jobs, then follow it) |
| `agents.py`, `side_jobs.py` | 1.7: the five agents and the timer that runs them with the dashboard |
| `td_heatmap.py` | 1.7: tradingdigits liquidation levels every hour (only with your key in `.env`) |
| `liqmap.py` | 1.6: your liquidation heatmap idea (estimated map from open interest), plus the live hourly log |
| `sizing_research.py` | how much to risk per trade (1.5): 0.5 to 2 % and volatility targeting, same gate, plus a luck check |
| `service.py` | the cloud version: dashboard with a password, forward tests 24/7, daily learning, monthly report (see DEPLOY.md) |
| `forward_test.py` | the forward tests 1.2, 1.5 and the 1.7 funding/trendline tests: frozen 3-coin portfolios on live Lighter prices, fake money (also a dashboard mode). `--catch-up` replays the hours the laptop was off |
| `app.py`, `web\` | the live dashboard |
| `monthly_report.py` | the monthly results file |
| `learner.py` | daily champion vs challenger learning |
| `paper_trader.py` | fake money against live Lighter prices and order book |
| `ensemble.py` | the Doom mix |
| `ml_model.py` | the machine-learning model |
| `strategies.py` | single rules and their settings |
| `events.py` | FOMC and US jobs report times for the news filter (add CPI dates in `data\events.csv`) |
| `backtester.py`, `walkforward.py`, `run_backtest.py` | the test engine |
| `data.py` | downloads Lighter and Binance public data |
| `config.py` | every setting |
| `test_backtester.py` | checks the engine counts money correctly |
| `diagnose.py` | checks the price file and splits buy-and-hold into price vs funding |
| `CHANGELOG.md` | what changed in each version |

## Safety

- It never sends an order and never asks for an exchange key. Optional
  Claude and tradingdigits keys live only in your local `.env` file.
- The dashboard only opens on your own computer (127.0.0.1).
- Real money is a separate, later step, only if paper trading holds up for
  weeks and you decide to go ahead. Then you'd use your own key, set to
  trade-only with withdrawals off, and never paste it into a chat.

## If something goes wrong

- `pip` not found: use `py -m pip install -r requirements.txt`.
- "address already in use": another `app.py` is open. Close it, or change `APP_PORT` in `config.py`.
- Price label says "every 3 s": live streams are blocked on your network; the dashboard still works.
- No internet during the monthly test: it tests the data you already have and says so.
