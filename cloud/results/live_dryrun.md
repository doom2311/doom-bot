# Doom Bot 2.1 dry-run check on GitHub (real Lighter public data, no key)

Run 2026-12-19 10:43 UTC. Read-only: Lighter's public market list and candles only. No key, no account, no order endpoint, nothing sent.

- Settings: mode dry-run, coins BTC, sizing smallest_order, cap $15, daily stop off, total stop 30 %. Settings check: ok.

## 1. Lighter's public market rules for BTC

- orderBookDetails answered with 256 markets.
- Raw fields (scalar ones):

```
{
 "base_asset_id": 0,
 "base_interest_rate": "0.0100",
 "closeout_margin_fraction": 80,
 "created_at": "1737098461107",
 "daily_base_token_volume": 26606.22916,
 "daily_price_change": 5.587930035180102,
 "daily_price_high": 47470.6,
 "daily_price_low": 43807.7,
 "daily_quote_token_volume": 1220634491.595622,
 "daily_trades_count": 720340,
 "default_initial_margin_fraction": 500,
 "default_price": 0,
 "end_timestamp": 0,
 "fee_collector_account_index": 0,
 "funding_clamp_big": "4.0000",
 "funding_clamp_small": "0.0500",
 "funding_premium_multiplier": 100,
 "index_price": "47017.1",
 "is_frozen": false,
 "is_maker_fee_enabled": true,
 "is_taker_fee_enabled": true,
 "last_trade_price": 46998.4,
 "liquidation_fee": "1.0000",
 "maintenance_margin_fraction": 120,
 "maker_fee": "0.0000",
 "mark_price": "47002.8",
 "market_deployer": "lighter",
 "market_flags": 0,
 "market_id": 1,
 "market_type": "perp",
 "min_base_amount": "0.00007",
 "min_initial_margin_fraction": 200,
 "min_quote_amount": "10.000000",
 "multiplier": "1.000000000000000000",
 "open_interest": 1952.83621,
 "open_interest_limit": "1533048.96810",
 "open_interest_usd": "183577539.622776",
 "operator_account_index": 1,
 "order_quote_limit": "281474976.710655",
 "outcome": 0,
 "price_decimals": 1,
 "quote_asset_id": 0,
 "quote_multiplier": 1,
 "settlement_cap": 0,
 "settlement_price": 0,
 "settlement_type": 0,
 "size_decimals": 5,
 "start_timestamp": 0,
 "status": "active",
 "strategy_index": 2,
 "supported_price_decimals": 1,
 "supported_quote_decimals": 6,
 "supported_size_decimals": 5,
 "symbol": "BTC",
 "taker_fee": "0.0000"
}
```

## 2. How the bot reads them

- Market id 1, active True, last price $46,998.40.
- min_base 7e-05 BTC, min_quote $10, size decimals 5, price decimals 1.
- Smallest order the bot would send: 0.00022 BTC = **$10.34**. Fits the $15 limit: **yes**. Passes Lighter's minimum check: yes.
- Rounding check: 0.00022 BTC after rounding down (same as above: yes).

## 3. One dry-run daily step (pretend $15 account)

```
Doom Bot 2.1 live runner, 2026-12-19 10:43 UTC, mode DRY-RUN (no real orders)

- Account value: $15.00 (start $15.00, +0.0 % since 2026-12-19; today +0.00 $)
- Positions: none (in cash)
- Signal from 2026-12-18 close: nothing to hold
- Limits: BTC only, cap $15, daily stop off, total stop 30.0 %. Running.
```
- Pretend orders: [('cancel_all',)]

- Lighter daily candles loaded: 395 days, last closed day 2026-12-18.
- BTC close $45,721.30; 20-day high $59,978.50 (-23.8 %). Signal on: **no**.
- Last 5 closes: Dec 14 $45,718, Dec 15 $44,280, Dec 16 $44,018, Dec 17 $44,814, Dec 18 $45,721

## Result

- ALL OK
- Only a real key and a real order can check: reading the account value and positions, signing and sending a market order, cancel-all, and the fill price.
