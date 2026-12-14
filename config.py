"""
config.py  -  every setting of the bot lives here.

Change values here, not inside the other files.
Nothing in this project places real orders or needs an API key.
"""

import os
import sys

BOT_NAME = "Doom Bot"
VERSION = "2.0.1"

# ---------------------------------------------------------------
# Which market
# ---------------------------------------------------------------
SYMBOL = "BTC"            # Lighter symbol. Try "ETH" or a gold market later
                          # to check that a rule works on more than one asset.
BINANCE_SYMBOL = "BTCUSDT"  # used only for long price history (Lighter's own
                            # history is short because the exchange is new)
TIMEFRAME = "1h"          # candle size used by the strategies

# ---------------------------------------------------------------
# Trading costs on Lighter (Standard account)
#   Source: docs.lighter.xyz/trading/trading-fees (read Dec 2026)
#   Standard account: 0 maker / 0 taker fee, but taker orders and
#   cancels wait 300 ms. "Zero fee" is not "zero cost":
#   we still pay the spread, slippage and funding.
# ---------------------------------------------------------------
TAKER_FEE = 0.0           # 0.0 for Standard. Premium would be 0.00028 (0.028 %)
HALF_SPREAD_BPS = 0.5     # half of bid-ask spread, in basis points (1 bp = 0.01 %)
                          # Paper trading measures the real value; update it then.
SLIPPAGE_BPS = 1.0        # extra price we lose when our order eats the book
LATENCY_SECONDS = 0.3     # Standard account taker delay

# ---------------------------------------------------------------
# Risk
# ---------------------------------------------------------------
START_EQUITY = 1000.0     # paper money, in USD
LEVERAGE = 1.0            # position size = equity x LEVERAGE. Keep 1 while testing.
MAINTENANCE_MARGIN = 0.012  # Lighter BTC maintenance margin (1.2 %, from
                            # docs.lighter.xyz/trading/contract-specifications,
                            # Dec 2026). If account value falls below this share
                            # of the position, Lighter liquidates it. XAU is 0.024.

# How big each trade is. Two ways:
#   SIZING = "fixed": position = account x LEVERAGE (simple, used for the main test at 1x)
#   SIZING = "vol"  : volatility targeting (bigger when the market is calm)
#   SIZING = "risk" : each trade risks RISK_PER_TRADE_PCT of the account between entry
#                     and stop-loss. The bot picks the leverage itself from the stop
#                     distance, never above MAX_LEVERAGE, and always keeps the
#                     liquidation price beyond the stop-loss.
SIZING = "risk"
RISK_PER_TRADE_PCT = 2.0  # lose at most about 2 % of the account if the stop is hit
                          # (Doom Bot 1.0 test: doom_mix at 2 %, cap 5x = +108.6 %, max drawdown -35 %, Sharpe 0.69)
MAX_LEVERAGE = 5.0        # hard cap on leverage
VOL_TARGET_PCT = 40.0     # for SIZING = "vol": aim for about 40 % yearly swings
RISK_STOP_ATR = 3.0       # stop distance (in ATRs) used when a strategy has none

# Leverage settings the report tests, so you can see what each does to real history
FIXED_LEVERAGE_TESTS = [1, 5, 10, 20]
RISK_TESTS = [1.0, 2.0, 5.0]           # % of account risked per trade
LEVERAGE_CAPS = [5, 10, 20]            # leverage caps tested with risk sizing
VOL_TESTS = [20.0, 40.0, 80.0]         # yearly volatility targets tested (cap 20x)
CHECK_SYMBOL = "ETHUSDT"               # the winning rules must also work on this coin

# ---------------------------------------------------------------
# Walk-forward test (how we avoid fooling ourselves)
#   Tune on TRAIN_DAYS, then trade the next TEST_DAYS with those
#   settings on data the tuning never saw. Slide forward and repeat.
# ---------------------------------------------------------------
TRAIN_DAYS = 365
TEST_DAYS = 90
VALIDATION_DAYS = 90       # ML only: last part of the training period used to pick its settings
MIN_TRADES_TO_TRUST = 10  # ignore settings that traded fewer times in training

# ---------------------------------------------------------------
# Lighter public API (no key needed for any of this)
# ---------------------------------------------------------------
LIGHTER_URL = "https://mainnet.zklighter.elliot.ai"
PAPER_POLL_SECONDS = 60   # how often the paper trader looks at the market

