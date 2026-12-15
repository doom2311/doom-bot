# Doom Bot 2.1: the live runner (real money, small and capped)

The live runner trades the paper champion's breakout rule on Lighter with a small
separate balance. It starts in **dry-run**: it reads Lighter's real prices and
order rules and trades a pretend $15 account. Nothing is sent and no key is
needed. Real orders only start after **you** change one setting yourself.

Claude never sees, asks for or stores your key, and never places trades.

## What it does (your choice on Dec 15: BTC only, no daily stop)

- **BTC only, one position.** When BTC closes at its highest close of the last
  20 days, the bot holds one BTC position of Lighter's smallest size (about $10
  of BTC, at about 0.7x on $15) for the next day. When BTC is no longer at its
  20-day high, it closes the position. Most days it holds nothing.
- **Why BTC only:** the $15 size check (5,000 one-year Monte Carlo paths) gave
  BTC only a typical year of about +11.5 % (+5.2 % if the edge is half as good)
  and a 0 % chance of a 30 % drop. Every choice that also used other coins had a 52 % or higher
  chance of a 30 % drop. Since 2023 BTC's worst position fell 8.2 %.
- **No daily stop:** the check showed a $0.30 daily stop cut BTC only's typical
  year from +11.5 % to +9.3 % and changed little else, so it is off.
- These numbers are a history test. Real results can be worse.

The settings live in `live_config.json`: `"coins": ["BTC"]`,
`"sizing": "smallest_order"`, `"cap_usd": 15`, `"daily_loss_pct": 0` (0 = off).

## Safety rules built in

- **Dry-run is the default.** Live needs `"mode": "live"` in `live_config.json`
  AND your three `.env` values. Without both it refuses and sends nothing.
- **$15 cap:** all positions together never above `cap_usd x max_notional_x`
  ($15). An order is never rounded up; if BTC's smallest order were over $15
  the bot would skip it and say so.
- **Too-big account:** if the account holds more than `max_account_usd` ($50) it
  trades nothing. This bot is for a small separate wallet only.
- **Total stop (30 %):** if the account falls 30 % below where it started ($15
  becomes $10.50), everything is closed and the bot stops until you run
  `RESUME.bat`. It acts when the bot runs, so keep `RUN_LIVE_BOT.bat` open while
  a position is held if you can.
- **No daily stop and no stop order on Lighter.** A position stays open while
  your laptop is off and closes on the next run after its signal ends.
- **Kill switch:** double-click `KILL_SWITCH.bat`. It closes every position,
  cancels every order and stops the bot. Only `RESUME.bat` starts it again.

## Step 1: dry run (do this first, no key needed)

1. Unzip `doom-bot-2.1.zip` over your folder as usual. `results\` stays.
   If you already ran the first 2.1, delete `live_config.json` and the
   `results\live` folder first, so the BTC-only settings and a fresh $15
   pretend account are used.
2. Double-click `CHECK_LIVE.bat`. It prints BTC's smallest order on Lighter
   today and whether it fits $15 (it should be about $10, "yes").
3. Double-click `RUN_LIVE_BOT.bat`. It runs the daily step, then checks safety
   every 5 minutes. Leave it open as long as you like; close it any time.
4. Paste `results\live\daily_summary.md` into the chat.

`live_config.json` is made on the first run. Unzipping a new version never
replaces it.

## Step 2: live (only when you decide)

1. Make a **new, separate wallet**. Put only the money you are fine losing in it
   (you said $15), and deposit it to Lighter from that wallet.
2. In Lighter, create an API key in slot **4 or higher** (0 to 3 belong to
   Lighter's own apps). Limit it if Lighter lets you: market BTC only, your own
   IP address, an end date about 30 days ahead.
3. Your account number: open
   `https://mainnet.zklighter.elliot.ai/api/v1/accountsByL1Address?l1_address=`
   followed by the NEW wallet's address. The first `sub_accounts` entry's
   `index` is your account number.
4. Open `.env` (copy `.env.example` if you have none) and fill in
   `LIGHTER_API_PRIVATE_KEY`, `LIGHTER_API_KEY_INDEX`, `LIGHTER_ACCOUNT_INDEX`.
   Never paste these in chat or anywhere else.
5. In a terminal in the folder: `pip install lighter-sdk`
6. In `live_config.json`, change `"mode": "dry-run"` to `"mode": "live"`.
   Leave the rest as it is.
7. Double-click `RUN_LIVE_BOT.bat`. The window says REAL MONEY at the top.

## When does it trade?

Once a day, on the first run after 00:05 UTC (5:35 AM IST), using the day that
just closed. If your laptop was off, it acts when you next open
`RUN_LIVE_BOT.bat`. Nothing protects the position on Lighter while the laptop is
off (no daily stop, as chosen); the total stop and the exit act on the next run.

## Not yet checked against real Lighter (checked only on a fake exchange)

These were built from Lighter's documents and SDK, and tested on a fake
exchange, because Claude's cloud can't reach Lighter. Your first dry run checks
the first two; the first live day checks the rest:

- the names of Lighter's market-rule fields (smallest order, decimals);
- reading your account value and positions;
- sending market orders and cancel-all with the SDK.

If anything fails, the run stops and `results\live\events.log` says what
happened. Nothing is retried in a loop.

## Files

- `live_runner.py`, `live_bot\` the runner; `test_live.py` its 35 self-tests
- `RUN_LIVE_BOT.bat`, `CHECK_LIVE.bat`, `KILL_SWITCH.bat`, `RESUME.bat`
- `results\live\daily_summary.md` today's summary (paste this),
  `history.csv` one row per run, `events.log` every order
