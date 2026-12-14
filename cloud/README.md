# Doom Bot cloud runner (paper money only)

Runs on GitHub Actions once a day at 00:15 UTC (5:45 AM IST), with no laptop and no
cost (a run takes about a minute; private repos get 2,000 free minutes a month).
It never sends an order and holds no keys or secrets.

## Reading the results

| File | What it is |
|---|---|
| `cloud/results/latest.md` | Today's report: equity, return, what each book holds now |
| `cloud/results/log.csv` | Append-only: one row per book per day (return, equity, leverage, positions). Never rewritten |
| `cloud/results/runs.csv` | Append-only: one row per run (price source, self-tests, ok/failed) |
| `cloud/results/summary.json` | `latest.md` for scripts |
| `cloud/results/state.json` | Frozen on the first run: the coin list and the funding unit |
| `cloud/results/weekly_review.md` | Challenger vs champion, plus the week's research (Sundays and manual runs) |
| `cloud/results/research/latest.md` | Every queued idea tested on history against the champion |
| `cloud/results/research/weekend_check.md` | Do Saturday and Sunday really move less? |
| `cloud/results/latest_error.md` | Only exists while the last run failed to get prices |
| `cloud/data/daily/<COIN>.csv` | Price cache (daily candles + daily funding), so runs stay short |

A book's positions are decided at a day's close (00:00 UTC) and held the next day.
`log.csv` row for date D = the return earned during D and the positions decided at D's close.
The first row of each book (the day before its start) has no return: it is the first book.

## What runs

`strategies/champion.json` (version `cloud-1.0`):
- `max_breakout`: 20-day high breakout, long only, sized to 10 % yearly volatility (half size).
- `tsmom_28_5`: 28-day trend, long only, 5 slices, 10 % yearly volatility (half size).
Both start 2026-12-14 with $1,000 of fake money each. Limits: 30x total leverage cap,
Lighter's per-coin leverage, margin at most 90 % of the account, no minimum leverage.

Prices: Lighter's public API first, Hyperliquid's as backup (Binance blocks US servers).
Costs: spread + slippage per trade (Lighter Standard has 0 fees), funding paid by longs.

Differences from the laptop paper tests: Lighter prices and funding instead of Binance's,
no CoinGecko top-100 filter, coins limited to those Lighter lists. Expect small differences.

## Each run, in order

1. `daily.py --probe`: which price source answers (printed in the log).
2. `selftest.py`: no lookahead, catch-up after missed days, costs and funding charged,
   leverage and margin caps, a second engine agrees. If any fail, no book is updated.
3. `daily.py`: download the newest whole days, recompute every book from its start,
   append the days not logged yet (missed runs are filled in), write the reports.
4. `weekly_review.py` on Sundays (read-only).
5. Commit `cloud/results` and `cloud/data` back to the repo.

## Shipping a new version (a session does this, never a daily run)

1. Pull first: the daily run commits every day.
2. A new idea goes in as a **challenger**: add its function to `doom/engine.py` FAMILIES
   with a self-test, then `strategies/challengers/<name>.json` (see the README there),
   start = the day it is registered. It runs as its own paper book from then on.
3. Never edit `champion.json` settings in place. When `weekly_review.py` says PROMOTE:
   copy `strategies/champion.json` to `archive/<old version>/champion.json`, write the new
   champion with a new version (`cloud-1.1`, ...) whose book keeps the challenger's start
   date, and retire the challenger file (add `"retired": "<date>"`, move it to `archive/`).
   Nothing is deleted; old rows stay in `log.csv` under their old version.
4. Run `python selftest.py` locally, push, then trigger the workflow by hand
   (Actions tab, "Doom Bot daily paper run", Run workflow) and read `latest.md`.

Real money never starts from here.

## Research runs (`.github/workflows/research.yml`)

Every 2 hours on weekdays (UTC). Self-tests first, then `research.py` tests every idea in
`strategies/research_queue.json` that has no result yet, on Hyperliquid daily prices since
2023 (`data/research/`). An idea is tested once; a changed idea gets a new name. An idea that
beats its champion on older and recent days (p < 0.05), survives double costs and doesn't drop
much deeper starts as a paper challenger from the next day (at most 6 at once). Only the
weekly review, on forward days, can say PROMOTE.

Because prices are daily, a run between two daily closes has nothing new to test unless new
ideas were added to the queue; such runs end in about a minute without a commit.
