# Plan: Doom Bot 2.0 on Ample (paper trading only)

**Status: plan only. Nothing has been created on Ample.** Every Ample step below
needs your yes at the time, so we do it together when you are awake.

Why bother: on the laptop the paper tests and the nightly re-test only run while
`python app.py` is open. On a small server they run 24/7, so the monthly report
covers the whole month instead of the hours the laptop was on.

**What never goes on the server:** an exchange key, a wallet, a seed phrase.
The server runs fake money only. Real money stays on your own machine, under
your own control, and only after you say yes (REAL_MONEY.md).

## The plan, step by step

1. **Pick the kind of server.** A plain Python 3.12 server (Ample's hands-on
   server with a supervised process), not a web app that sleeps. The paper tests
   must keep running when nobody opens the page, so the process has to stay
   awake (Ample's "keep awake" option). Ample tells us before building if this
   needs a paid plan; you decide that, not me.
2. **Check that Binance answers from that server.** One command on the new
   server that fetches a single small file from Binance's public archive. If
   Binance is blocked there, we stop and look for another region or host. This
   is the main risk: the bot needs Binance's public data for history and prices.
3. **Upload the code.** You download `doom-bot-2.0.zip` here and upload it
   through Ample's upload page (I give you the link it makes). It is unzipped
   into a code folder, for example `/srv/doom-bot/code`.
4. **Make a separate history folder** (`/srv/doom-bot/state`). It is
   `DOOM_DATA_DIR`. New versions replace only the code folder, so the paper
   tests keep their start dates and trades.
5. **Install** the packages in `requirements.txt` (pandas, numpy, requests,
   scikit-learn). Nothing optional.
6. **Set two settings:** `DOOM_DASHBOARD_PASSWORD` (you type it into Ample
   yourself; I never see it) and `DOOM_DATA_DIR=/srv/doom-bot/state`.
7. **Start `python service.py`** as the supervised process with a public HTTPS
   address. Without the password it refuses to start.
8. **Check it together:** open the address, enter the password, and look for
   the open positions, the paper accounts and "Every step worked" under the
   automatic re-test after the first night.

Optional, after it runs well: copy the laptop's `results\` folder up once, so the
server's paper tests carry on from the same start dates instead of new ones.
If we skip this, the server's paper tests start fresh on the day it goes up.

## Monthly updates

On the 1st the server writes the monthly report into the history folder. With
your yes I read it, build the next version, test it here, and after your yes
replace only the code folder and restart. If anything goes wrong, the old code
folder goes back the same way.

## What it costs and what can go wrong

- **Cost:** depends on your Ample plan; Ample shows any limit before anything
  is built, and you choose.
- **Binance blocked from the server:** step 2 checks this first.
- **Disk:** a few hundred MB of price history plus a few MB a month of results.
- **The server restarts:** the paper tests catch up on the missed hours by
  themselves.
