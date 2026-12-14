// Doom Bot 2.0 dashboard. Plain JavaScript; the price chart uses TradingView Lightweight Charts (bundled).
// The server pushes one bundle of data every few seconds (/api/stream);
// if that connection fails, the page asks /api/live every 5 seconds instead.
"use strict";

const $ = (id) => document.getElementById(id);
let last = null;          // the newest bundle
let lastAt = 0;           // when it arrived (browser clock)
const prevPnl = {};       // for a short flash when a position's P&L moves

// ---------- small helpers ----------
// el("td", {class: "x"}, "text", child, ...) builds an element. Text is always set as
// text, never as HTML, so nothing from a file can inject code into the page.
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v; else n.setAttribute(k, v);
  }
  for (const k of kids) {
    if (k === null || k === undefined || k === false) continue;
    n.append(k instanceof Node ? k : String(k));
  }
  return n;
}
const isNum = (x) => typeof x === "number" && isFinite(x);
function money(x, sign) {
  if (!isNum(x)) return "–";
  const s = Math.abs(x).toLocaleString("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});
  return (x < 0 ? "−$" : (sign && x > 0 ? "+$" : "$")) + s;
}
function pct(x, digits = 1) {
  if (!isNum(x)) return "–";
  return (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(digits) + " %";
}
function price(x) {
  if (!isNum(x)) return "–";
  const d = x >= 1000 ? 1 : x >= 10 ? 2 : x >= 1 ? 3 : x >= 0.01 ? 5 : 7;
  return x.toLocaleString("en-US", {minimumFractionDigits: d, maximumFractionDigits: d});
}
const tone = (x) => (isNum(x) ? (x > 0 ? "up" : x < 0 ? "down" : "") : "");
function ago(iso) {
  if (!iso) return "never";
  const s = (Date.now() - Date.parse(iso)) / 1000;
  if (!isFinite(s)) return iso;
  if (s < 90) return "just now";
  if (s < 5400) return Math.round(s / 60) + " min ago";
  if (s < 172800) return Math.round(s / 3600) + " h ago";
  return Math.round(s / 86400) + " days ago";
}
function localTime(iso) {
  if (!iso) return "–";
  const d = new Date(iso);
  return isNaN(d) ? iso : d.toLocaleString([], {day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
}
function put(id, ...nodes) { $(id).replaceChildren(...nodes); }

// ---------- 1. open positions ----------
function renderPositions(d) {
  const rows = d.positions || [];
  const t = $("pos-total");
  t.textContent = rows.length && isNum(d.open_pnl_usd) ? `${money(d.open_pnl_usd, true)} open` : "";
  t.className = "total " + tone(d.open_pnl_usd);
  if (!rows.length) {
    const p19 = d.paper_1_9 || {};
    put("pos-body", el("p", {class: "empty"},
      p19.status === "running" ? "No open positions right now. The tests are waiting for their next signal."
                               : (p19.note || "No open positions yet. The paper tests start by themselves while this window is open.")));
    return;
  }
  const groups = {};
  for (const r of rows) (groups[r.test] = groups[r.test] || []).push(r);
  const out = [];
  for (const [test, list] of Object.entries(groups)) {
    const known = list.filter((r) => isNum(r.pnl_usd) && r.side !== "hedged");
    const sum = known.reduce((a, r) => a + r.pnl_usd, 0);
    // no live price yet: show a dash, not a made-up $0.00
    out.push(el("h3", {}, test, " ", known.length ? el("span", {class: "num " + tone(sum)}, money(sum, true)) : null));
    const head = el("tr", {}, ...["Coin", "Side", "Size", "Leverage", "Entry", "Now", "Profit or loss"].map((h) => el("th", {}, h)));
    const body = list.map((r) => {
      const key = test + r.coin;
      let flash = "";
      if (isNum(r.pnl_usd) && isNum(prevPnl[key]) && Math.abs(r.pnl_usd - prevPnl[key]) >= 0.01)
        flash = r.pnl_usd > prevPnl[key] ? "flash-up" : "flash-down";
      prevPnl[key] = r.pnl_usd;
      return el("tr", {class: flash},
        el("td", {class: "coin"}, r.coin),
        el("td", {"data-label": "Side"}, el("span", {class: "side " + r.side},
           r.side === "long" ? "Long" : r.side === "hedged" ? "Hedged" : "Short")),
        el("td", {"data-label": "Size"}, money(r.size_usd),
           r.too_small ? el("span", {class: "small-note"}, "below Lighter's minimum order") : null),
        el("td", {"data-label": "Leverage"}, isNum(r.leverage) ? r.leverage.toFixed(2) + "x" : "–"),
        el("td", {"data-label": "Entry"}, price(r.entry)),
        el("td", {"data-label": "Now"}, price(r.now)),
        r.side === "hedged"
          ? el("td", {"data-label": "Profit or loss"}, "Funding only, counted daily")
          : el("td", {"data-label": "Profit or loss", class: tone(r.pnl_usd)},
               money(r.pnl_usd, true), isNum(r.pnl_pct) ? ` (${pct(r.pnl_pct, 2)})` : ""));
    });
    out.push(el("table", {class: "stack"}, el("thead", {}, head), el("tbody", {}, ...body)));
  }
  if (!d.prices_ok) out.push(el("p", {class: "explain"}, "Live prices are not coming through right now, so profit or loss may be missing."));
  put("pos-body", ...out);
}

// ---------- 2. signal strength ----------
function renderSignals(d) {
  const s = d.signals || {};
  $("sig-day").textContent = s.day ? `Daily close of ${s.day}` : "";
  const coins = s.coins || [];
  if (isNum(s.overall_pct)) {
    const strong = s.strong_coins || [];
    put("sig-head", el("div", {class: "overall"},
      el("p", {class: "overall-num"}, el("b", {}, `${s.overall_pct} %`), " of all trend checks say up, across ", `${coins.length} coins`),
      el("div", {class: "meter", role: "img", "aria-label": `${s.overall_pct} percent of trend checks say up`},
        el("span", {style: `width:${Math.max(0, Math.min(100, s.overall_pct))}%`})),
      el("p", {class: "overall-note"}, strong.length
        ? `${strong.length} ${strong.length === 1 ? "coin has" : "coins have"} 5 or 6 of 6 checks up, so most time frames agree: ${strong.join(", ")}.`
        : "No coin has 5 or 6 of 6 checks up right now: the time frames disagree or point down.")));
  } else {
    put("sig-head");
  }
  if (!coins.length) {
    put("sig-body", el("p", {class: "empty"}, "No readings yet. The first automatic test fills this in a few minutes after the dashboard starts."));
  } else {
    put("sig-body", ...coins.map((c) => {
      const up = Object.values(c.checks || {}).filter(Boolean).length;
      const n = Object.keys(c.checks || {}).length || 6;
      const cells = Array.from({length: n}, (_, i) => el("span", {class: "cell" + (i < up ? " on" : "")}));
      const read = [el("span", {}, el("b", {}, `${c.strength_pct} %`), ` ${up} of ${n} checks up`)];
      if (c.range && isNum(c.range[0]) && isNum(c.range[1]))
        read.push(el("span", {}, "8 in 10 similar past days moved ", el("b", {}, `${pct(c.range[0])} to ${pct(c.range[1])}`), " in the next 3 days"));
      if (isNum(c.p_up))
        read.push(el("span", {}, el("b", {}, `${Math.round(c.p_up)} in 100`), " of those went up"));
      return el("div", {class: "sig"},
        el("span", {class: "coin"}, c.coin),
        el("div", {class: "bar", role: "img", "aria-label": `${c.coin}: ${up} of ${n} trend checks say up`}, ...cells),
        el("div", {class: "read"}, ...read));
    }));
  }
  const notes = [el("p", {}, el("span", {class: "tag"}, "Did stronger readings do better? "), s.strength_note || "Not tested yet.")];
  notes.push(el("p", {}, el("span", {class: "tag"}, "Similar-days forecast: "), s.forecast_note || "Not tested yet."));
  if (!s.forecast_skill)
    notes.push(el("p", {class: "explain"}, "Until the forecast beats a plain coin-flip guess on past data, only its range is shown, never an up-or-down chance."));
  put("sig-notes", ...notes);
}

// ---------- 2b. big US news ----------
function untilText(h) {
  if (!isNum(h)) return "";
  if (h <= -1) return `${Math.round(-h)} h ago`;
  if (h < 1) return "now";
  if (h < 48) return `in ${Math.round(h)} h`;
  return `in ${Math.round(h / 24)} days`;
}
function renderNews(d) {
  const n = d.news || {};
  $("news-meta").textContent = n.measured ? `Measured ${ago(n.measured)}` : "";
  if (!n.ready) { put("news-body", el("p", {class: "empty"}, n.plain || "Not measured yet.")); return; }
  const parts = [el("p", {class: "news-plain"}, n.plain)];
  const nxt = n.next || [];
  if (nxt.length) {
    parts.push(el("ul", {class: "events"}, ...nxt.map((e) =>
      el("li", {}, el("b", {}, e.name), " ", localTime(e.time), " ",
         el("span", {class: "when"}, untilText(e.hours_away)),
         e.estimated ? el("span", {class: "when"}, " (date estimated)") : null))));
  }
  const u = n.usual || {};
  const rows = [];
  for (const [key, label] of [["h4", "4 hours after"], ["h24", "24 hours after"]]) {
    const s = u[key];
    if (!s) continue;
    const dir = s.coin_flip ? "coin flip"
      : `up ${Math.round(s.p_up)} in 100 (only ${s.past_events} events)`;
    rows.push(el("tr", {},
      el("th", {scope: "row"}, label),
      el("td", {class: "num"}, `${pct(s.low_pct)} to ${pct(s.high_pct)}`),
      el("td", {class: "num"}, `${Math.round(s.p_big_move)} in 100`),
      el("td", {}, dir)));
  }
  if (rows.length) {
    const first = nxt[0] || {};
    const count = (u.h24 || u.h4 || {}).past_events;
    parts.push(el("table", {class: "news-table"},
      el("caption", {}, `BTC after past ${first.name || "events"}s` + (count ? ` (${count} events)` : "")),
      el("thead", {}, el("tr", {},
        el("th", {scope: "col"}, ""),
        el("th", {scope: "col"}, "8 in 10 moves fell in"),
        el("th", {scope: "col"}, `Moved more than ${3} %`),
        el("th", {scope: "col"}, "Direction"))),
      el("tbody", {}, ...rows)));
  }
  put("news-body", ...parts);
}

// ---------- 3. paper tests ----------
function renderAccounts(d) {
  const list = d.accounts || [];
  if (!list.length) { put("acc-body", el("p", {class: "empty"}, "No paper tests have started yet.")); return; }
  const out = list.map((a) => {
    const facts = [];
    if (a.started) facts.push(el("span", {}, `Started ${a.started.slice(0, 10)}`));
    if (isNum(a.days)) facts.push(el("span", {}, `${Math.round(a.days)} days`));
    if (isNum(a.trades)) facts.push(el("span", {}, `${a.trades} trades` + (isNum(a.win_pct) ? `, ${Math.round(a.win_pct)} % won` : "")));
    if (isNum(a.max_dd_pct)) facts.push(el("span", {}, `Worst drop ${pct(a.max_dd_pct)}`));
    if (isNum(a.open)) facts.push(el("span", {}, `${a.open} open now`));
    if (a.verdict) facts.push(el("span", {}, a.verdict));
    return el("div", {class: "acct"},
      el("span", {class: "name"}, a.name),
      el("div", {class: "money " + tone(a.return_pct)}, pct(a.return_pct),
         el("small", {}, isNum(a.equity) ? `${money(a.equity)} of ${money(a.start)}` : "not started")),
      el("span", {class: "about"}, a.about || ""),
      el("div", {class: "facts"}, ...facts));
  });
  const others = d.other_sizes || [];
  if (others.length)
    out.push(el("p", {class: "others"}, "Same tests at other sizes: " +
      others.map((o) => `${o.name} ${pct(o.return_pct)}`).join(", ")));
  put("acc-body", ...out);
}

// ---------- 4. automatic testing ----------
function statusClass(text) {
  const t = String(text || "").toUpperCase();
  if (t.startsWith("CANDIDATE") || t.startsWith("EDGE") || t === "PASS") return "good";
  if (t.includes("PAPER") || t.includes("BORDER") || t.includes("RUNNING")) return "mid";
  return "bad";
}
function renderAuto(d) {
  const a = d.autotest || {};
  const st = a.state || {};
  const btn = $("run-now");
  btn.disabled = st.state === "running";
  btn.textContent = st.state === "running" ? "Testing…" : "Run tests now";
  const row = el("div", {class: "facts-row"},
    el("div", {}, el("b", {}, st.state === "running" ? "Running now" : ago(a.last_finished)), "last test"),
    el("div", {}, el("b", {}, a.data_to || "–"), "data up to"),
    el("div", {}, el("b", {}, a.last_full_research ? a.last_full_research.slice(0, 10) : "not yet"), "full research"),
    el("div", {}, el("b", {}, isNum(a.minutes) ? `${a.minutes} min` : "–"), "took"));
  const out = [row];
  if (st.note) out.push(el("p", {class: "explain"}, st.note));
  const failed = Object.entries(a.steps || {}).filter(([, v]) => v && v.ok === false).map(([k]) => k);
  if (failed.length) out.push(el("p", {class: "down"}, `Failed last time: ${failed.join(", ")}. The log file results\\nightly_2_0_log.txt says why.`));

  const r19 = a.research_1_9 || [];
  if (r19.length) {
    out.push(el("h3", {}, "Strategy results (1.9 research)"));
    const head = el("tr", {}, ...["Strategy", "Result", "Sharpe before", "Last 12 months"].map((h) => el("th", {}, h)));
    out.push(el("table", {class: "stack"}, el("thead", {}, head), el("tbody", {}, ...r19.map((r) =>
      el("tr", {},
        el("td", {}, r.name),
        el("td", {"data-label": "Result"}, el("span", {class: "status " + statusClass(r.status)}, r.status || "–")),
        el("td", {"data-label": "Sharpe before"}, isNum(r.sharpe) ? r.sharpe.toFixed(2) : "–"),
        el("td", {"data-label": "Last 12 months", class: tone(r.holdout_pct)},
           isNum(r.holdout_pct) ? pct(r.holdout_pct) : (isNum(r.holdout_sharpe) ? r.holdout_sharpe.toFixed(2) : "–")))))));
  }
  const r20 = a.research_2_0 || {};
  if (r20.rows && r20.rows.length) {
    out.push(el("h3", {}, "New ideas tested in 2.0"));
    if (r20.plain) out.push(el("p", {class: "explain"}, r20.plain));
    const head = el("tr", {}, ...["Idea", "Result", "Sharpe before", "Last 12 months"].map((h) => el("th", {}, h)));
    out.push(el("table", {class: "stack"}, el("thead", {}, head), el("tbody", {}, ...r20.rows.map((r) =>
      el("tr", {},
        el("td", {}, r.title || r.name),
        el("td", {"data-label": "Result"}, el("span", {class: "status " + statusClass(r.status)}, r.status || "–")),
        el("td", {"data-label": "Sharpe before"}, isNum(r.sharpe) ? r.sharpe.toFixed(2) : "–"),
        el("td", {"data-label": "Last 12 months", class: tone(r.holdout_pct)}, isNum(r.holdout_pct) ? pct(r.holdout_pct) : "–"))))));
    const p20 = d.paper_2_0 || {};
    out.push(el("p", {class: "explain"}, p20.status === "running"
      ? "Ideas that passed got their own paper account by themselves; you see them with the other accounts above."
      : (p20.note || "Anything that passes gets its own paper account by itself, the next day.")));
  } else {
    out.push(el("p", {class: "explain"}, "The 2.0 ideas have not been tested on your laptop yet. The first full research run does it."));
  }
  put("auto-body", ...out);
}

// ---------- 5. feeds and log ----------
function renderFeeds(d) {
  put("feed-body", ...(d.feeds || []).map((f) =>
    el("li", {},
      el("span", {class: "dot " + (f.ok === true ? "ok" : f.ok === false ? "down" : "stale")}),
      el("span", {}, f.feed),
      el("span", {class: "note"}, f.note || ""))));
  const pre = $("log-body");
  const atEnd = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 8;
  pre.textContent = (d.log || []).join("\n");
  if (atEnd) pre.scrollTop = pre.scrollHeight;
}

function render(d) {
  if (d.error) { $("fresh").textContent = "The bot could not build this page: " + d.error; return; }
  last = d; lastAt = Date.now();
  if (d.bot) $("ver").textContent = d.bot.replace(/^Doom Bot\s*/, "");
  for (const f of [renderPositions, renderChart, renderSignals, renderNews, renderAccounts, renderAuto, renderFeeds]) {
    try { f(d); } catch (e) { console.error(f.name, e); }
  }
}

// ---------- 1b. price chart (2.0.1: the 1.9 chart is back) ----------
const CHART_COINS = ["BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT", "LTC", "TRX",
                     "BCH", "ATOM", "NEAR", "UNI", "ETC", "FIL", "AAVE", "XLM"];
const RES_SEC = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400};
const TZ = -new Date().getTimezoneOffset() * 60;   // the chart shows your own clock
const PriceChart = (() => {
  const st = {coin: null, res: "1h", series: null, chart: null, lastBar: null, lines: [], linesKey: "",
              loading: 0, picked: false};
  try { st.coin = localStorage.getItem("doom-chart-coin"); st.picked = !!st.coin;
        st.res = localStorage.getItem("doom-chart-res") || "1h"; } catch (e) {}
  if (!CHART_COINS.includes(st.coin)) { st.coin = "BTC"; st.picked = false; }
  if (!RES_SEC[st.res]) st.res = "1h";
  const sel = $("chart-coin");
  for (const c of CHART_COINS) sel.append(el("option", {value: c}, c));
  sel.value = st.coin;
  for (const b of $("chart-res").querySelectorAll("button")) b.classList.toggle("on", b.dataset.res === st.res);

  if (!window.LightweightCharts) {
    $("chart").replaceChildren(el("p", {class: "empty"}, "The chart drawing file did not load. Reload the page."));
    return {live() {}};
  }
  const css = getComputedStyle(document.documentElement);
  const v = (n, f) => (css.getPropertyValue(n) || f).trim();
  st.chart = LightweightCharts.createChart($("chart"), {
    autoSize: true,
    layout: {background: {color: v("--paper", "#fff")}, textColor: v("--muted", "#5B6B7A")},
    grid: {vertLines: {color: "#EEF2F5"}, horzLines: {color: "#EEF2F5"}},
    timeScale: {timeVisible: true, secondsVisible: false, borderColor: v("--line", "#D5DDE4")},
    rightPriceScale: {borderColor: v("--line", "#D5DDE4")}, crosshair: {mode: 0},
  });
  st.series = st.chart.addCandlestickSeries({
    upColor: v("--gain", "#0F7B6C"), downColor: v("--loss", "#B4432F"), borderVisible: false,
    wickUpColor: v("--gain", "#0F7B6C"), wickDownColor: v("--loss", "#B4432F")});

  async function load() {
    const ticket = ++st.loading, coin = st.coin, res = st.res;
    $("chart-src").textContent = `Loading ${coin} ${res}…`;
    try {
      const r = await fetch(`/api/candles?coin=${coin}&res=${res}&count=400`, {cache: "no-store"});
      const d = await r.json();
      if (ticket !== st.loading) return;              // you picked something else meanwhile
      if (!r.ok) throw new Error(d.error || r.status);
      const bars = d.candles.map((c) => ({...c, time: c.time + TZ}));
      st.series.setData(bars);
      st.lastBar = bars.length ? {...bars[bars.length - 1]} : null;
      st.chart.timeScale().fitContent();
      st.linesKey = "";                               // redraw the entry lines on this series
      $("chart-src").textContent = `${coin} · ${res} candles from ${d.source}`;
      if (last) live(last);
    } catch (e) {
      if (ticket === st.loading) $("chart-src").textContent = "Could not load candles: " + e.message;
    }
  }

  function entryLines(d) {
    const rows = (d.positions || []).filter((p) => p.coin === st.coin && isNum(p.entry) && p.side !== "hedged");
    const key = st.coin + "|" + rows.map((p) => `${p.test}:${p.side}:${p.entry}`).join(",");
    if (key === st.linesKey) return;
    st.linesKey = key;
    for (const l of st.lines) st.series.removePriceLine(l);
    st.lines = rows.map((p) => st.series.createPriceLine({
      price: p.entry, lineStyle: 2, lineWidth: 1, axisLabelVisible: true,
      color: p.side === "long" ? v("--gain", "#0F7B6C") : v("--loss", "#B4432F"),
      title: `${p.side} entry (${p.test})`}));
    $("chart-note").textContent = rows.length
      ? "Dashed lines: where the paper positions in this coin were entered (the daily close they were set at)."
      : `No paper position in ${st.coin} right now.`;
  }

  // newest live price -> update the last candle (or start the next one)
  function live(d) {
    if (!st.picked && d.positions && d.positions.length && !d.positions.some((p) => p.coin === st.coin)) {
      const c = d.positions.find((p) => CHART_COINS.includes(p.coin));   // start on a coin you hold
      if (c) { st.coin = c.coin; sel.value = c.coin; st.picked = true; load(); return; }
    }
    entryLines(d);
    const p = (d.prices || {})[st.coin];
    if (!isNum(p) || p <= 0 || !st.lastBar) return;
    const step = RES_SEC[st.res];
    const t = Math.floor(Date.now() / 1000 / step) * step + TZ;
    if (t > st.lastBar.time) st.lastBar = {time: t, open: p, high: p, low: p, close: p};
    else if (t === st.lastBar.time) {
      st.lastBar.high = Math.max(st.lastBar.high, p);
      st.lastBar.low = Math.min(st.lastBar.low, p);
      st.lastBar.close = p;
    } else return;
    st.series.update(st.lastBar);
  }

  sel.addEventListener("change", () => {
    st.coin = sel.value; st.picked = true;
    try { localStorage.setItem("doom-chart-coin", st.coin); } catch (e) {}
    load();
  });
  $("chart-res").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !RES_SEC[b.dataset.res] || b.dataset.res === st.res) return;
    st.res = b.dataset.res;
    try { localStorage.setItem("doom-chart-res", st.res); } catch (e2) {}
    for (const x of $("chart-res").querySelectorAll("button")) x.classList.toggle("on", x === b);
    load();
  });
  load();
  setInterval(load, 60000);                          // re-sync with the exchange's own candles
  return {live};
})();
function renderChart(d) { PriceChart.live(d); }

