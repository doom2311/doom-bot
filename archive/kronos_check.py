"""
kronos_check.py  -  OPTIONAL. Does the Kronos AI forecaster make money for us?

Kronos (github.com/shiyu-coder/Kronos, MIT licence) is a transformer trained on
12 billion candles from 45 exchanges. It forecasts the next candles. This script
asks it, once a day, "where will BTC / ETH / SOL be in 24 hours?", trades the
answer (long if up, short if down), and scores it ONLY on the last 12 months
(the same holdout as research_1_8.py). Kronos was trained before that year, so
the test is fair: it never saw those prices.

It is optional because it needs extra installs (PyTorch is about 200 MB):
    1. In C:\\Users\\tanvi\\Downloads\\doom-bot-1.0.1  run:
           git clone https://github.com/shiyu-coder/Kronos
       (or download the repo zip from GitHub and unzip it there as "Kronos")
    2. pip install torch einops huggingface_hub safetensors tqdm
    3. python research_1_8.py   (once, so the coin history is downloaded)
    4. python kronos_check.py              (Kronos-small, about 1 hour on a laptop CPU)
       python kronos_check.py --mini       (Kronos-mini, much faster, weaker)
       python kronos_check.py --minutes 30 (stop after 30 minutes; run again to continue)

The model weights (about 100 MB) download from Hugging Face the first time.
Forecasts are saved in results/kronos_preds_<model>.csv, so a stopped run carries on.
Nothing here trades: it is a test on past data.
"""
import os
import sys
import time

import numpy as np
import pandas as pd

import config
import panel
import portfolio_lab as L

COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
CONTEXT = 360          # 360 four-hour candles = 60 days of history per forecast
AHEAD = 6              # 6 four-hour candles = the next 24 hours
SAMPLES = 4            # Kronos draws 4 possible futures and averages them


def load_kronos(mini):
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, "Kronos"), os.path.join(here, "..", "Kronos")):
        if os.path.exists(os.path.join(p, "model", "kronos.py")):
            sys.path.insert(0, p)
            break
    try:
        from model import Kronos, KronosTokenizer, KronosPredictor
    except Exception as e:
        print("Couldn't load Kronos. Clone it next to this folder and install torch (see the top of this file).")
        print(f"  ({type(e).__name__}: {e})")
        sys.exit(1)
    if mini:
        tok = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-2k")
        model = Kronos.from_pretrained("NeoQuasar/Kronos-mini")
        ctx = 2048
    else:
        tok = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-base")
        model = Kronos.from_pretrained("NeoQuasar/Kronos-small")
        ctx = 512
    return KronosPredictor(model, tok, device="cpu", max_context=ctx)


def four_hour(h, coin):
    df = pd.DataFrame({k: h[k][coin] for k in ("open", "high", "low", "close", "volume")}).dropna()
    return df.resample("4h").agg({"open": "first", "high": "max", "low": "min",
                                  "close": "last", "volume": "sum"}).dropna()


