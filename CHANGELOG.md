# Doom Bot changelog

Version numbers: a minor step (1.1) for tuning, a major step (2.0) for new
strategies or features. Each release lists what worked, what didn't and what
changed, based on the monthly report.

## Doom Bot 2.2.1 (19 December 2026)

### Why
- You chose 2x after the leverage test.

### What changed
- The GitHub live runner's BTC position is now 2x the account, counted on at most
  $15 (about $30 on $15), set when it opens and kept until the signal ends. Below
  Lighter's $10 minimum it doesn't open. Everything else is the same: BTC only,
  $15 cap, 30 % total stop, `close` kill switch, over-$50 refusal, dry run default.
- New sizing option `leverage` in the runner. The laptop 2.1 default is unchanged
  (`smallest_order`).
- Each run now prints what a new position would be today and whether it clears
  Lighter's minimum.
- 7 new self-tests (30 in `test_live_cloud.py`), including the total stop with a
  2x position.

## Doom Bot 2.2 (18 December 2026)

### Why
- You asked for the live bot to run without your laptop.

### What changed
- New workflow **Doom Bot 2.2 live runner** (`.github/workflows/live.yml`,
  `live_cloud.py`): the 2.1 live runner's daily step on GitHub, at 00:20 and
  02:20 UTC. Same rules: BTC only, smallest order, $15 cap, 30 % total stop,
  over-$50 refusal, no daily stop.
- **Dry run by default.** Real orders only when you set `DOOM_LIVE` to `on` in
  the GitHub "live" environment. `close` is the kill switch. See `LIVE_2_2.md`.
- The key and account number live only in that environment's secrets, which you
  add. Never printed, saved or committed. Runs only from the schedule or the Run
  workflow button on the default branch, one at a time, read-only repo access.
- Reads the open position from Lighter every run. Nothing about your account is
  stored. A dry run with your account number filled in reads your real account
  and shows what it would send.
- 23 new self-tests (`python test_live_cloud.py`), run before every daily step.
- The laptop 2.1 runner is unchanged.

## Doom Bot 2.1 (15 December 2026)

### Why
- You asked for a live version of the breakout bot with a $10 wallet.

