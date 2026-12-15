# Doom Bot 2.1: the live runner (real money, small and capped)

The live runner trades the paper champion (the 20-day breakout rule) on Lighter
with a small separate balance. It starts in **dry-run**: it reads Lighter's real
prices and order rules and trades a pretend $10 account. Nothing is sent and no
key is needed. Real orders only start after **you** change one setting yourself.

Claude never sees, asks for or stores your key, and never places trades.

## What $10 can trade (please read first)

Lighter's smallest order is **$10 per coin** (or a minimum coin amount, if that
is bigger). The paper champion keeps risk low (10 % yearly ups and downs), so on a
$10 account it wants positions of only **$0.10 to $0.70 per coin**. That is far
below $10, so with the normal setting the bot **skips almost every trade** and
writes down why. It never rounds an order up past the risk rule.

There are two settings (in `live_config.json`, key `sizing`):

1. **`risk_rule`** (default): the paper champion exactly. On $10 it will almost
   never trade. It mostly shows that the plumbing works and what it would do.
2. **`smallest_order`**: BTC only. When BTC closes at a 20-day high, hold one
   position of Lighter's smallest size (about $10) for the next day. For this set
   `"coins": ["BTC"]` and `"max_notional_x": 1.5`. On history since mid-2023 the
   same rule made about +66 %, with a worst drop of about -15 %, but only about
   +1.4 % in the last 12 months. It is in BTC on about 1 day in 7. This is a
   bigger risk per dollar than the paper champion, on a tiny account.

## Safety rules built in

- **Dry-run is the default.** Live needs `"mode": "live"` in `live_config.json`
  AND your three `.env` values. Without both it refuses and sends nothing.
- **$10 cap:** the bot sizes as if the account holds at most `cap_usd` ($10),
  even if the wallet holds more. All positions together never above
  `cap_usd x max_notional_x`.
- **Too-big account:** if the account holds more than `max_account_usd` ($50) it
  trades nothing. This bot is for a small separate wallet only.
- **Daily stop (3 % of $10 = $0.30):** each position gets a stop order on Lighter
  itself, so it works even when your laptop is off. If the day's loss reaches the
  limit anyway, everything is closed until the next day.
- **Total stop (30 %):** if the account falls 30 % below where it started,
  everything is closed and the bot stops until you run `RESUME.bat`.
- **Kill switch:** double-click `KILL_SWITCH.bat`. It closes every position,
  cancels every order and stops the bot. Only `RESUME.bat` starts it again.

## Step 1: dry run (do this first, no key needed)

1. Unzip `doom-bot-2.1.zip` over your folder as usual. `results\` stays.
2. Double-click `CHECK_LIVE.bat`. It prints Lighter's smallest order per coin
   today and which ones fit $10.
3. Double-click `RUN_LIVE_BOT.bat`. It runs the daily step, then checks safety
   every 5 minutes. Leave it open as long as you like; close it any time.
4. Paste `results\live\daily_summary.md` into the chat.

`live_config.json` is made on the first run. Unzipping a new version never
replaces it.

## Step 2: live (only when you decide)

1. Make a **new, separate wallet**. Put only the money you are fine losing in it
   (you said $10), and deposit it to Lighter from that wallet.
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
6. In `live_config.json`, change `"mode": "dry-run"` to `"mode": "live"`, and set
   `sizing` as you chose above.
7. Double-click `RUN_LIVE_BOT.bat`. The window says REAL MONEY at the top.

## When does it trade?

Once a day, on the first run after 00:05 UTC (5:35 AM IST), using the day that
just closed. If your laptop was off, it acts when you next open
`RUN_LIVE_BOT.bat`. The stop orders stay on Lighter while the laptop is off.

## Not yet checked against real Lighter (checked only on a fake exchange)

These were built from Lighter's documents and SDK, and tested on a fake
exchange, because Claude's cloud can't reach Lighter. Your first dry run checks
the first two; the first live day checks the rest:

- the names of Lighter's market-rule fields (smallest order, decimals);
- reading your account value and positions;
- sending market orders, stop orders and cancel-all with the SDK.

If anything fails, the run stops and `results\live\events.log` says what
happened. Nothing is retried in a loop.

## Files

- `live_runner.py`, `live_bot\` the runner; `test_live.py` its 28 self-tests
- `RUN_LIVE_BOT.bat`, `CHECK_LIVE.bat`, `KILL_SWITCH.bat`, `RESUME.bat`
- `results\live\daily_summary.md` today's summary (paste this),
  `history.csv` one row per run, `events.log` every order and stop
