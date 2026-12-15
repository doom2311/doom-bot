# Doom Bot 2.1 dry-run check on GitHub (real Lighter public data, no key)

Run 2026-12-15 15:18 UTC. Read-only: Lighter's public market list and candles only. No key, no account, no order endpoint, nothing sent.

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
 "daily_base_token_volume": 21295.35588,
 "daily_price_change": -4.4707269255903945,
 "daily_price_high": 47250,
 "daily_price_low": 43655.6,
 "daily_quote_token_volume": 966688222.41934,
 "daily_trades_count": 648726,
 "default_initial_margin_fraction": 500,
 "default_price": 0,
 "end_timestamp": 0,
 "fee_collector_account_index": 0,
 "funding_clamp_big": "4.0000",
 "funding_clamp_small": "0.0500",
 "funding_premium_multiplier": 100,
 "index_price": "44765.8",
 "is_frozen": false,
 "is_maker_fee_enabled": true,
 "is_taker_fee_enabled": true,
 "last_trade_price": 44744.8,
 "liquidation_fee": "1.0000",
 "maintenance_margin_fraction": 120,
 "maker_fee": "0.0000",
 "mark_price": "44744.0",
 "market_deployer": "lighter",
 "market_flags": 0,
 "market_id": 1,
 "market_type": "perp",
 "min_base_amount": "0.00007",
 "min_initial_margin_fraction": 200,
 "min_quote_amount": "10.000000",
 "multiplier": "1.000000000000000000",
 "open_interest": 2097.59503,
 "open_interest_limit": "1610441.49020",
 "open_interest_usd": "187709584.044640",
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

- Market id 1, active True, last price $44,744.80.
- min_base 7e-05 BTC, min_quote $10, size decimals 5, price decimals 1.
- Smallest order the bot would send: 0.00023 BTC = **$10.29**. Fits the $15 limit: **yes**. Passes Lighter's minimum check: yes.
- Rounding check: 0.00023 BTC after rounding down (same as above: yes).

## 3. One dry-run daily step (pretend $15 account)

```
Doom Bot 2.1 live runner, 2026-12-15 15:18 UTC, mode DRY-RUN (no real orders)

- Account value: $15.00 (start $15.00, +0.0 % since 2026-12-15; today +0.00 $)
- Positions: none (in cash)
- Signal from 2026-12-14 close: nothing to hold
- Limits: BTC only, cap $15, daily stop off, total stop 30.0 %. Running.
```
- Pretend orders: [('cancel_all',)]

- Lighter daily candles loaded: 395 days, last closed day 2026-12-14.
- BTC close $45,718.50; 20-day high $60,553.60 (-24.5 %). Signal on: **no**.
- Last 5 closes: Dec 10 $46,892, Dec 11 $46,943, Dec 12 $47,615, Dec 13 $47,573, Dec 14 $45,718

## Result

- ALL OK
- Only a real key and a real order can check: reading the account value and positions, signing and sending a market order, cancel-all, and the fill price.