// ---------- "updated 3 s ago" ----------
setInterval(() => {
  const dot = $("dot"), fresh = $("fresh");
  if (!lastAt) return;
  const s = Math.round((Date.now() - lastAt) / 1000);
  dot.className = "dot " + (s < 15 ? (last && last.prices_ok ? "ok" : "stale") : s < 60 ? "stale" : "down");
  fresh.textContent = s < 15 ? (last && last.prices_ok ? "Live" : "Live, but prices are delayed")
                     : s < 60 ? `Last update ${s} s ago` : "Not updating. Is app.py still open?";
}, 1000);

// ---------- getting the data ----------
let polling = null;
function poll() {
  fetch("/api/live", {cache: "no-store"}).then((r) => r.json()).then(render).catch(() => {});
}
function connect() {
  if (!window.EventSource) { poll(); polling = setInterval(poll, 5000); return; }
  const es = new EventSource("/api/stream");
  es.addEventListener("live", (e) => { try { render(JSON.parse(e.data)); } catch (err) { console.error(err); } });
  es.onerror = () => {
    if (!polling) { poll(); polling = setInterval(poll, 5000); }
  };
  es.onopen = () => { if (polling) { clearInterval(polling); polling = null; } };
}

$("run-now").addEventListener("click", () => {
  const b = $("run-now"), m = $("run-msg");
  b.disabled = true;
  fetch("/api/run_tests_now", {method: "POST", headers: {"X-Doom-Bot": "1", "Content-Type": "application/json"}, body: "{}"})
    .then((r) => r.json()).then((j) => { m.textContent = j.message || ""; })
    .catch(() => { m.textContent = "Could not reach the bot. Is app.py still open?"; b.disabled = false; });
});

connect();