def main():
    mini = "--mini" in sys.argv
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 1e9
    name = "mini" if mini else "small"
    out = os.path.join(config.RESULTS_DIR, f"kronos_preds_{name}.csv")
    h = panel.load_hourly(COINS)
    bars = {c: four_hour(h, c) for c in COINS}
    end = min(b.index[-1] for b in bars.values()).floor("1D")
    start = end - pd.Timedelta(days=L.HOLDOUT_DAYS)
    days = pd.date_range(start, end - pd.Timedelta(days=1), freq="1D")

    done = pd.read_csv(out, parse_dates=["day"]) if os.path.exists(out) else pd.DataFrame(columns=["day", "coin", "pred"])
    have = set(zip(pd.to_datetime(done["day"], utc=True), done["coin"])) if len(done) else set()
    todo = [d for d in days if any((d, c) not in have for c in COINS)]
    print(f"Kronos-{name}: {len(days) - len(todo)} of {len(days)} days already forecast.")

    if todo:
        pred = load_kronos(mini)
        t0, rows = time.time(), []
        for i, d in enumerate(todo):
            xs, xts, yts = [], [], []
            for c in COINS:
                past = bars[c].loc[:d - pd.Timedelta(hours=4)].iloc[-CONTEXT:]   # candles that closed by midnight
                xs.append(past.reset_index(drop=True))
                xts.append(pd.Series(past.index.tz_localize(None)))
                yts.append(pd.Series(pd.date_range(d, periods=AHEAD, freq="4h").tz_localize(None)))
            res = pred.predict_batch(xs, xts, yts, pred_len=AHEAD, T=1.0, top_p=0.9,
                                     sample_count=SAMPLES, verbose=False)
            for c, x, r in zip(COINS, xs, res):
                rows.append({"day": d, "coin": c, "pred": float(r["close"].iloc[-1] / x["close"].iloc[-1] - 1)})
            if (i + 1) % 10 == 0 or i == len(todo) - 1:
                allp = pd.concat([done, pd.DataFrame(rows)])
                allp.to_csv(out, index=False)
                el = time.time() - t0
                print(f"  {i + 1}/{len(todo)} days, {el / 60:.1f} min, about {el / (i + 1) * (len(todo) - i - 1) / 60:.0f} min left")
            if time.time() - t0 > minutes * 60:
                pd.concat([done, pd.DataFrame(rows)]).to_csv(out, index=False)
                print("Time limit reached. Run the same command again to continue.")
                return
        done = pd.concat([done, pd.DataFrame(rows)])

    # ---- score it ----
    done["day"] = pd.to_datetime(done["day"], utc=True)
    P = panel.to_daily({k: v[COINS] for k, v in h.items()})
    preds = done.pivot_table(index="day", columns="coin", values="pred").reindex(columns=COINS)
    actual = P["ret"].reindex(preds.index)               # day d's move = the 24 h Kronos was asked about
    hit = (np.sign(preds) == np.sign(actual)).values.mean() * 100
    ic = preds.stack().corr(actual.stack(), method="spearman")
    # run() holds a weight during the NEXT row, so the forecast for day d is placed on row d-1
    w = np.sign(preds).shift(-1).reindex(P["ret"].index).fillna(0.0) / len(COINS)
    r = L.run(w, P)
    hold = r["pnl"].loc[preds.index[0]:]
    st = L.stats(hold, gross=r["gross"])
    # simple yardstick on the same days: yesterday's direction
    mom = np.sign(P["close"] / P["close"].shift(1) - 1) / len(COINS)
    st_m = L.stats(L.run(mom, P)["pnl"].loc[preds.index[0]:])
    print(f"\nKronos-{name} on the last 12 months (never seen in training), BTC/ETH/SOL, 24 h forecasts:")
    print(f"  direction right: {hit:.1f} %  (a coin flip is 50 %)")
    print(f"  rank correlation forecast vs actual: {ic:.3f}  (0 = no skill; 0.03+ is useful for a daily signal)")
    print(f"  trading it (long/short, 20 % volatility, Lighter-like costs): Sharpe {st['sharpe']}, "
          f"{st['total']} %, worst {st['max_dd']} %")
    print(f"  yardstick, 'tomorrow goes the way today went': Sharpe {st_m['sharpe']}, {st_m['total']} %")
    verdict = "worth adding to the mix" if st["sharpe"] > 0.8 and ic > 0.02 else "NO EDGE for us"
    print(f"  verdict: {verdict}")
    with open(os.path.join(config.RESULTS_DIR, f"kronos_{name}.md"), "w") as f:
        f.write(f"# Kronos-{name} check\n\nDirection right {hit:.1f} %, rank IC {ic:.3f}, "
                f"Sharpe {st['sharpe']}, total {st['total']} %, worst {st['max_dd']} %; "
                f"yardstick Sharpe {st_m['sharpe']}. Verdict: {verdict}.\n")


if __name__ == "__main__":
    main()
