"""
exchange.py - the two ways the runner talks to an exchange.

PaperExchange  dry-run and self-tests. Pretend account (starts at cap_usd), fills every
               order at the given price. Never needs a key, never sends anything.
LighterExchange live mode. Reads Lighter's public market list and your account, and sends
               orders signed by Lighter's own SDK (pip install lighter-sdk) with YOUR key
               from .env. The key never leaves this process.

Both answer the same questions:
  markets()        {coin: Market}            smallest order, decimals, last price
  account()        {"value": $, "positions": {coin: signed coin amount}}
  market_order(coin, amount, reduce_only)    amount > 0 buys, < 0 sells (coin units)
  stop_order(coin, amount, trigger)          reduce-only stop that closes `amount`
  cancel_all()
"""
import asyncio
import json
import math
import os
import time
from dataclasses import dataclass, field

import requests

LIGHTER_URL = "https://mainnet.zklighter.elliot.ai"


@dataclass
class Market:
    coin: str
    market_id: int
    min_base: float          # smallest order in coins
    min_quote: float         # smallest order in dollars
    size_decimals: int
    price_decimals: int
    price: float             # last trade price
    active: bool = True

    def min_order_usd(self):
        """Lighter's rule: the larger of min_base (coins) and min_quote (dollars)."""
        return max(self.min_base * self.price, self.min_quote)

    def round_size(self, amount):
        """Round a coin amount DOWN (towards zero) to what Lighter accepts. Never up."""
        step = 10 ** self.size_decimals
        return math.copysign(math.floor(abs(amount) * step + 1e-9) / step, amount)

    def smallest_size(self):
        """Smallest coin amount Lighter accepts, on its size grid (used only by 'smallest_order')."""
        step = 10 ** self.size_decimals
        need = max(self.min_base, self.min_quote / self.price if self.price else float("inf"))
        return math.ceil(need * step - 1e-9) / step

    def fits(self, amount):
        """True if this amount (coins, either sign) is at least Lighter's minimum."""
        a = abs(amount)
        return a >= self.min_base - 1e-12 and a * self.price >= self.min_quote - 1e-9


def _get(path, **params):
    last = None
    for k in range(3):
        try:
            r = requests.get(LIGHTER_URL + path, params=params, timeout=20,
                             headers={"User-Agent": "doom-bot-live/2.1"})
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last = e
            time.sleep(1 + 2 * k)
    raise last


def lighter_markets(coins):
    """Public market rules for our coins (no key)."""
    data = _get("/api/v1/orderBookDetails")
    out = {}
    for d in data.get("order_book_details") or []:
        c = str(d.get("symbol", "")).upper()
        if c not in coins or d.get("market_type", "perp") != "perp":
            continue
        out[c] = Market(coin=c, market_id=int(d["market_id"]),
                        min_base=float(d.get("min_base_amount") or 0),
                        min_quote=float(d.get("min_quote_amount") or 0),
                        size_decimals=int(d.get("size_decimals") if d.get("size_decimals") is not None
                                          else d.get("supported_size_decimals") or 0),
                        price_decimals=int(d.get("price_decimals") if d.get("price_decimals") is not None
                                           else d.get("supported_price_decimals") or 0),
                        price=float(d.get("last_trade_price") or d.get("mark_price") or 0),
                        active=str(d.get("status", "active")) == "active")
    return out


class PaperExchange:
    """Pretend account. Used for dry-run (with Lighter's real public prices) and self-tests."""
    name = "paper"

    def __init__(self, markets, state_path=None, start_usd=10.0):
        self._markets = markets
        self.path = state_path
        s = None
        if state_path and os.path.exists(state_path):
            with open(state_path, encoding="utf-8") as f:
                s = json.load(f)
        self.s = s or {"cash": float(start_usd), "positions": {}, "entry": {}, "stops": {}}
        self.sent = []                   # every order this object was asked to send

    def markets(self):
        return self._markets

    def set_prices(self, prices):
        for c, p in prices.items():
            if c in self._markets:
                self._markets[c].price = float(p)
        self._trigger_stops()

    def _trigger_stops(self):
        for c, st in list(self.s["stops"].items()):
            pos = self.s["positions"].get(c, 0.0)
            px = self._markets[c].price
            if pos > 0 and px <= st["trigger"] or pos < 0 and px >= st["trigger"]:
                self._fill(c, -pos, st["trigger"])
                self.s["stops"].pop(c, None)

    def account(self):
        value = self.s["cash"]
        for c, a in self.s["positions"].items():
            value += a * (self._markets[c].price - self.s["entry"][c])
        return {"value": round(value, 6), "positions": {c: a for c, a in self.s["positions"].items() if a}}

    def _fill(self, coin, amount, price):
        pos = self.s["positions"].get(coin, 0.0)
        entry = self.s["entry"].get(coin, price)
        new = pos + amount
        if pos and (pos > 0) != (amount > 0):                     # reducing: book profit
            closed = min(abs(amount), abs(pos))
            self.s["cash"] += math.copysign(closed, pos) * (price - entry)
            if abs(new) < 1e-12:
                new = 0.0
            elif (new > 0) != (pos > 0):                          # flipped side
                entry = price
        else:
            entry = (pos * entry + amount * price) / new if new else price
        self.s["positions"][coin] = new
        self.s["entry"][coin] = entry
        if not new:
            self.s["positions"].pop(coin, None)
            self.s["entry"].pop(coin, None)
            self.s["stops"].pop(coin, None)
        self.save()

    def market_order(self, coin, amount, reduce_only=False):
        self.sent.append(("market", coin, amount, reduce_only))
        pos = self.s["positions"].get(coin, 0.0)
        if reduce_only:
            if not pos or (pos > 0) == (amount > 0):
                return {"ok": False, "error": "reduce-only order would not reduce"}
            amount = math.copysign(min(abs(amount), abs(pos)), amount)
        self._fill(coin, amount, self._markets[coin].price)
        return {"ok": True}

    def stop_order(self, coin, amount, trigger):
        self.sent.append(("stop", coin, amount, trigger))
        self.s["stops"][coin] = {"amount": amount, "trigger": trigger}
        self.save()
        return {"ok": True}

    def cancel_all(self):
        self.sent.append(("cancel_all",))
        self.s["stops"] = {}
        self.save()
        return {"ok": True}

    def close(self):
        pass

    def save(self):
        if self.path:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.s, f, indent=1)
            os.replace(tmp, self.path)


