# Doom Bot 2.2: the live runner on GitHub (laptop can stay off)

2.2 is the 2.1 live runner, run once a day by GitHub instead of your laptop:

- BTC only, one position.
- **Size 2x (your choice on Dec 19):** the position is 2 times the account,
  counted on at most $15, so about $30 of BTC on $15. It is set when the
  position opens and then kept as it is until the signal ends. If 2x is below
  Lighter's smallest order ($10), it doesn't open.
- $15 cap, 30 % total stop, refuses an account holding more than $50.
- No daily stop (your choice on Dec 15).
- It runs at 5:50 AM IST, right after Lighter's daily close, and once more at
  7:50 AM IST in case GitHub skips the first run.
- Every run reads your open position from Lighter itself and only moves it to
  today's target, so a second run sends nothing new.

**It starts in DRY RUN.** Nothing real is sent until you set one setting
yourself (step 4). Claude never sees, asks for or stores your key, and never
places trades.

## Step 1: make the "live" place for your settings

1. Open the repo on GitHub, then **Settings > Environments**.
2. If you see **live**, click it. If not, click **New environment**, type
   `live` and click **Configure environment**.
3. Under **Deployment branches and tags**, pick **Selected branches and tags**,
   click **Add deployment branch or tag rule** and type
   `claude/github-actions-paper-bot-y420nd`. This means only the main bot
   branch can ever use your key.

## Step 2: a separate wallet and a limited key

1. Make a **new, separate wallet**. Put in only the $15 you are fine losing,
   and deposit it to Lighter from that wallet.
2. In Lighter, create an API key in slot **4 or higher**. If Lighter lets you
   limit it, choose market BTC only and an end date about 30 days ahead.
   **Don't** limit it to an IP address: GitHub runs the bot from a different
   address every day, so an IP limit would block it.
3. Your account number: open
   `https://mainnet.zklighter.elliot.ai/api/v1/accountsByL1Address?l1_address=`
   followed by the NEW wallet's address. The first `sub_accounts` entry's
   `index` is your account number.

## Step 3: add the key to GitHub (only you do this)

In **Settings > Environments > live**:

1. Under **Environment secrets**, click **Add environment secret** twice:
   - Name `LIGHTER_API_PRIVATE_KEY`, value: the API key's private key.
   - Name `LIGHTER_ACCOUNT_INDEX`, value: your account number.
2. Under **Environment variables**, click **Add environment variable**:
   - Name `LIGHTER_API_KEY_INDEX`, value: your key slot (for example `4`).

Never paste these in chat, in a file or anywhere else. GitHub hides secrets
in the run pages, and nobody, Claude included, can read them back.

Now check it, still in dry run: go to **Actions > Doom Bot 2.2 live runner >
Run workflow**. When it finishes, open the run and the **daily** box. It
should say "Dry run on your real account", show your $15 and "Positions:
none", and list what it would send. Nothing is sent.

## Step 4: switch on real orders (only when you decide)

In **Settings > Environments > live > Environment variables**, add
`DOOM_LIVE` with the value `on`. From the next run it sends real orders. The
run page then says REAL MONEY.

## Stop it

- **Close everything and stop:** change `DOOM_LIVE` to `close`, then click
  **Run workflow**. It closes every position, cancels every order and opens
  nothing on every run until you change it again.
- **Back to dry run:** change `DOOM_LIVE` to `off` (or delete it).
- **Turn the whole thing off:** Actions > Doom Bot 2.2 live runner > the
  **...** menu > **Disable workflow**.

## Good to know

- **The run pages are public**, because the repo is public. They show the mode,
  the signal, orders, your account value and BTC position. They never show the
  key or the account number.
- **Total stop:** if the account falls to $10.50 (30 % below $15), every run
  closes everything and opens nothing. If you add money later, it trades again.
  At 2x that is a BTC fall of about 15 % while the bot holds it. The bot checks
  once a day, so a big fall inside one day can go past $10.50 before it closes.
- **What 2x means, from the Dec 18 history test** (`cloud/results/research/leverage_15usd.md`):
  about +34 % a year in the past against +11 % at the old $10 size, but a worst
  fall of 28 % instead of 8 %, and about a 5 % chance in a year of hitting the
  30 % stop (16 % if the edge is only half as good). Losing everything needs
  BTC to fall about 49 % in one day.
- **If a run fails** (for example Lighter refuses an order), the run shows red
  and GitHub emails you.
- **Don't run the laptop bot at the same time** in live mode on the same
  account. Both would trade the same position.
- **Your key can do more than trade** (Lighter keys aren't trade-only), so the
  separate $15 wallet is what limits the damage if it ever leaks.
- These numbers come from a history test. Real results can be worse.
