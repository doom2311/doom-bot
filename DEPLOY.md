# Running Doom Bot in the cloud (paper trading, 24/7)

Your laptop can only run 2 to 3 hours at a time. A small cloud server runs
the fake-money paper tests and the nightly re-test all day and night, keeps
the dashboard up, and gets each monthly version without you unzipping anything.
The step-by-step plan for Ample is in AMPLE_PLAN.md (nothing is set up yet).

**Nothing in this setup trades real money or holds an exchange key.**

## What runs

`python service.py` (the `Procfile` says the same thing). It:

1. opens the dashboard; the page asks for a password first;
2. starts every paper test on its own (the 1.9 books every hour, the 1.7
   funding-mix and trendline tests), and after any restart catches up on the
   hours it missed;
3. restarts the paper tests a minute after any error;
4. runs the nightly re-test every day at 00:40 UTC (6:10 AM in India), and the
   full research again once a week;
5. writes the monthly report on the 1st of each month.

It is exactly what `python app.py` does on your laptop, minus the browser window.

## Settings (environment variables on the server)

| name | what | example |
|---|---|---|
| `DOOM_DASHBOARD_PASSWORD` | password for the dashboard (required; any user name works) | a long random phrase |
| `DOOM_DATA_DIR` | a folder that survives updates; all trades, equity and state live here | `/data` |
| `PORT` | port the dashboard listens on (most hosts set this) | `8050` |
| `DOOM_HOST` | `0.0.0.0` on a server (the default for service.py) | `0.0.0.0` |

Without a password the service refuses to open itself to the internet.
`/healthz` answers `{"ok": true}` without a password and shows nothing else,
for the host's "is it alive" check.

## Setting it up on Ample (we do this together)

Every Ample step needs your yes, so we do it together:

1. Create a small Python 3.12+ server or app on your Ample account.
2. Put the code in one folder (for example `/srv/doom-bot/code`) and make a
   separate folder for the history (`/srv/doom-bot/state`, set as
   `DOOM_DATA_DIR`).
3. Install the four packages in `requirements.txt`.
4. Set the password and start `python service.py` as a service with a
   public HTTPS address.
5. Open the address, enter the password, and check the open positions and
   paper accounts.

The first start downloads years of prices for about 18 coins from Binance's
public archive, so the page fills in after several minutes.

## How the monthly update works (no reinstalling)

1. All month the server logs every fake trade and every nightly re-test
   result in `DOOM_DATA_DIR`.
2. On the 1st the server writes the monthly report there.
3. I read it (with your yes for the Ample call), build the next version,
   and test it.
4. You approve the new version; I replace only the code folder and restart
   the service. The history folder is not touched, so the forward tests
   carry on with the same start date and trades.
5. If a new version misbehaves, the old code folder goes back the same way.

Paper trading gets each new version this way. Real money never updates on
its own; see REAL_MONEY.md.

## Things that can go wrong

- **Binance blocks some cloud regions.** The history, the daily candles and
  the live price list come from Binance's public data. Pick a server region
  where Binance answers (check before setting it up; AMPLE_PLAN.md step 2).
  If a download fails, the nightly re-test keeps yesterday's results and
  tries again the next night.
- **The server restarts.** The service picks up where it stopped and
  replays the missed hours.
- **Disk.** The history grows by a few MB a month.

## Checks run on this side (fake data)

Password required for the page, the data and the "Run tests now" button;
health check open; refuses the internet without a password; every automatic
job starts by itself; files go only to `DOOM_DATA_DIR`; a failed download
keeps the old results. See test_backtester.py.