class LighterExchange:
    """Real orders on Lighter. Needs pip install lighter-sdk and the three .env values."""
    name = "lighter"

    def __init__(self, keys, coins, slippage):
        try:
            import lighter                                   # Lighter's official SDK
        except ImportError as e:
            raise RuntimeError("live mode needs Lighter's SDK: run  pip install lighter-sdk") from e
        self._lighter = lighter
        self.account_index = keys["account_index"]
        self.api_key_index = keys["api_key_index"]
        self._key = keys["private_key"]
        self.coins = coins
        self.slippage = slippage
        self._markets = None
        self._client = None
        self._coi = int(time.time()) % 1_000_000 * 1000      # client order ids, rising

    def _signer(self):
        if self._client is None:
            self._client = self._lighter.SignerClient(
                url=LIGHTER_URL, account_index=self.account_index,
                api_private_keys={self.api_key_index: self._key})
            err = self._client.check_client()
            if err:
                raise RuntimeError(f"Lighter did not accept the API key: {err}")
        return self._client

    def markets(self):
        if self._markets is None:
            self._markets = lighter_markets(self.coins)
        return self._markets

    def account(self):
        data = _get("/api/v1/account", by="index", value=self.account_index)
        acc = (data.get("accounts") or [data])[0]
        pos = {}
        for p in acc.get("positions") or []:
            c = str(p.get("symbol", "")).upper()
            amt = float(p.get("position") or 0) * (1 if int(p.get("sign") or 1) >= 0 else -1)
            if amt:
                pos[c] = amt
        return {"value": float(acc.get("total_asset_value") or acc.get("collateral") or 0), "positions": pos}

    def _next_id(self):
        self._coi += 1
        return self._coi

    def _run(self, coro):
        # one event loop for the whole run: the SDK's web session belongs to the loop it started in
        if getattr(self, "_loop", None) is None:
            self._loop = asyncio.new_event_loop()
        return self._loop.run_until_complete(coro)

    def close(self):
        try:
            if self._client is not None:
                self._run(self._client.close())
        finally:
            if getattr(self, "_loop", None) is not None:
                self._loop.close()
                self._loop = None

    def market_order(self, coin, amount, reduce_only=False):
        m = self.markets()[coin]
        is_ask = amount < 0
        worst = m.price * (1 - self.slippage if is_ask else 1 + self.slippage)
        base = int(round(abs(amount) * 10 ** m.size_decimals))
        price = int(round(worst * 10 ** m.price_decimals))
        c = self._signer()
        _, resp, err = self._run(c.create_market_order(
            market_index=m.market_id, client_order_index=self._next_id(), base_amount=base,
            avg_execution_price=price, is_ask=is_ask, reduce_only=reduce_only,
            api_key_index=self.api_key_index))
        return {"ok": err is None, "error": err, "response": str(resp)[:300] if resp else None}

    def stop_order(self, coin, amount, trigger):
        m = self.markets()[coin]
        is_ask = amount < 0
        worst = trigger * (1 - self.slippage if is_ask else 1 + self.slippage)
        c = self._signer()
        _, resp, err = self._run(c.create_sl_order(
            market_index=m.market_id, client_order_index=self._next_id(),
            base_amount=int(round(abs(amount) * 10 ** m.size_decimals)),
            trigger_price=int(round(trigger * 10 ** m.price_decimals)),
            price=int(round(worst * 10 ** m.price_decimals)), is_ask=is_ask, reduce_only=True,
            api_key_index=self.api_key_index))
        return {"ok": err is None, "error": err, "response": str(resp)[:300] if resp else None}

    def cancel_all(self):
        c = self._signer()
        _, resp, err = self._run(c.cancel_all_orders(
            time_in_force=c.CANCEL_ALL_TIF_IMMEDIATE, timestamp_ms=0, api_key_index=self.api_key_index))
        return {"ok": err is None, "error": err}
