// Doom Bot dashboard. Plain JavaScript, no build step.
// Live price: Lighter websocket -> Binance websocket -> asking our own server.
"use strict";

const $ = (id) => document.getElementById(id);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v, d = 2) => (v === null || v === undefined || v === "" || isNaN(v)) ? "--"
  : Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
const RES = { "1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400 };
// charts show UTC; shift so the axis shows your own clock
const TZ = -new Date().getTimezoneOffset() * 60;

let status = null;
let res = "1m";
let lastPrice = null;
let priceTime = 0;
let pendingPrice = null;

// ------------------------------------------------------------------ charts
const chartOpts = (h) => ({
  height: h, layout: { background: { color: "#161b22" }, textColor: "#8b949e" },
  grid: { vertLines: { color: "#21262d" }, horzLines: { color: "#21262d" } },
  timeScale: { timeVisible: true, secondsVisible: false, borderColor: "#30363d" },
  rightPriceScale: { borderColor: "#30363d" }, crosshair: { mode: 0 },
});
const chart = LightweightCharts.createChart($("chart"), chartOpts($("chart").clientHeight));
const candleSeries = chart.addCandlestickSeries();
const eqChart = LightweightCharts.createChart($("equity"), chartOpts($("equity").clientHeight));
const eqSeries = eqChart.addAreaSeries({ lineColor: "#d29922", topColor: "rgba(210,153,34,.3)",
                                         bottomColor: "rgba(210,153,34,0)", lineWidth: 2 });
// forward test: % return since start, portfolio vs simply holding the 3 coins
const FWD_LINES = [
  ["portfolio", "Doom Bot portfolio", "#d29922", 3, 0],
  ["basket", "Hold the 3 coins", "#e6edf3", 2, 2],
  ["BTC", "BTC slice", "#f7931a", 1, 0],
  ["ETH", "ETH slice", "#8c8cff", 1, 0],
  ["SOL", "SOL slice", "#26a69a", 1, 0]];
// two forward tests (1.2 and 1.5), each with its own card: element ids "fwd..." and "f15..."
function makeFwd(p, statusKey) {
  const chart = LightweightCharts.createChart($(p + "chart"), {
    ...chartOpts($(p + "chart").clientHeight),
    localization: { priceFormatter: (v) => v.toFixed(2) + "%" } });
  const series = {};
  for (const [key, , color, width, dash] of FWD_LINES)
    series[key] = chart.addLineSeries({ color, lineWidth: width, lineStyle: dash,
                                        priceLineVisible: false, lastValueVisible: key === "portfolio" || key === "basket" });
  $(p + "legend").innerHTML = FWD_LINES.map(([, label, color]) =>
    `<span><i style="background:${color}"></i>${label}</span>`).join("");
  return { p, statusKey, chart, series, key: "" };
}
const FWDS = [makeFwd("fwd", "forward"), makeFwd("f15", "forward15")];
new ResizeObserver(() => {
  chart.applyOptions({ width: $("chart").clientWidth });
  eqChart.applyOptions({ width: $("equity").clientWidth });
  for (const F of FWDS) F.chart.applyOptions({ width: $(F.p + "chart").clientWidth });
}).observe(document.body);

let lastBar = null;

async function loadCandles() {
  const want = res;
  try {
    const r = await fetch(`/api/candles?res=${want}&count=400`);
    const d = await r.json();
    if (want !== res) return;                 // user switched while loading
    if (!r.ok) throw new Error(d.error);
    const bars = d.candles.map((c) => ({ ...c, time: c.time + TZ }));
    candleSeries.setData(bars);
    lastBar = bars.length ? { ...bars[bars.length - 1] } : null;
    $("chartsrc").textContent = `· candles from ${d.source}`;
    drawMarkers();
  } catch (e) {
    $("chartsrc").textContent = "· could not load candles: " + e.message;
  }
}

// one live price tick -> update the last candle (or start a new one)
function tick(p) {
  if (!isFinite(p) || p <= 0) return;
  pendingPrice = p;
  priceTime = Date.now();
}
// draw at most 4 times a second, so fast streams don't make the page lag
setInterval(() => {
  if (pendingPrice === null) return;
  const p = pendingPrice;
  pendingPrice = null;
  const prev = lastPrice;
  lastPrice = p;
  $("price").textContent = num(p, 1);
  if (prev) $("price").className = p >= prev ? "up" : "down";
  const step = RES[res];
  const t = Math.floor(Date.now() / 1000 / step) * step + TZ;
  if (!lastBar || t > lastBar.time) {
    lastBar = { time: t, open: p, high: p, low: p, close: p };
  } else if (t === lastBar.time) {
    lastBar.high = Math.max(lastBar.high, p);
    lastBar.low = Math.min(lastBar.low, p);
    lastBar.close = p;
  } else return;
  candleSeries.update(lastBar);
  renderPosition();                            // live unrealized PnL
}, 250);

// ------------------------------------------------------------------ live feed
let ws = null, feedName = "", feedTimer = null, pollTimer = null;

function setFeed(name, state) {
  feedName = name;
  $("feed").textContent = name;
  $("dot").className = "dot " + state;
}

function closeFeed() {
  clearTimeout(feedTimer);
  clearInterval(pollTimer);
  pollTimer = null;
  if (ws) { ws.onclose = null; ws.onerror = null; try { ws.close(); } catch (e) {} ws = null; }
}

function connectLighter() {
  closeFeed();
  const id = status && status.market_id;
  if (id === null || id === undefined) return connectBinance();
  setFeed("Lighter: connecting...", "slow");
  let got = false;
  ws = new WebSocket("wss://mainnet.zklighter.elliot.ai/stream");
  ws.onopen = () => ws.send(JSON.stringify({ type: "subscribe", channel: `market_stats/${id}` }));
  ws.onmessage = (ev) => {
    let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
    if (m.type === "ping") { ws.send(JSON.stringify({ type: "pong" })); return; }
    const s = m.market_stats;
    if (!s) return;
    const p = parseFloat(s.last_trade_price || s.mark_price || s.mid_price);
    if (p > 0) { got = true; setFeed("live · Lighter", "live"); tick(p); }
  };
  ws.onerror = ws.onclose = () => { if (!got) connectBinance(); else retry(connectLighter); };
  feedTimer = setTimeout(() => { if (!got) connectBinance(); }, 8000);
}

function connectBinance() {
  closeFeed();
  setFeed("Binance: connecting...", "slow");
  let got = false;
  const sym = ((status && status.binance_symbol) || "BTCUSDT").toLowerCase();
  ws = new WebSocket(`wss://fstream.binance.com/ws/${sym}@aggTrade`);
  ws.onmessage = (ev) => {
    let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
    const p = parseFloat(m.p);
    if (p > 0) { got = true; setFeed("live · Binance (backup)", "live"); tick(p); }
  };
  ws.onerror = ws.onclose = () => { if (!got) connectPolling(); else retry(connectLighter); };
  feedTimer = setTimeout(() => { if (!got) connectPolling(); }, 8000);
}

function connectPolling() {
  closeFeed();
  setFeed("every 3 s · server", "slow");
  const once = async () => {
    try {
      const d = await (await fetch("/api/price")).json();
      if (d.price) { tick(d.price); setFeed(`every 3 s · ${d.source} via app`, "slow"); }
    } catch (e) { setFeed("no price: check internet", "off"); }
  };
  once();
  pollTimer = setInterval(once, 3000);
  feedTimer = setTimeout(connectLighter, 120000);   // try live streams again in 2 min
}

let retries = 0;
function retry(fn) {
  closeFeed();
  setFeed("reconnecting...", "slow");
  retries += 1;
  feedTimer = setTimeout(fn, Math.min(30000, 1000 * 2 ** Math.min(retries, 5)));
}

// a stream that goes quiet is treated as broken
setInterval(() => {
  if (feedName.startsWith("live") && Date.now() - priceTime > 30000) retry(connectLighter);
  if (feedName.startsWith("live")) retries = 0;
}, 5000);

// ------------------------------------------------------------------ status
const lastHtml = {};
function setHtml(id, html) {               // only touch the page when something changed
  if (lastHtml[id] !== html) { $(id).innerHTML = html; lastHtml[id] = html; }
}

async function loadStatus() {
  try {
    const r = await fetch("/api/status");
    status = await r.json();
    render();
  } catch (e) {
    showMsg("The app isn't answering. Is the black window with app.py still open?", false);
  }
}

function render() {
  const s = status;
  $("botname").textContent = s.bot;
  document.title = s.bot;
  $("sym").textContent = s.symbol;
  const running = s.running, busy = s.job.running;
  $("btn-start").disabled = running || busy;
  $("btn-stop").disabled = !running;
  $("btn-test").disabled = running || busy;
  $("btn-learn").disabled = busy;
  let stateText = "stopped";
  const forward = running && s.mode === "forward";
  $("mode").disabled = running;
  if (running && s.mode) $("mode").value = s.mode;
  if (forward) {
    stateText = "running · 3-coin forward test (BTC, ETH, SOL) · UNPROVEN, paper money only"
      + " · doom_mix_news · risk 1% per trade per coin, cap 5x · rules frozen";
  } else if (running && s.plan) {
    const z = s.plan.sizing || {}, t = s.plan.tested;
    const size = z.sizing === "risk" ? `risk ${z.risk_pct}% per trade, cap ${z.max_leverage}x`
      : z.sizing === "vol" ? `volatility target ${z.vol_target_pct}%, cap ${z.max_leverage}x`
      : `fixed ${z.max_leverage}x`;
    stateText = `running · ${s.plan.strategy}${s.plan.forced ? " · UNPROVEN, paper money only" : ""} · ${size}`
      + (t ? ` · tested at this size: ${t.net_return_pct}% return, ${t.max_drawdown_pct}% max drawdown, Sharpe ${t.sharpe}` : "");
  }
  $("state").textContent = stateText;
  $("state").className = "pill" + (running ? (forward || (s.plan && s.plan.forced) ? " warnpill" : " on") : "");
  const j = s.job;
  $("job").textContent = j.name ? `${j.name}: ${j.running ? "running since " + j.started
    : (j.ok ? "done " : "failed ") + j.finished + " · " + j.message}` : "";

  renderForward();
  renderAccount();
  renderPosition();
  renderEquity();
  renderTest();
  renderLearning();
  renderSettings();
  renderTrades();
  const log = s.log.join("\n");
  if (lastHtml.log !== log) {
    const box = $("log");
    const atEnd = box.scrollTop + box.clientHeight >= box.scrollHeight - 5;
    box.textContent = log; lastHtml.log = log;
    if (atEnd) box.scrollTop = box.scrollHeight;
  }
}

function equityNow() {
  const p = status && status.position;
  if (!p) return null;
  const px = lastPrice || p.last_price;
  return p.cash + (p.side ? p.side * p.units * (px - p.entry_price) : 0);
}

function renderAccount() {
  const p = status.position;
  if (!p) return setHtml("account", '<div class="muted">No paper account yet.</div>');
  const eq = equityNow();
  const ret = (eq / p.start_equity - 1) * 100;
  const wr = p.trades ? (p.wins / p.trades * 100) : null;
  setHtml("account", [
    ["Equity", `$${num(eq)}`], ["Return", `<span class="${ret >= 0 ? "up" : "down"}">${num(ret)}%</span>`],
    ["Trades", p.trades], ["Win rate", wr === null ? "--" : num(wr, 0) + "%"],
    ["Strategy", esc(p.strategy || "none")],
    ["Status", esc(p.halted ? "paused: " + p.halted : p.paused_until_day ? "daily loss limit, paused" : "ok")],
  ].map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join(""));
}

function renderPosition() {
  if (!status) return;
  const p = status.position;
  if (!p || !p.side) return setHtml("position", '<div class="muted">No open position.</div>');
  const px = lastPrice || p.last_price;
  const pnl = p.side * p.units * (px - p.entry_price);
  setHtml("position", [
    ["Side", p.side === 1 ? '<span class="up">LONG</span>' : '<span class="down">SHORT</span>'],
    ["Leverage", num(p.leverage) + "x"], ["Size", num(p.units, 5) + " BTC"],
    ["Entry", num(p.entry_price, 1)], ["Stop", num(p.stop, 1)], ["Take profit", num(p.tp, 1)],
    ["Unrealized PnL", `<span class="${pnl >= 0 ? "up" : "down"}">$${num(pnl)}</span>`],
    ["Funding paid", "$" + num(p.funding)],
  ].map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join(""));
}

let eqKey = "";
function renderEquity() {
  const e = status.equity;
  $("equity-empty").style.display = e.length ? "none" : "block";
  const key = e.length + ":" + (e.length ? e[e.length - 1].time : 0);
  if (key === eqKey) return;
  eqKey = key;
  const seen = new Set();
  eqSeries.setData(e.map((r) => ({ time: r.time + TZ, value: r.value }))
    .filter((r) => !seen.has(r.time) && seen.add(r.time)));
}

function renderTest() {
  const t = status.test;
  setHtml("verdict", t.message ? esc(t.message)
    : "No test yet. Press <b>Run full test</b> (or run <code>python run_all.py</code>).");
  $("tested").textContent = t.tested_at ? `· ${t.tested_at} · ${t.data}` : "";
  const rows = t.table.map((r) => `<tr><td>${esc(r.strategy)}</td>
    <td class="${r.verdict === "EDGE" ? "edge" : "noedge"}">${esc(r.verdict)}</td>
    <td>${num(r.sharpe)}</td><td>${num(r.return_pct, 1)}%</td><td>${num(r.max_dd_pct, 1)}%</td>
    <td>${r.trades}</td><td>${num(r.win_pct, 0)}%</td>
    <td class="muted">${esc(r.failed.map((f) => f.replaceAll("_", " ")).join(", "))}</td></tr>`).join("");
  setHtml("strategies", t.table.length ? `<tr><th>strategy</th><th>verdict</th><th>Sharpe</th>
    <th>return</th><th>max drop</th><th>trades</th><th>win</th><th>checks failed</th></tr>${rows}` : "");
  const m = t.mix;
  if (m && m.components) {
    const parts = Object.entries(m.components).map(([n, c]) =>
      `<tr><td>${esc(n)}</td><td><span class="bar" style="width:${Math.round(c.avg_weight * 120)}px"></span>
       ${num(c.avg_weight * 100, 0)}%</td><td>${num(c.windows_with_vote_pct, 0)}%</td></tr>`).join("");
    setHtml("mix", `<h2 style="margin-top:12px">Doom mix: what each part earned</h2>
      <div class="tablewrap"><table><tr><th>part</th><th>average weight</th><th>windows it got a say</th></tr>
      ${parts}</table></div>`);
  } else setHtml("mix", "");
  const rs = t.research;
  if (rs && rs.variants) {
    const rrows = rs.variants.map((r) => `<tr><td>${esc(r.variant)}</td>
      <td class="${r.verdict === "EDGE" ? "edge" : "noedge"}">${esc(r.verdict || "")}${r.eth ? " · ETH " + esc(r.eth) : ""}</td>
      <td>${num(r.sharpe)}</td><td>${num(r.net_return_pct, 1)}%</td><td>${num(r.max_drawdown_pct, 1)}%</td>
      <td>${num(r.double_cost_return_pct, 1)}%</td><td>${esc(r.windows_profitable)}</td></tr>`).join("");
    setHtml("research", `<h2 style="margin-top:12px">Research: the same rules on several markets (${esc(rs.tested_at)})</h2>
      <div class="tablewrap"><table><tr><th>variant</th><th>verdict</th><th>Sharpe</th><th>return</th>
      <th>max drop</th><th>at 2x cost</th><th>windows up</th></tr>${rrows}</table></div>
      <p class="muted">${esc(rs.message)}</p>${monthTable(rs.monthly)}${scalpTable(t.scalp)}`);
  } else setHtml("research", scalpTable(t.scalp));
}

function renderLearning() {
  const l = status.learning;
  const c = l.champion, ch = l.challenger;
  setHtml("champ", `<div><span class="muted">Champion:</span> <b>${esc(c ? c.strategy : "none yet")}</b>
    ${c ? `<span class="muted">since ${esc(c.since)}</span>` : ""}</div>
    <div><span class="muted">Challenger:</span> <b>${esc(ch ? ch.strategy : "none")}</b>
    ${ch ? `<span class="muted">shadow trading since ${esc(ch.since)}</span>` : ""}</div>
    <div class="muted small">Last learning run: ${esc(l.last_run || "never")}</div>`);
  setHtml("learnlog", l.log.map((e) =>
    `<li><span class="muted">${esc(e.date)}</span> ${esc(e.decision)}</li>`).join("")
    || '<li class="muted">Nothing learned yet. It runs once a day while paper trading.</li>');
}

let settingsFilled = false;
function renderSettings() {
  if (settingsFilled) return;               // don't overwrite while you type
  const f = $("settings");
  for (const [k, v] of Object.entries(status.sizing)) if (f.elements[k]) f.elements[k].value = v;
  for (const [k, [lo, hi]] of Object.entries(status.limits)) {
    if (f.elements[k]) { f.elements[k].min = lo; f.elements[k].max = hi; }
  }
  settingsFilled = true;
}

const pct = (v) => v === null || v === undefined ? "--"
  : `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "+" : ""}${num(v)}%</span>`;
function renderForward() {
  for (const F of FWDS) renderOneForward(F);
}

function renderOneForward(F) {
  const p = F.p, f = status[F.statusKey];
  $(p + "empty").style.display = f ? "none" : "block";
  $(p + "chart").style.display = f ? "block" : "none";
  $(p + "legend").style.display = f ? "flex" : "none";
  if (!f) {
    setHtml(p + "sum", ""); setHtml(p + "coins", ""); setHtml(p + "trades", ""); setHtml(p + "since", "");
    return;
  }
  const m = f.summary;
  setHtml(p + "since", `· started ${esc(new Date(m.started).toLocaleString())} · ${num(m.days, 1)} of ${m.days_needed} days`);
  const ahead = m.portfolio_pct !== null && m.basket_pct !== null ? m.portfolio_pct - m.basket_pct : null;
  setHtml(p + "sum", [
    ["Doom Bot portfolio", pct(m.portfolio_pct)], ["Hold the 3 coins", pct(m.basket_pct)],
    ["Bot minus hold", pct(ahead)], ["Trades", `${m.trades}${m.win_pct !== null ? ` · ${num(m.win_pct, 0)}% won` : ""}`],
    ["Sharpe (bot / hold)", m.sharpe === null ? "after 7 days" : `${num(m.sharpe)} / ${num(m.basket_sharpe)}`],
    ["Max drawdown (bot / hold)", m.max_dd_pct === null ? "after 7 days" : `${num(m.max_dd_pct)}% / ${num(m.basket_max_dd_pct)}%`],
    ["Start money", `$${num(m.start_equity, 0)} (one third per coin)`],
    ["Status", "UNPROVEN · fake money" + (m.booked_trades ? ` · ${m.booked_trades} booked at 2R` : "")],
  ].map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join(""));

  const last = Object.values(f.series).map((v) => v.length ? v[v.length - 1].time : 0).join(",");
  const key = (f.series.portfolio || []).length + ":" + last;
  if (key !== F.key) {
    F.key = key;
    for (const [k] of FWD_LINES) {
      const seen = new Set();
      F.series[k].setData((f.series[k] || []).map((r) => ({ time: r.time + TZ, value: r.value }))
        .filter((r) => !seen.has(r.time) && seen.add(r.time)));
    }
  }

  setHtml(p + "coins", `<tr><th>coin</th><th>position</th><th>leverage</th><th>entry</th><th>stop</th>
    <th>return</th><th>trades</th><th>settings (frozen)</th><th>note</th></tr>` + f.coins.map((c) => `<tr>
    <td><b>${esc(c.coin)}</b></td>
    <td>${c.side === 1 ? '<span class="up">LONG</span>' : c.side === -1 ? '<span class="down">SHORT</span>' : '<span class="muted">flat</span>'}</td>
    <td>${c.side ? num(c.leverage) + "x" : "--"}</td><td>${c.side ? num(c.entry_price, 2) : "--"}</td>
    <td>${c.side && c.stop ? num(c.stop, 2) : "--"}</td><td>${pct(c.return_pct)}</td>
    <td>${c.trades}${c.trades ? ` (${c.wins} won)` : ""}</td>
    <td class="muted">${esc(c.settings ? Object.entries(c.settings).map(([k, v]) => k + "=" + v).join(", ") : "none")}${c.picked_at ? " · picked " + esc(c.picked_at) : ""}</td>
    <td class="muted">${esc(c.halted || (c.paused_until_day ? "daily loss limit, paused" : ""))}</td></tr>`).join(""));

  setHtml(p + "trades", f.trades.length ? `<tr><th>closed</th><th>coin</th><th>side</th><th>lev</th><th>entry</th>
    <th>exit</th><th>PnL</th><th>funding</th><th>why</th></tr>` + f.trades.map((r) => `<tr>
    <td>${esc(new Date(r.exit_time).toLocaleString())}</td><td>${esc(r.coin)}</td><td>${esc(r.side)}</td>
    <td>${esc(r.leverage)}x</td><td>${num(r.entry_price, 2)}</td><td>${num(r.exit_price, 2)}</td>
    <td class="${r.pnl >= 0 ? "up" : "down"}">$${num(r.pnl)}</td><td>$${num(r.funding)}</td>
    <td>${esc(String(r.reason).replaceAll("_", " "))}${Number(r.booked_fraction) > 0 ? ` · ${num(r.booked_fraction * 100, 0)}% booked at 2R` : ""}</td></tr>`).join("")
    : '<tr><td class="muted">No forward-test trades yet. The rules trade on closed 1h candles, so the first one can take hours or days.</td></tr>');
}

function scalpTable(sc) {
  if (!sc || !sc.rows) return "";
  const rows = sc.rows.map((r) => `<tr><td>${esc(r.rule)}</td><td>${esc(r.coin)}</td>
    <td class="${r.verdict === "EDGE" ? "edge" : "noedge"}">${esc(r.verdict)}</td><td>${num(r.sharpe)}</td>
    <td>${num(r.return_pct, 1)}%</td><td>${num(r.max_dd_pct, 1)}%</td><td>${num(r.double_cost_return_pct, 1)}%</td>
    <td>${esc(r.windows_profitable)}</td><td>${num(r.trades_per_day, 1)}</td><td>${num(r.avg_trade_bps, 1)}</td></tr>`).join("");
  return `<h2 class="sub">Research 1.3: fast limit-order trades, 1-minute candles (${esc(sc.tested_at)})</h2>
    <div class="tablewrap"><table><tr><th>rule</th><th>coin</th><th>verdict</th><th>Sharpe</th><th>return</th>
    <th>max drop</th><th>at 2x cost</th><th>windows up</th><th>trades/day</th><th>account bps/trade</th></tr>${rows}</table></div>
    <p class="muted">${esc(sc.message)}</p>${monthTable(sc.monthly)}`;
}

function monthTable(rows) {
  if (!rows || !rows.length) return "";
  return `<h2 class="sub">Month by month (history, out of sample)</h2>
    <div class="tablewrap"><table><tr><th>setup</th><th>months</th><th>best</th><th>worst</th>
    <th>median</th><th>months up</th><th>+100% months</th></tr>` + rows.map((m) => `<tr>
    <td>${esc(m.setup)}</td><td>${m.months}</td><td>${pct(m.best_pct)}</td><td>${pct(m.worst_pct)}</td>
    <td>${pct(m.median_pct)}</td><td>${num(m.profitable_pct, 0)}%</td><td>${m.months_100_plus}</td></tr>`).join("")
    + "</table></div>";
}

function renderTrades() {
  const t = status.trades;
  setHtml("trades", t.length ? `<tr><th>closed</th><th>side</th><th>lev</th><th>entry</th><th>exit</th>
    <th>PnL</th><th>funding</th><th>why</th><th>strategy</th></tr>` + t.map((r) => `<tr>
    <td>${esc(new Date(r.exit_time).toLocaleString())}</td><td>${esc(r.side)}</td><td>${esc(r.leverage)}x</td>
    <td>${num(r.entry_price, 1)}</td><td>${num(r.exit_price, 1)}</td>
    <td class="${r.pnl >= 0 ? "up" : "down"}">$${num(r.pnl)}</td><td>$${num(r.funding)}</td>
    <td>${esc(String(r.reason).replaceAll("_", " "))}</td><td class="muted">${esc(r.strategy)}</td></tr>`).join("")
    : '<tr><td class="muted">No paper trades yet.</td></tr>');
  drawMarkers();
}

let markerKey = "";
function drawMarkers() {
  if (!status) return;
  const step = RES[res];
  const key = res + status.trades.length;
  if (key === markerKey) return;
  markerKey = key;
  const marks = [];
  for (const r of status.trades.slice(0, 30)) {
    const t = (iso) => Math.floor(new Date(iso).getTime() / 1000 / step) * step + TZ;
    const long = r.side === "long";
    if (r.entry_time) marks.push({ time: t(r.entry_time), position: long ? "belowBar" : "aboveBar",
      color: long ? "#26a69a" : "#ef5350", shape: long ? "arrowUp" : "arrowDown", text: long ? "L" : "S" });
    marks.push({ time: t(r.exit_time), position: "aboveBar", color: "#8b949e", shape: "circle",
      text: (r.pnl >= 0 ? "+" : "") + num(r.pnl, 0) });
  }
  marks.sort((a, b) => a.time - b.time);
  try { candleSeries.setMarkers(marks); } catch (e) {}
}

// ------------------------------------------------------------------ buttons
function showMsg(text, ok) {
  $("msg").textContent = text;
  $("msg").className = "msg " + (ok ? "ok" : "err");
}

async function post(path, body = {}) {
  const r = await fetch(path, { method: "POST", body: JSON.stringify(body),
    headers: { "Content-Type": "application/json", "X-Doom-Bot": "1" } });
  return r.json();
}

async function press(btn, path, body, confirmText) {
  if (confirmText && !confirm(confirmText)) return;
  btn.disabled = true;
  const old = btn.textContent;
  btn.textContent = "working...";
  try {
    const d = await post(path, body);
    showMsg(d.message, d.ok);
  } catch (e) {
    showMsg("The app isn't answering: " + e.message, false);
  }
  btn.textContent = old;
  await loadStatus();
}

$("btn-start").onclick = () => press($("btn-start"), "/api/start", { mode: $("mode").value });
$("btn-stop").onclick = () => press($("btn-stop"), "/api/stop");
$("btn-test").onclick = () => press($("btn-test"), "/api/run_tests", {},
  "Run the full test now? It downloads new data and tests every strategy (can take 10+ minutes).");
$("btn-learn").onclick = () => press($("btn-learn"), "/api/learn");

$("settings").onsubmit = async (ev) => {
  ev.preventDefault();
  const f = ev.target, body = {};
  for (const el of f.elements) if (el.name) body[el.name] = el.value;
  const d = await post("/api/settings", body);
  $("setmsg").textContent = d.message;
  $("setmsg").className = d.ok ? "up" : "down";
  settingsFilled = false;
  loadStatus();
};

for (const b of document.querySelectorAll("#res button")) {
  b.onclick = () => {
    document.querySelectorAll("#res button").forEach((x) => x.classList.remove("on"));
    b.classList.add("on");
    res = b.dataset.res;
    markerKey = "";
    loadCandles();
  };
}

async function loadRegime() {
  try {
    const d = await (await fetch("/api/regime")).json();
    $("regime").textContent = "regime: " + (d.text || d.error || "unknown");
  } catch (e) {}
}

// ------------------------------------------------------------------ live stream (1.8)
// One open connection: the app pushes the bot's state the moment it changes,
// so the page doesn't have to keep asking. If it drops, the browser reconnects
// by itself and the 4-second polling above fills the gap.
window.doomStream = null;
function streamOpen() {
  return window.doomStream && window.doomStream.readyState === EventSource.OPEN;
}
function openStream() {
  if (!window.EventSource) return;               // very old browser: polling only
  const es = new EventSource("/api/stream");
  window.doomStream = es;
  es.addEventListener("status", (e) => {
    try { status = JSON.parse(e.data); render(); } catch (err) {}
  });
  es.addEventListener("speed", (e) => {
    try { renderSpeed(JSON.parse(e.data)); } catch (err) {}
  });
  es.onopen = () => { const el = $("live"); if (el) el.textContent = "live"; };
  es.onerror = () => { const el = $("live"); if (el) el.textContent = "reconnecting..."; };
}
function renderSpeed(d) {
  const el = $("speed");
  if (!el || !d) return;
  const keep = ["/api/status", "/api/candles", "/api/tests", "stream tick"];
  const parts = Object.entries(d).filter(([k]) => keep.includes(k)).map(([k, v]) => `${k} ${v.median_ms} ms`);
  el.textContent = "app speed (median): " + (parts.join(" · ") || "--");
}

// ------------------------------------------------------------------ start
(async () => {
  await loadStatus();
  await loadCandles();
  connectLighter();
  loadRegime();
  openStream();
  // fallback: only ask every 4 s while the live stream is down
  setInterval(() => { if (!streamOpen()) loadStatus(); }, 4000);
  setInterval(loadCandles, 60000);              // re-sync with the exchange's own candles
  setInterval(loadRegime, 600000);
})();