### What changed
- New **live runner** (`live_runner.py`, `live_bot\`): the paper champion on Lighter,
  dry-run by default, $10 cap, 3 % daily stop (as stop orders on Lighter), 30 %
  total stop, kill switch, refuses accounts over $50. See `LIVE_2_1.md`.
- Lighter's smallest order is $10 per coin, so on $10 the champion's risk rule
  skips almost every trade. A second setting, `smallest_order`, trades BTC only
  at Lighter's smallest size. Your choice; the default is the risk rule.
- 28 new self-tests on a fake exchange (`python test_live.py`).
- Uses `cloud\doom` (the same maths as the cloud paper books) for the signal.

### Update the same day: BTC only, $15, no daily stop
- You chose "BTC only, no stop" after the $15 size check
  (`cloud\slots_mc.py`, results in `cloud\results\research\slots_15usd.md`).
- New defaults: `coins` BTC only, `sizing` smallest_order (one position of about
  $10 when BTC closes at a 20-day high, closed when the signal ends), `cap_usd`
  15, `daily_loss_pct` 0 (off, no stop orders on Lighter). Total stop 30 %, kill
  switch, the $50 account limit and dry-run by default are unchanged.
- 35 self-tests (7 new for these settings).

### How to update
- Unzip over your folder as usual; `results\` stays. If you already ran the
  first 2.1, delete `live_config.json` and `results\live` first. Then follow
  `LIVE_2_1.md` step 1 (dry run). Nothing trades with real money until you
  change `live_config.json` yourself.

## Doom Bot 2.0.1 (14 December 2026)

### Why
- You found that the price chart was missing from the 2.0 dashboard.

### What was wrong
- The 2.0 page was rebuilt without the 1.9 chart, and `tidy_2_0.py` moved the
  chart library (`web\lightweight-charts.js`) into `archive\web_old\` on
  every start, so even a copy put back would have vanished.

### What changed
- New **Price chart** section, right under open positions: any of the 20 coins,
  15m / 1h / 4h / 1d candles from Lighter (Binance as backup), the last candle
  moves with the live price, and dashed lines show where each paper position in
  that coin was entered. It opens on a coin you hold; your pick is remembered.
- `chart.py` (new) and `/api/candles` in `app.py`; `live.py` now sends the
  live prices to the page; `tidy_2_0.py` keeps the chart library.
- 3 new self-tests (95 in all): tidy keeps the chart file, the candle endpoint
  checks its inputs and falls back to Binance, the page loads the chart.

### How to update
- Unzip over your folder as usual; `results\` stays. Open `python app.py`.

## Doom Bot 2.0 (14 December 2026, built overnight)

### Why
- You asked for a simple dashboard with live open positions on top, one
  bar that says how confident the bot is, testing that runs without you,
  wider reading for new strategies, and your "1000 possibilities" idea used
  in a strategy.
- One honest change to the request: the "confidence" bar shows how much six
  trend checks agree, not a chance of winning. A win chance is only shown
  for the 1000-similar-days forecast, and only once it has beaten a plain
  guess on past data. A number that looks like a win chance but isn't one
  would push you into bad trades.

### What changed
- Dashboard rebuilt (`app.py`, `web\`, `live.py`): six sections, open
  positions first (every paper test's positions with live profit or loss),
  then signal strength, big US news coming, paper accounts, automatic
  testing, data feeds.
  No Start button: everything starts with the window. The old dashboard
  is in `archive\app_1_9.py` and `archive\web_1_9\`.
- `signals.py` (new): one headline bar for the whole market (the share of
  all trend checks that say up), then the six-check trend bar per coin, a nightly check of
  whether strong readings did better in the past, and the 1000-similar-days
  forecast with its calibration test (Brier score against a plain guess,
  before and inside the last 12 months; P(up) shown only if both beat it by
  0.5 % or more).
- Automatic testing (`autorun.py`, `nightly.py`, `side_jobs.py`): nightly
  re-test at 00:40 UTC (6:10 AM India) in its own process, weekly full
  re-run of 1.9 and 2.0, monthly report on the 1st. If the download fails,
  yesterday's results stay and the dashboard says so.
- `forward_2_0.py` (new): any 2.0 test that passes on real data gets its own
  fake-money account by itself (20 % volatility for a CANDIDATE, 10 % for
  "paper at half size", at most 4), settings frozen on its start day.
- `research_2_0.py` and `RESEARCH_2_0.md` (new): about 50 new sources read,
  10 pre-registered settings (luck count 939 to 949): lottery coins (MAX),
  1000 similar days traded, panic buy on very negative funding, new highs
  only when 5 of 6 checks agree, BTC/ETH trend only when option fear (DVOL)
  is low, coin-vs-coin momentum only when coins spread out, alts or BTC or
  cash, the combined book, a funding harvest (price-hedged, half size at
  most because the backtest can't see basis or exchange risk) and residual
  momentum (BTC's part removed). DVOL comes from Deribit's free public
  history. Read later the same night (rule unchanged): 2026 reports put the
  funding harvest at roughly 0 to 5 % a year now, down from 20-40 % in 2024,
  so expect its paper account to sit mostly flat. Section 7 of
  `RESEARCH_2_0.md` lists ideas read but not tested (not in the luck count).
- `event_odds.py` (new): your "1000 possibilities" idea for news days. For
  the next CPI, Fed decision or US jobs report it takes every past event of
  that kind, measures BTC's 4-hour and 24-hour move (resized to this week's
  jumpiness), draws 2000 outcomes and shows the 80 % range, the chance of a
  move over 3 %, and how much bigger news-day moves are than normal days.
  Direction is shown only if the 95 % margin of past events excludes 50 %.
  Uses the official BLS release dates for CPI and the jobs report (2019 to
  2026). Runs in the nightly re-test; not a trade rule, not in the luck count.
- `monthly_report.py`: new 2.0 report (accounts, nightly results, 1.9
  verdict, what changed since last month). The old one runs with `--old`.
- `tidy_2_0.py` (new, runs once at start): moves old copies into
  `archive\old_copies\` and `archive\web_old\`. Never deletes, never touches
  `results\`, `data\` or `.env`.
- Moved to `archive\` (still importable): agents, zones, the tradingdigits
  heatmap, event rule, 1.8 forward test, scalping, the 1.7 research and
  other one-off scripts. The 1.2 and 1.5 forward tests no longer run by
  themselves.
- `service.py`, `DEPLOY.md` rewritten for 2.0; `AMPLE_PLAN.md` (new) is a
  plan only. Nothing was set up on Ample.
- `portfolio_lab.py`: a hedged book can charge costs on both legs.
- `app.py`: two parts of the bot printing at the same moment no longer mix
  their words into one log line (found in a 20-minute soak test: 1,190 page
  requests, no errors, slowest answer 0.06 s, memory flat). A second,
  2-hour run with the internet switched off (so the hourly jobs fired and
  failed politely): about 1,400 page loads, no errors, slowest 0.07 s,
  memory steady at 155 MB.
- Windows: the 2.0 files and the nightly log are read and written as UTF-8,
  so a special character in a message can't crash the nightly re-test.
- Dashboard: when live prices are missing, the open-positions total shows
  nothing instead of a made-up "+$0.00", and each row shows a dash. Live prices
  are now read in the background, so the page never waits for the price feed,
  and a dead feed is asked again only every 30 seconds. Tested with a feed
  that hangs 4 seconds on every call: page loads slower than 1 second fell
  from 50 to 1 in 10 minutes (the 1 is the very first load after start).
- `.env.example`: says plainly that 2.0 needs no keys (the agents and the
  heatmap that used them are archived). The model setting is now left empty.
- Tests: 21 new self-tests (no look-ahead, random prices give no edge, the
  similar-days forecast finds no skill in noise, the hedged book ignores
  price, the nightly job survives a failed download, the dashboard's button
  can't be pressed twice, the monthly report, tidy never deletes, automatic
  paper accounts start only from real results, news dates are the official
  ones, news odds find nothing in random prices and do find a planted jump,
  a dead or slow price feed never holds up the page). All 92 tests pass.

### What didn't change
- The 1.9 and 1.7 paper tests keep running with their frozen settings and
  their results so far.
- Known and left alone on purpose: the old news filter in `events.py` (used
  by some 1.x rules) still guesses the jobs report as "first Friday", which
  is wrong in some months (for example 10 March 2023). Fixing it would change
  rules that are already running on paper, so it waits for a later version.
  The new news card uses the official dates.
- Still fake money only. No orders, no exchange keys.

### Tested on
Fake (synthetic) data only in this build. The real answers come from the
first nightly run on your laptop.

## Doom Bot 1.9 (13 December 2026)

### Why
- 1.8 was built in 1 hour of the 6 you gave. 1.9 spent the full 4 hours
  you asked for mostly on reading (293 distinct sources: papers, books,
  practitioner research, blogs, GitHub repos, all listed in
  `RESEARCH_1_9.md`), filtering every idea the way an experienced trader
  would (who pays you, does it survive costs on a small Lighter account,
  did it keep working after it was published, is it simple enough to
  trust), and only then building.
- 1.8 tried 15 families and nothing passed. Trying more variants would only
  raise the luck bar. So 1.9 tests few things, fixed in advance.
- You asked for more profit. The honest lever is size, not more strategies:
  choosing a size is not a new tested idea, so it does not raise the luck
  bar. 1.9 adds a profit ladder that shows what each extra bit of profit
  costs in drop.

### What changed
- `RESEARCH_1_9.md` (new): the reading catalog with evidence grades, the
  shortlist with "why a pro would take this trade", what was dropped and
  why, 9 pre-registered tests (11 settings), and the rules for what we do
  after your run, written before any real result (section 4b).
- `portfolio_lab.py`: new strategies from the sources: the Zarattini,
  Pagani and Barbon trend ensemble (long only, long/short, and with a BTC
  200-day filter), 28-day trend checked every 5 days (per coin, and the
  paper's own whole-index version, H5b), an open-interest plus funding
  signal, and a Carver-style blend of four trend speeds. max_breakout is
  re-tested at 10, 15 and 20 % yearly volatility.
- `portfolio_lab.py`: Lighter's maximum leverage per coin is now enforced
  in every test (unknown coins get 5x).
- `overfit.py` (new): Deflated Sharpe Ratio and PBO (probability of
  backtest overfitting).
- `research_1_9.py` (new): runs the tests with the holdout untouched, both
  new checks, a check-day robustness test for the 28-day rules, a second
  independent engine, a combined book (every pass plus max_breakout,
  mix_funding and smc_trendline, each pot kept separate and sized to the
  same risk), and a Monte Carlo.
- `montecarlo.py`: the suggested size now has to stay safe even if the
  real edge is half what the backtest shows. New **profit ladder**: for the
  combined book and each pot alone, the typical month and year, the
  typical and bad-year drop, and the chance of a 30 % drop at each size
  (and at 1, 2 and 3 % risk for the 1.6 strategies). It marks the largest
  safe size (every smaller size must be safe too) and shows the untouched
  last 12 months at that size. A size within a point of the 5 % line is
  marked "borderline", because a test with 5 different random draws moved
  such an arrow by one step. It sits at the top of the report and on the
  dashboard.
- `verdict_1_9.py` (new): one line per test with the final answer under
  the 4b rules (candidate, paper only and why, half size, or no edge).
- Optional checks (new): `gate_check_1_9.py` (false alarms and power of
  the gate on fake markets), `bear_stress_1_9.py` (a 2026-shaped crash year
  on fake coins), `hour_check_1_9.py` (the 22:00 UTC BTC rule, only after
  its paper), `delay_check_1_9.py` (every trade one day late),
  `survivor_check_1_9.py` (adds coins that later died), and
  `funding_gap_1_9.py` (Lighter's own funding instead of Binance's).
- `forward_1_9.py` (new): paper test of what passes plus max_breakout at
  half size; runs hourly with the dashboard. Each position shows its dollar
  size, marked when it is below Lighter's smallest order, and each strategy
  shows its normal range for the days run so far.
- `panel.py`: fixed the 1.8 crash reading Lighter's market list.
- `orderbook.py` (new, you asked for it in 1.9): records the Crypto.com
  BTC, ETH and SOL perpetual order books every minute (free public data, no
  key) while app.py runs, so we build our own order-book history.
  The dashboard shows the live lean and trade flow. `forward_1_9.py` adds a
  paper-only twin of the best 1.9 strategy that skips a trade when the book
  leans hard against it (rule fixed in advance: lean beyond 0.3). Not part
  of any backtest or the luck count. `orderbook_check.py` (new) judges the
  recorded book after a few weeks, with a pass rule fixed in advance.
- `coin_rank.py` (new, after you connected CoinGecko): reads each coin's
  market-cap rank once a day (free public data, no key). From the first
  saved day on, the 1.9 paper tests stop holding a coin outside the top 100
  (rule fixed in advance). This fixes survivor bias going forward; past
  backtests are unchanged. The dashboard shows each data feed's state.
- Left out of 1.9: CoinMarketCap token unlocks. I could not confirm that
  CMC's free API gives unlock dates, so I did not build a filter on data I
  can't check. The coordinator's plan was to use it only with a CMC key in
  your `.env`; nothing reads a CMC key yet.
- Dashboard: a 1.9 card (results with verdicts, luck bar, PBO, Monte
  Carlo, profit ladder, paper test). It comes from the same cache and live
  connection as 1.8, so the page stays fast.
- Tests: new self-tests for no look-ahead in the new strategies, no edge on
  random prices, Lighter leverage limits, PBO/DSR on noise vs a real edge,
  the market-list fix, the paper test refusing fake picks, the Monte Carlo
  haircut, the second engine, the index rule and the profit ladder.

### Not changed
- Paper money only. Keys only in `.env`. No new paid data.
- The 1.7 and 1.8 paper tests keep running as they were.
- The 5x minimum is not forced on portfolio books (they hold about 0.1x to 1.5x
  in total), and that needs your okay before anything goes
  live.

## Doom Bot 1.8 (13 December 2026)

### Why
- You said the rewards are too small. The best real result so far (Sharpe
  about 0.9) is under the luck bar, and more leverage on a weak edge only
  makes the drops bigger. So 1.8 looks for different kinds of edge that hold
  many coins at once, mixes them, and sizes them with a Monte Carlo.

### What changed
- `panel.py` (new): hourly and daily data for 20 Binance perps (only the
  ones Lighter lists), with funding and open interest. It tops itself up
  with the latest hours for the paper test.
- `portfolio_lab.py` (new): a tester for strategies that hold many coins.
  It includes costs per coin, funding, a volatility target, a 30x gross cap
  and a liquidation check. It runs 15 strategy families (see
  RESEARCH_1_8.md for where each comes from), including 5 from Quantpedia's
  free articles.
- `research_1_8.py` (new): walk-forward, a 2x cost check, and the last
  12 months held out and run once. It also prints the luck bar, a mix of
  everything that passed, a "big mix" with the 1.6 champions, correlations
  and the Monte Carlo. It can be stopped and started again.
  `--synthetic` runs on fake data only.
- `montecarlo.py` (new): 10,000 made-up years per strategy. It gives the
  chance of a 20, 30 or 50 % drop, the chance of a wipe-out, and a suggested
  size.
- `forward_1_8.py` (new): a fake-money paper test of whatever passed, frozen
  on first run. It runs hourly beside the 1.7 tests, which are unchanged.
- `kronos_check.py` (new, optional): tests the Kronos forecasting model on
  the holdout only. It needs torch, which you install yourself.
- Dashboard: one live connection (Server-Sent Events) pushes changes the
  moment they happen, instead of the page asking every few seconds. Answers
  come from a cache that refreshes in the background (about 1 ms in tests
  here). New cards show the 1.8 research, the Monte Carlo and the 1.8 paper
  test, plus a speed line.
- 6 new self-tests: no look-ahead in any family, the holdout can't change
  earlier results, random prices pass nothing while a planted edge is found,
  liquidation is caught, bigger size means more Monte Carlo risk, and the
  paper test waits until something passes.

### Not proven yet
- Everything here ran on fake data only, because this cloud computer can't
  download market data. The real answer comes from `python research_1_8.py`
  on your laptop.
- Portfolio strategies at a 20 % volatility target use about 1x leverage in
  total, so the 5x minimum from 1.7 doesn't fit them. That is your call.

## Doom Bot 1.7.1 (13 December 2026)

- Fix: the three trendline forward tests (1, 2 and 3 % risk) crashed every minute
  with "smc_trendline() got multiple values for argument 'k'". The forward test
  called every rule the way learning rules (doom_mix, mix_funding) are called.
  It now calls plain rules like smc_trendline the same way the backtest does.
  1.2, 1.5 and the funding tests are unchanged.
- New test: every forward test's rule runs with every setting it can pick.

## Doom Bot 1.7 (13 December 2026)

### Why
- 1.6: none of the 5 strategies from the videos or their 26 mixes passed.
  Passed: mix_funding (Sharpe 0.93), smc_trendline (0.84) and the 1.5 setup
  (0.80). You asked for supply/demand zones drawn and editable on the
  dashboard, leverage between 5x and 30x, a news rule and five agents.

### What changed
- `zones.py` (new): supply and demand zones from the video. Demand = the
  last red candle before a sharp move up (at least 1.5 ATR in 2 candles)
  that breaks the latest swing high; supply is the mirror. Zones on 4H
  (or 15m), entries on 15m candles, used up at the first touch, stop just
  past the far edge, target the end of the move. Only closed candles
  (checked: adding later candles never changes an earlier zone).
- Leverage from risk: leverage = risk % / stop distance, skip the trade if
  that is under 5x, never above 30x. With a 5x minimum the stop must be at
  most risk / 5: 0.2 % at 1 % risk, 0.4 % at 2 %, 0.6 % at 3 %. 4H zone
  stops are usually 1.5 to 3 % wide, so most 4H zone trades are skipped.
  The research shows how many.
- `event_rule.py` (new): after CPI, FOMC or the jobs report, stay flat for
  the first hour, then follow the direction of that first 1-hour candle
  for 4 or 24 hours. Built-in CPI dates cover Dec 2025 to Dec 2027 only;
  older CPI and all PCE dates go in `data\events.csv`.
- `research_1_7.py` (new, one command): zones (4 filter choices, with and
  without the 5x minimum, 1-hour and 1-minute fills, 15m zones) and the
  news rule, with the same gate, luck check (826 earlier tries + the new
  ones) and a 30-trade minimum, plus results at 1, 2 and 3 % risk.
- Dashboard zones: green demand, red supply on a BTC/ETH/SOL chart (4H or
  15m). Drag a zone's edge, delete it (the bot forgets it for good), draw
  your own, and a Zones on/off button. Every edit is saved with its time
  in `results\zones_user.json` and only counts from then on.
- `zone_forward.py` (new): the zone paper test, 18 small tests: 4H or 15m
  zones x bot only / with your edits / with your edits + agents x 1, 2,
  3 % risk. It replays from its start date, so a laptop that was off loses
  nothing.
- `agents.py` (new): News, World, Technical, Decider and Watchdog on a left
  sidebar. They filter and size; they never open a trade. The Decider says
  what it waits for or which test is in a trade, and sets risk to normal,
  reduce (half) or stand aside. News and World read the web through Claude
  only if you put your own key in `.env`; otherwise they run rule-based.
- `td_heatmap.py` (new): tradingdigits.io liquidation levels saved every
  hour, only with your key in `.env` (sent in a header, never in a URL or
  a log). It trades nothing yet; it collects history we can test later.
- Forward tests: mix_funding and smc_trendline at 1, 2 and 3 % risk run
  beside 1.2 and 1.5 (6 new tests, cap 5x as tested in 1.6).
- `liqmap.py`: fixed a divide by zero (line 69) that made the heatmap idea
  trade in only 1 of 24 windows. Re-run `smc_research.py` to re-test it.
- `config.py`: reads optional keys from a local `.env` file (see
  `.env.example`). Nothing prints or logs a key.

### Not in 1.7
- About 10 coins, and tick/order-flow data: next.

## Doom Bot 1.6 (13 December 2026)

### Why
- 1.5 sizing on real data: Sharpe about 0.8 at every size. 0.5 % risk made
  +23 % (worst drop -4.4 %) and 1 % made +49 % (worst drop -8.75 %) over
  about 6 years, roughly 0.5 % a month. That is below a fixed deposit.
- Two separate questions: is there a better signal, and how much to risk.
  1.6 answers both with the same honest test.

### What changed
- `smc.py` (new): smart-money ideas as exact rules that only use closed
  candles (checked: cutting off the future never changes a past signal):
  break of structure / change of character, liquidity sweeps (stop hunts),
  order blocks, fair value gaps, supply/demand zones and trendline breaks,
  each with and without the 200-day SMA trend filter.
- Market data: Binance's free open-interest history (`data.py`,
  `download_metrics`), used for two ideas: a liquidation proxy (open
  interest drops sharply in one hour while price moves hard: trade against
  the forced selling or buying) and price-plus-open-interest trend. Funding
  is used as a crowding filter. Free liquidation history from 2020 does not
  exist, so the proxy stands in for it.
- Confluence with doom_mix, same 1.5 trade handling (3 ATR stop that never
  moves, a third booked at 2R): only when market structure agrees, only
  when open interest is growing, no longs when funding is in its top 5 %
  of the past year (no shorts in its bottom 5 %), and entries only on a
  liquidity sweep in doom_mix's direction.
- `smc_research.py` (new, one command): every idea as a 3-coin portfolio
  (BTC, ETH, SOL) at 1 % risk, cap 5x, same walk-forward, Lighter costs,
  double-cost check and gate, with doom_mix_book2r in the same run. Then
  per month return, median and worst month and worst drop at 0.5, 1, 2, 3
  and 5 % risk for the 1.5 setup and the two best new ideas. If the laptop
  stops halfway, run it again and finished ideas are kept.
- Rule fixed before running: a new idea "beats" 1.5 only if it passes the
  gate and its Sharpe is at least 0.05 higher.
- "Black box" strategy from the two Traders Paradise Live videos you sent,
  as exact rules (smc.py, blackbox_events): don't trade the first close
  through a swing level; "reclaim" trades the break again after a stop-hunt
  dip of at most 0.5 or 1 ATR back inside, "failed" trades the other way
  when price closes 0.5 or 1 ATR back inside within 24 hours. Stop 1.5 ATR,
  part booked at 1:2, then held or trailed (16 settings). Tested on 1-hour
  candles; the videos use 15-minute charts and gold.
- "Value-area trap" from the Booming Bulls gold video (smc.py, va_trap):
  volume profile from the start of yesterday to 10:00 UTC (3:30 PM India
  time, the nearest 1-hour close to the video's 4 PM), 24 rows, 70% value
  area. After that, a close back inside from above the top = sell, from
  below the bottom = buy. 1 or 2 trades a day, closed at the end of the UTC
  day. Stop 1 or 1.5 ATR, target 1:1.5, 1:2 or 1:3 (12 settings).
- "Sniper headshot entry" from the Booming Bulls video (smc.py, sniper):
  price takes out a swing low (the stop hunt), then within 24 hours a green
  candle with a body of at least 1 ATR opens below that low = buy; mirror
  for sells. Optional double bottom (two swing lows within 0.5 ATR) and
  trend filter (higher highs and higher lows before the sweep). Stop 1 ATR,
  target 1:2 or 1:4 (16 settings). The second "pyramid" entry on the retest
  is not added.
- Your liquidation heatmap idea (liqmap.py, liq_heatmap). No free history
  of real heatmaps exists (CoinGlass and others are paid, and are estimates
  themselves), so 1.6 builds an ESTIMATED map from Binance's free open
  interest: new open interest each hour is split half longs, half shorts
  over 10x/25x/50x/100x leverage (30/30/25/15 %), a level disappears once
  price trades through it, and falling open interest shrinks all levels.
  The 4 maps look back 1 day ("15m"), 3 days ("1H"), 2 weeks ("4H") and 3
  months ("1D"). Each map: biggest cluster above vs below, score = size /
  distance; bias when 3 (or all 4) maps agree; entry in the bias direction
  only: while the bias lasts, on a break of structure, or on a liquidity
  sweep (24 settings). Only tested from the date the open-interest files
  start.
- Live heatmap log: forward_test.py --catch-up and the cloud service write
  the map for BTC, ETH and SOL every hour to results/liq_heatmap_live.csv
  (Binance's free feed, no key), and the monthly report shows how often the
  bias pointed the right way 24 hours later. It logs only; it trades nothing.
- Your 5 strategies (black box, value-area trap, sniper entry, liquidation
  heatmap, order blocks): each alone, all 26 mixes of 2 or more (a mix
  enters only when all its members point the same way, each member at one
  setting fixed before the test, 4 settings per mix), and each as a filter
  on the 1.5 setup ("agree" and "veto", 9 filters). One ranked table with
  per month return, worst drop, worst month, trades a month and Sharpe.
- doom_mix is now trained once per window and reused by every filter, so
  the extra filters cost little time.
- Luck check now counts 826 settings (340 new).
- Monthly report includes the sizing and smart-money results.

### Results
- Pending, run `python smc_research.py`.

## Doom Bot 1.5 (12 December 2026)

### Why
- 1.4 showed the one-day limit kills the edge. Every one-day idea failed,
  and the trend mix forced to close in 24 hours fell from Sharpe 0.81 to
  0.03. The user dropped the hard one-day rule. Their reason for it was
  20x to 30x risk, and this bot never goes past 5x and risks 1 % a trade.
- The only setting that passed in 1.4 is the 3-coin doom_mix with no time
  cap, profit booked at 2R, fund guard off: Sharpe 0.80, right on the gate,
  after 479 settings tried. That can be luck, so it gets a forward test, not
  a promotion.

### What changed
- `forward_test.py` now runs two forward tests side by side, each with its
  own fake money and folder:
  - 1.2 (`results\forward\`): unchanged, so its record stays comparable.
  - 1.5 (`results\forward_1_5\`): the passing setting. Same signal and
    settings list as 1.2, every trade with a 3 ATR stop that never moves,
    no trailing stop, about a third closed at 2R, 1 % risk, cap 5x, no
    time limit, fund guard off.
  - One command for both: `python forward_test.py --catch-up` replays what
    both missed, and starts 1.5 the first time it runs. The dashboard's
    "3-coin forward test" mode runs both, with a card for each.
- `paper_trader.py`: partial profit booking now works in live paper trading
  and in the catch-up replay, with the same rule as the backtester. In a
  catch-up hour where both the stop and 2R were touched, the stop counts
  first (worst case). Only settings with `book_at_r` use it, so 1.2 and the
  BTC paper modes are unaffected.
- The five one-day ideas and the 24 h close are retired. `intraday.py` and
  `intraday_research.py` stay as the record of what was tested.
- `sizing_research.py` (new): how much to risk per trade. 0.5 %, 1 %, 1.5 %,
  2 % risk and volatility targeting at 20/30/40 % a year on the 1.5 setup,
  cap 5x, same walk-forward and gate. The rule for choosing was fixed
  first: the smallest risk within 0.05 Sharpe of the best passing one.
  It also prints a luck check: how high a Sharpe pure luck reaches after
  all the settings tried so far.
- Cloud-ready (`service.py`, `Procfile`, `DEPLOY.md`): runs both forward
  tests 24/7 with a password-protected dashboard, restarts them if they
  stop, runs the daily learning and the monthly report by itself, and
  keeps all history in `DOOM_DATA_DIR`, so a new version replaces only the
  code. Not deployed yet. On the laptop nothing changes.
- `RESEARCH.md`: what the evidence says works (trend following on many
  markets, small risk, volatility scaling) and what does not (high
  leverage, fast trading, bought "profitable algos").
- `REAL_MONEY.md`: how Lighter API keys work, why there is no safe
  "trade only" key, and the safe setup for later. No order-sending code.

### Results
- The luck check: after 486 settings over about 6 years of test data, a
  worthless strategy can reach a Sharpe of about 0.85 to 1.25 by chance.
  The best setup's 0.80 is below that, so only the forward tests can show
  whether the edge is real.
- Sizing: pending, run `python sizing_research.py`.
- Forward test 1.5: pending. Nothing to read before 30 days.

## Doom Bot 1.4 (12 December 2026)

### Why
- New rule from the user: a trade lasts a few minutes up to about one day,
  because holding at high leverage for longer is too risky. A trade that
  caught a reversal early may run longer. Protecting the account comes first.
- The laptop runs 2 to 3 hours at a time, so the forward test must catch
  up on the hours it was off.
- 1.3 closed fast 1-minute limit trading (it lost even before costs).

### What changed
- `intraday.py`: five one-day ideas, settings fixed in advance (28 settings):
  intraday momentum, session opening-range breakouts on 15-minute candles,
  time-of-day effects, drift around funding payments (these four always
  close within the day, with a hard 24 h close as a safety net), and
  doom_mix with three one-day limits:
  - no cap (as in 1.1),
  - 24h close: always closed after 24 hours,
  - 24h review: after 24 hours the trade is closed unless it already
    reached its booking point (1R without booking). If it did, it stays
    open, cut to at most 3x leverage, stop unchanged, until its normal exit.
- Partial profit booking (`book_at_r` in the backtester): at 1R or 2R in
  profit, close just enough of the position (about 1/2 or 1/3) that the rest
  can't lose money at the ORIGINAL stop, costs included. The stop is never
  moved and there are no trailing stops. The partial close pays the spread,
  slippage and the 300 ms delay.
- Fund guard (`guard=True`, values in config.py): daily 3 % loss limit,
  24 h pause after 4 losses in a row, half size more than 15 % below the
  peak (normal again within 7.5 %), liquidation at least 3x farther than the
  stop, no entry that would pay funding at once, news blackout. The paper
  trader also skips entries when the spread is over 3x its median, and
  closes and stops if prices go stale for 2 minutes.
- `intraday_research.py`: every idea x 3 booking ways x guard on/off, and
  doom_mix also x 3 one-day limits (264 settings), on BTC at 1x with the
  same walk-forward and gate; ETH check for anything that passes; doom_mix
  as the 3-coin portfolio under all 18 combinations; a month-by-month
  table. Settings tried in total, all versions: 197 + 264 + 18 = 479.
- `forward_test.py --catch-up`: replays the closed hours the laptop was off
  with the frozen rules. Stops and take-profits are checked on Lighter's
  1-minute candles where they exist, otherwise on the 1h candle with the
  worst case first. Replayed trades are labelled "caught up". The forward
  test's own rules are unchanged (no fund guard), so its record stays
  comparable.

### Results (run on the laptop, 12 December 2026)
- On BTC at 1x, all five one-day ideas: NO EDGE. Funding drift and
  time-of-day lost money in every form. The best was the opening-range
  breakout with the guard on (Sharpe 0.86), but it made money in only 6 of
  11 test windows.
- doom_mix on BTC alone: no cap 0.49 to 0.63, 24h close about 0, 24h review
  -0.17 to 0.14. All NO EDGE.
- 3-coin doom_mix portfolio (Sharpe): no cap 0.47 to 0.96, 24h close -0.23
  to 0.05, 24h review -0.01 to 0.73. The hard 24 h close removes the edge.
- Only pass: 3-coin doom_mix, no cap, book at 2R, guard off. Sharpe 0.80,
  +48.9 %, max drawdown -8.75 %, average hold 57 hours. Spot basket: Sharpe
  0.59, max drawdown -85.6 %.
- No cap, no booking, guard on scored Sharpe 0.96 (+84.6 %, max drawdown
  -10.2 %) but failed. It cleared the Sharpe, drawdown and beat-spot rules,
  so it failed on profitable windows or on double costs.
- The fund guard and booking gave mixed results: the guard lifted the 3-coin
  portfolio without booking from 0.81 to 0.96, but lowered doom_mix on BTC
  alone; booking at 1R lowered the 3-coin portfolio from 0.81 to 0.53.

## Doom Bot 1.3.1 (12 December 2026)

### Why
- The 1.3 screen printed "bps/trade", which read as per unit of position.
  It was the change in the ACCOUNT per trade, at up to 5x leverage. That is
  a labelling bug, so this is a fix release.

### What changed
- scalp_research.py now prints both numbers on each row: bps of the account
  and bps of the position, plus the average leverage and the position bps
  before costs. The report table and dashboard header say "account bps".
- New `python scalp_research.py --optimistic`: the same 32 settings with
  the most generous fills (a touch fills our limit, no adverse selection).
  Stops and time exits still pay the spread, slippage and the 300 ms delay.
  It is an upper bound only, saved to results/scalp_research_optimistic.md,
  and is never used to pick a strategy.
- Forward test untouched.

### Results: closed finding (user's laptop, 12 Dec 2026)
- Even the optimistic upper bound loses on every coin and rule (11 unseen
  90-day windows, 2,059,200 one-minute candles per coin):
  - scalp_reversion BTC: -99.94 %, -2.87 bps per position at 3.84x,
    -0.59 bps before costs.
  - scalp_momentum BTC: -99.99 %, -2.74 bps per position at 3.65x,
    -1.23 bps before costs.
  - scalp_reversion ETH: -100 %, -2.78 bps per position at 4.0x,
    -0.57 bps before costs.
  - scalp_momentum ETH: -99.39 %, -2.13 bps per position at 2.67x,
    -0.70 bps before costs.
- The rules lose money before any cost, with the most generous fills.
  There is no signal here, not just a cost problem. Zero fees don't help
  a rule that has no edge.
- Finding: 1-5 minute mean reversion and short-term momentum with limit
  entries are dead on candle data. Scalp research is closed. Reopening it
  would need order-book data (queue position, real fills), not a retune
  of these rules.
- Settings tried across all versions stays at 197.

## Doom Bot 1.3 (12 December 2026)

Includes everything in 1.2 (the 3-coin forward test).

### Why
- Lighter charges no fee on limit orders. Fast trades that aim for a few
  basis points usually die on fees elsewhere; here they might not. This is
  the one advantage the bot hadn't used yet.

### What changed
- New scalp.py: a strict simulator for limit orders on 1-minute candles.
  An order fills only if the price trades 1 bp THROUGH it (a touch isn't a
  fill). Every fill pays 1 bp extra for adverse selection. A cancel takes
  300 ms, so an order can still fill on the next minute's open. Stops and
  time exits are market orders that pay the spread, slippage and 1 bp for
  the delay, and gap to the worse price. If a stop and a target are both
  hit in the same minute, the stop is assumed first.
- New scalp_research.py: two rule families, fixed in advance, 32 settings:
  scalp_reversion (price stretched 2 or 3 standard deviations from its
  30- or 120-minute average) and scalp_momentum (new 1-hour or 4-hour
  high/low, joined on a small dip). Each risks 1 % per trade, cap 5x.
  Same walk-forward (pick on a year, trade 90 unseen days) and the same
  gate, and a rule must pass on BTC AND ETH. 1-minute data from January
  2023 is downloaded from Binance's free archive.
- Settings tried across all versions: 197.
- The dashboard's research card and the monthly report show the results.
- 26 self-tests (new: a touch is not a fill, a late cancel can still fill,
  the stop comes first in a tie, random 1-minute prices show no edge, and
  prices that really snap back are found, so the strictness isn't simply
  hiding everything).

### Results (user's laptop, 12 Dec 2026, 2,059,200 one-minute candles per
coin, 11 unseen 90-day windows)
- Every row NO EDGE and -100 %:
  - scalp_reversion BTC: Sharpe -7.11, 5.4 trades/day, -19.48 bps of the
    account per trade.
  - scalp_momentum BTC: Sharpe -10.3, 8.8 trades/day, -16.83 bps.
  - scalp_reversion ETH: Sharpe -6.93, 7.3 trades/day, -17.3 bps.
  - scalp_momentum ETH: Sharpe -6.89, 9.2 trades/day, -11.52 bps.
- Median month about -30 %; 0 to 3 % of months profitable.
- Why -100 %: about 0.2 % of the account lost per trade, compounded over
  roughly 5,000 to 9,000 trades, leaves nothing. Each trade risks 1 % with
  leverage up to 5x, so per unit of position the loss is about a fifth to
  a half of those figures.

## Doom Bot 1.2 (12 December 2026)

### What worked (your 1.1 run)
- Spreading the same rules over BTC, ETH and SOL helped: the portfolio's Sharpe
  was 0.72 and its worst drop -13.65 %, better than any single coin (BTC 0.54,
  ETH 0.63, SOL 0.36). The coins' results moved together only a little
  (correlation 0.21).
- It beat holding the 3 coins on risk: the basket made more (+163 %) but fell
  -85.6 % on the way.

### What didn't
- It still failed the gate: Sharpe 0.72 (needs 0.8) and 13 of 24 windows
  profitable (needs 60 %).
- Gold was skipped: Binance's gold history starts in 2025, too short to test.

### What changed
- No more tuning on history. 165 configurations have been tried, so the
  next evidence has to come from days nobody has seen.
- New forward_test.py and a "3-coin forward test" mode in the dashboard. It runs
  the exact 1.1 portfolio (doom_mix_news, one third per coin, 1 % risk per
  trade, cap 5x) on live Lighter prices for BTC, ETH and SOL, with fake money.
  Rules are frozen: settings are picked once from the last year, the same way
  the backtest picked them, and kept for 90 days. No daily learning, no
  monthly re-tune, and the dashboard's sizing settings don't touch it.
- Every forward-test trade goes to results/forward/trades.csv (with the coin).
  results/forward/portfolio.csv records each coin, the total and a "hold the 3
  coins" line every minute; the dashboard charts them together.
- The BTC-only modes are still there (pick them in the Mode list).
- monthly_report.py has a Forward test section first. `python monthly_report.py
  --forward` prints just that, in seconds.
- research.py and the monthly report now show a month-by-month table (best,
  worst and median month, how many months were up, how many made +100 %) for
  doom_mix at 2 % risk, the 3-coin portfolio and holding the coins.
- 21 self-tests (new: the live forward test gives exactly the backtest's signal,
  candle by candle).

## Doom Bot 1.1 (12 December 2026)

### What worked (your 1.0.1 run)
- doom_mix with risk sizing stayed the best BTC result: Sharpe 0.71 at 1 %
  risk (worst drop -19 %), 0.69 at 2 % (worst drop -35 %).
- The news filter kept helping doom_mix: Sharpe 0.51 off, 0.63 on.

### What didn't
- Still nothing passed on BTC alone. doom_mix at 2 % missed the Sharpe bar
  (0.69 vs 0.8) and the drawdown bar by 0.13 %.
- The choppy-market filter (doom_regime) made everything worse, Sharpe about
  0.1. It is no longer tested.

### What changed
- No more tweaking BTC-only variants: about 164 settings have been tried, so a
  narrow pass would most likely be luck.
- New portfolio.py: the same rules (doom_mix with the news filter on) on BTC,
  ETH, SOL and gold if Binance's free archive has gold from before 2021. Each
  market trades an equal slice, risking 1 % of its slice per trade, cap 5x.
  One portfolio, fixed in advance, judged once by the same gate against an
  equal-weight basket of the same coins bought and held.
- research.py now runs that portfolio and prints the total number of
  configurations tried across all versions (165).
- Open interest not added: Binance's free archive only has daily files from
  late 2021, and it would be a new setting to tune. Funding from other
  exchanges isn't in the free archive. Both are skipped.
- Paper mode still trades BTC only and stays labelled UNPROVEN. If the
  portfolio passes, the next version paper trades all the markets together.
- 20 self-tests (new: a portfolio of random markets never shows an edge).

## Doom Bot 1.0.1 (12 December 2026)

### What worked (your first real run, BTC 2020 to Nov 2026, all out-of-sample)
- Risk sizing is what makes leverage survivable: doom_mix at 2 % risk per
  trade with a 5x cap made +108.6 % with a -35.1 % worst drop (Sharpe 0.69).
  Spot BTC made +105.6 % but fell -77 % on the way.
- The news filter helped doom_mix: Sharpe 0.51 off, 0.63 on.
- The dashboard runs live on your laptop with Lighter prices and working buttons.

### What didn't
- No strategy passed the checks. Best at 1x was doom_mix, Sharpe 0.48 vs 0.50
  for just holding BTC.
- Fixed leverage: 5x lost 66 %, 10x and 20x were liquidated.
- The machine-learning model lost money once costs were doubled.
- Lighter refused one candle request with "400 Bad Request".

### What changed
- Fixed: Lighter candle download asked for a window shorter than one candle on
  its last page, which Lighter refuses. It now stops before that and keeps the
  pages it already has. Live history falls back to Binance if Lighter is down.
- Unproven mode: the tick box is now clearly named, and the status bar says
  UNPROVEN, paper money only, with the position size and what that size did
  in the test.
- Default position size: 2 % risk per trade, 5x cap (was 1 %).
- New strategy doom_regime: the Doom mix, but flat when the market is choppy
  (30-day efficiency ratio below its own past-year level).
- New research.py: tests 4 variants, fixed in advance, at the size they would
  really trade (doom_mix 2 %, doom_regime 1 % and 2 %, doom_regime with a 40 %
  volatility target, all capped at 5x), through the same gate, plus the ETH
  check for any that pass. Only a variant that passes both becomes the
  paper-trading candidate. It also runs inside run_all.py from now on.
- 19 self-tests (new: Lighter paging, regime filter can't see the future).

## Doom Bot 1.0 (December 2026)

### What worked
- The test engine: 17 self-tests pass, including liquidation at 20x, risk
  sizing losing about 1 % on a stop, trailing stops, no look-ahead, and a
  wiped-out account never scoring well.
- On made-up trending prices the trend rules and the Doom mix find the trend;
  on made-up random prices everything is rejected. The checks do their job.
- Dashboard and buttons: every button, bad-input case and price fallback
  passed an offline test with a fake exchange.

### What didn't
- First real BTC test (older code): EMA trend, RSI dip-buying and Bollinger
  reversion all failed the checks.
- Holding a 1x perp long since 2021 was wiped out in November 2022 because of
  funding (about 30 % a year in 2021), while spot BTC is up about 106 %.
- Short-term rules on hourly data: research finds no reliable intraday edge on
  BTC, so 1.0 doesn't chase "1000 trades a day".

### What changed
- New: Doom mix (9 parts, weights earned on past data only, losers dropped),
  machine-learning model, breakout, momentum, multi-timeframe trend, funding
  fade, shorts, news filter (FOMC and US jobs reports).
- New: leverage chosen from risk with a cap, Lighter liquidation in the
  backtest, ATR stops with trailing, fixed 1x/5x/10x/20x comparison.
- New: ETH check before anything counts as a candidate.
- New: daily champion vs challenger learning with a 14-day shadow test, and a
  monthly re-test.
- New: live dashboard (`python app.py`), one-command test (`python run_all.py`),
  monthly report (`python monthly_report.py`).

### Not in 1.0 yet
- Open interest and liquidation data, CPI dates (can be added in `data\events.csv`),
  gold and other assets.
- Lighter's live price stream format couldn't be checked from here; if it
  doesn't connect, the dashboard uses Binance's stream instead.
