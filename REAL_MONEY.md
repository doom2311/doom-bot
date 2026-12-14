# How real money would work with Lighter (plain answer)

Short answer: you will **not** connect your wallet to the bot, and you will
**not** give anyone your seed phrase or private key. The bot would use a
Lighter **API key** that you create yourself, for a separate account that
holds only the money you are willing to lose. That step comes later, only
after the forward tests look good for a few months, and only when you say so.

## How Lighter signs bot trades (from docs.lighter.xyz, read December 2026)

- Your wallet (MetaMask etc.) owns your Lighter account. It stays with you.
- You create an API key pair in Lighter. Registering it needs one
  signature from your wallet. Key slots 0 to 3 belong to Lighter's own
  apps; a bot uses a slot from 4 to 254.
- The API key can: place, change and cancel orders; change leverage and
  margin; manage sub-accounts; move money between accounts that **you**
  own; and withdraw, but only back to your own wallet address.
- The API key cannot: send money to someone else's account, or make fast
  withdrawals (those need your wallet).
- Your wallet can restrict a key: only some markets (up to 16), only some
  IP addresses (up to 16), and an end date. Making a new key in the same
  slot cancels the old one at once. An expired key does not cancel orders
  that are already open.

## The important warning

There is **no "trade only" key** on Lighter. On 16 November 2026 a leaked
API key was used to drain roughly $10 to 15 million from market-maker
accounts: the attacker made a public pool with 0 % fee from the victim's
account and moved the victim's money into it with "same owner" transfers.
Lighter paused withdrawals; reports say about half was recovered.

So treat the API key as the money in that account. Anyone who has the key
can lose all of it.

## The safe setup (when the time comes)

1. Use a **separate wallet** just for bot trading, and fund its Lighter
   account only with money you can afford to lose. Your main wallet and
   main savings never touch the bot.
2. Create the API key yourself in Lighter (slot 4 or higher).
3. Restrict it with your wallet: markets BTC, ETH, SOL only; IP address of
   your own server only; end date about 30 days ahead (renew monthly).
4. Type the key **only** into your own server's secret settings. Never
   paste it in this chat, in an email, in a file you send, or in the code.
5. If anything looks wrong, make a new key in the same slot: the old one
   stops working immediately.

A key on a cloud server means the cloud company's machines hold it. That is
normal for bots, but it is one more place it could leak. The IP limit
and the small separate account are what keep the damage small.

## What Claude does and does not do

- Claude never asks for, sees or stores your key, seed or wallet.
- Claude never places trades and never runs or changes a real-money bot.
- The current code has **no** order-sending part. A live version would be
  a separate release that you read, approve and switch on yourself.
- Monthly updates go to paper trading automatically. Real money gets a new
  version only after you approve that version.

## When to even think about real money

Only when all of these are true:

- the 1.5 forward test (live prices, fake money) has run at least 3 months;
- its results are close to the backtest (Sharpe and drawdown);
- you have decided how much you can lose without it hurting you.
