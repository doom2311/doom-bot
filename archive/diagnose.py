"""
diagnose.py  -  checks the downloaded price file for problems.

    python diagnose.py
    python diagnose.py data\\binance_BTCUSDT_1h.csv

Prints: date range, first/last/min/max price, bad rows, big jumps,
funding totals per year, and buy-and-hold split into
"price profit" vs "funding paid", so we can see why a result looks odd.
"""
import os
import sys

import numpy as np
import pandas as pd

import config
import data
from backtester import backtest
from strategies import buy_and_hold
from walkforward import windows

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    data.DATA_DIR, f"binance_{config.BINANCE_SYMBOL}_{config.TIMEFRAME}.csv")
raw = pd.read_csv(path)
df = data.load(path)

print("=== 1. The file ===")
print("rows:", len(raw))
print("first time:", df["time"].iloc[0], " last time:", df["time"].iloc[-1])
print("times in the future (bad unit?):", int((df["time"] > pd.Timestamp.now(tz="UTC")).sum()))
print("duplicate times:", int(df["time"].duplicated().sum()))
gaps = df["time"].diff().dt.total_seconds().div(3600)
print("missing-hour gaps bigger than 3 hours:", int((gaps > 3).sum()))

print("\n=== 2. Prices ===")
print(f"first close: {df['close'].iloc[0]:,.2f}   last close: {df['close'].iloc[-1]:,.2f}")
print(f"min close:   {df['close'].min():,.2f}   max close:  {df['close'].max():,.2f}")
bad = (df[["open", "high", "low", "close"]] <= 0).any(axis=1) | df[["open", "high", "low", "close"]].isna().any(axis=1)
print("rows with zero, negative or missing price:", int(bad.sum()))
jump = df["close"].pct_change().abs()
print(f"biggest 1-hour move: {jump.max() * 100:.1f} % at {df['time'].iloc[int(jump.idxmax())]}")
print("1-hour moves bigger than 20 %:", int((jump > 0.20).sum()))
low_bad = (df["low"] < df["close"] * 0.5).sum()
print("candles whose low is under half the close (bad wick):", int(low_bad))

print("\n=== 3. Funding ===")
f = df["funding_rate"]
print("funding payments:", int((f != 0).sum()), " largest:", f.max(), " smallest:", f.min())
yearly = df.groupby(df["time"].dt.year)["funding_rate"].sum() * 100
print("funding a long paid per year, % of position:")
print(yearly.round(1).to_string())

print("\n=== 4. Buy and hold over the backtest's test period ===")
w = windows(df)
part = df.iloc[w[0][1]:w[-1][2]].reset_index(drop=True)
with_f = backtest(part, buy_and_hold(part))
no_f = backtest(part.assign(funding_rate=0.0), buy_and_hold(part))
print(f"period: {part['time'].iloc[0].date()} to {part['time'].iloc[-1].date()}")
print(f"price: {part['close'].iloc[0]:,.0f} -> {part['close'].iloc[-1]:,.0f} "
      f"({(part['close'].iloc[-1] / part['close'].iloc[0] - 1) * 100:+.1f} %)")
print("buy and hold WITHOUT funding:", no_f["stats"]["net_return_pct"], "%")
print("buy and hold WITH funding:   ", with_f["stats"]["net_return_pct"], "%")
eq = with_f["equity"]
if (eq <= 0).any():
    print("account hit zero on:", eq[eq <= 0].index[0])
print("lowest account value:", round(eq.min(), 2), "on", eq.idxmin())