# ---------------------------------------------------------------
# Paper trading (fake money, real live Lighter prices)
# ---------------------------------------------------------------
RETUNE_EVERY_DAYS = 30      # paper trader re-tests everything this often
MIN_SHADOW_DAYS = 14        # a challenger must shadow-trade this long before promotion
APP_PORT = 8050             # dashboard address: http://127.0.0.1:8050

# ---------------------------------------------------------------
# Where the bot keeps its files (Doom Bot 1.5, for the cloud)
#   On your laptop nothing changes: results/ and data/ sit next to the code.
#   On a cloud server, set DOOM_DATA_DIR to a folder that survives updates
#   (for example /data). Then a new version can replace the code without
#   touching the paper-trading history.
# ---------------------------------------------------------------
CODE_DIR = os.path.dirname(os.path.abspath(__file__))
# 2.0: old scripts moved to archive/. This line lets the files that still use them
# find them there. (Files in the main folder win if both exist.)
ARCHIVE_DIR = os.path.join(CODE_DIR, "archive")
if ARCHIVE_DIR not in sys.path:
    sys.path.append(ARCHIVE_DIR)
HOME_DIR = os.environ.get("DOOM_DATA_DIR") or CODE_DIR
RESULTS_DIR = os.path.join(HOME_DIR, "results")
DATA_DIR = os.path.join(HOME_DIR, "data")
PAPER_STRATEGY = "auto"     # "auto" = the strategy run_all.py marked as CANDIDATE.
                            # The paper trader refuses to start without one,
                            # unless you run: python paper_trader.py --force
MAX_DAILY_LOSS_PCT = 5.0       # if paper equity falls this much in one day,
                               # close the position and pause until tomorrow (UTC)

# ---------------------------------------------------------------
# Fund guard (Doom Bot 1.4). Rules that protect the account. All values were
# fixed BEFORE testing; every 1.4 idea is tested with the guard on and off.
# ---------------------------------------------------------------
GUARD_DAILY_LOSS_PCT = 3.0     # (1) down 3 % today (UTC): no new trades until tomorrow
GUARD_LOSS_STREAK = 4          # (2) after 4 losing trades in a row ...
GUARD_PAUSE_HOURS = 24         #     ... no new trades for 24 hours
GUARD_THROTTLE_DD_PCT = 15.0   # (3) more than 15 % below the peak: half the usual size
GUARD_RESTORE_DD_PCT = 7.5     #     back within 7.5 % of the peak: normal size again
GUARD_LIQ_BUFFER = 3.0         # (4) liquidation must be at least 3x farther away than the stop
GUARD_FUNDING_MINUTES = 15     # (5) no new trade in the 15 min before a funding payment we would pay
GUARD_NEWS = True              # (6) no position around big US news (FOMC, US jobs report; add CPI in data/events.csv)
# live / paper only (order book data, not in the candle history):
GUARD_SPREAD_MULT = 3.0        # (7) skip an entry if the spread is over 3x its usual (median) size
GUARD_STALE_SECONDS = 120      # (8) no fresh price for 2 minutes: close the paper position and stop
REVIEW_MAX_LEVERAGE = 3.0      # the "24h review": a trade kept past one day is cut to at most 3x

# ---------------------------------------------------------------
# Optional keys (Doom Bot 1.7)
#   Keys are NEVER written in this file or in chat. Put them in a file
#   named .env next to this file (copy .env.example to .env and fill it).
#   The bot reads them only from there or from the system environment,
#   never prints them and never puts them in a URL or a log.
#   With no keys, everything still runs: the agents work rule-based and
#   the tradingdigits heatmap feed is skipped.
# ---------------------------------------------------------------
ENV_FILE = os.path.join(CODE_DIR, ".env")


def _read_env_file(path=ENV_FILE):
    """Read KEY=value lines from .env (blank lines and # comments skipped)."""
    values = {}
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                values[name.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def env(name, default=""):
    """A setting from the system environment, or from .env. Never printed."""
    value = os.environ.get(name)
    if value:
        return value
    return _read_env_file().get(name, default) or default


def has_key(name):
    """True if a key is set. Use this in messages, never the key itself."""
    return bool(env(name))


CLAUDE_MODEL_DEFAULT = ""   # only for the archived agents: set CLAUDE_MODEL=... in .env
AGENT_LLM_HOURS_DEFAULT = 4                # how often News/World ask Claude
