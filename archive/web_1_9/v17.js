// Doom Bot 1.7 dashboard parts: agent sidebar, zone editor, all paper tests.
// Uses $, esc, num, TZ, chartOpts, post, showMsg and setHtml from app.js.
"use strict";

// ------------------------------------------------------------------ agents (left sidebar)
const openAgents = new Set();

function agentHtml(a) {
  const dot = a.stale ? "stale" : (a.status || "stale");
  const when = a.time ? new Date(a.time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "--";
  const details = (a.details || []).map((d) => `<li>${esc(d)}</li>`).join("");
  const hist = (a.history || []).slice(0, 12).map((h) =>
    `<li><span class="muted">${esc(new Date(h.time).toLocaleString([], { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }))}</span> ${esc(h.headline)}</li>`).join("");
  const extra = a.agent === "decider" && a.risk ? `<div class="small">Risk level: <b>${esc(a.risk.replace("_", " "))}</b></div>` : "";
  return `<div class="agent ${openAgents.has(a.agent) ? "open" : ""}" data-a="${esc(a.agent)}">
    <div class="top"><span class="dot ${dot}"></span>${esc(a.title)}<span class="mode muted small">${esc(a.mode || "")}</span></div>
    <div class="head">${esc(a.headline)}</div>
    <div class="more">
      <div class="muted">Updated ${esc(when)}${a.stale ? " (stale: the dashboard service may be stopped)" : ""}</div>
      ${extra}
      <ul>${details}</ul>
      <div class="muted">History</div><ul>${hist || "<li class='muted'>none yet</li>"}</ul>
    </div></div>`;
}

async function loadAgents() {
  try {
    const d = await (await fetch("/api/agents")).json();
    setHtml("agentlist", d.agents.map(agentHtml).join(""));
    $("agentsupd").textContent = d.updated ? "· every " + d.every_minutes + " min" : "· not run yet";
  } catch (e) {}
}

$("agentlist").addEventListener("click", (ev) => {
  const box = ev.target.closest(".agent");
  if (!box || ev.target.closest(".more")) return;
  const name = box.dataset.a;
  if (openAgents.has(name)) openAgents.delete(name); else openAgents.add(name);
  box.classList.toggle("open");
});

// ------------------------------------------------------------------ zone editor
const Z = { coin: "BTC", tf: "4H", data: null, bars: [], sel: null, draw: 0, drag: null };
const zChart = LightweightCharts.createChart($("zchart"), chartOpts($("zchart").clientHeight));
const zSeries = zChart.addCandlestickSeries();
new ResizeObserver(() => { zChart.applyOptions({ width: $("zchart").clientWidth }); drawZones(); }).observe($("zchart"));

function barTime(iso) {                     // nearest candle at or before this time (chart seconds)
  const t = Math.floor(new Date(iso).getTime() / 1000) + TZ;
  const b = Z.bars;
  if (!b.length) return null;
  if (t <= b[0].time) return b[0].time;
  let lo = 0, hi = b.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (b[m].time <= t) lo = m; else hi = m - 1; }
  return b[lo].time;
}

function drawZones() {
  const layer = $("zlayer");
  if (!Z.data) { layer.innerHTML = ""; return; }
  const w = $("zchart").clientWidth - zChart.priceScale("right").width();
  let html = "";
  for (const z of Z.data.zones) {
    let top = z.top, bottom = z.bottom;
    if (Z.drag && Z.drag.id === z.id) { top = Z.drag.top; bottom = Z.drag.bottom; }
    const y1 = zSeries.priceToCoordinate(top), y2 = zSeries.priceToCoordinate(bottom);
    if (y1 === null || y2 === null) continue;
    const bt = barTime(z.candle_time || z.born);
    let x = bt === null ? 0 : zChart.timeScale().timeToCoordinate(bt);
    if (x === null || x < 0) x = 0;
    if (x >= w) continue;
    const mine = z.source !== "bot";
    const cls = `zone ${z.side === 1 ? "dem" : "sup"} ${mine ? "mine" : ""} ${Z.sel === z.id ? "sel" : ""}`;
    const lbl = (z.side === 1 ? "demand" : "supply") + (z.source === "you" ? " · yours" : z.source === "edited" ? " · edited" : "");
    html += `<div class="${cls}" data-id="${esc(z.id)}" style="left:${x}px;width:${w - x}px;top:${Math.min(y1, y2)}px;height:${Math.max(3, Math.abs(y2 - y1))}px">
      <div class="h t" data-edge="top"></div><div class="h b" data-edge="bottom"></div><span class="lbl">${esc(lbl)}</span></div>`;
  }
  if (Z.ghost) {
    const y1 = Math.min(Z.ghost.y0, Z.ghost.y1), h = Math.abs(Z.ghost.y1 - Z.ghost.y0);
    html += `<div class="zone ghost ${Z.draw === 1 ? "dem" : "sup"} mine" style="left:0;width:${w}px;top:${y1}px;height:${h}px"></div>`;
  }
  layer.innerHTML = html;
}
let zRaf = 0;
const redraw = () => { if (!zRaf) zRaf = requestAnimationFrame(() => { zRaf = 0; drawZones(); }); };
zChart.timeScale().subscribeVisibleLogicalRangeChange(redraw);
zChart.subscribeCrosshairMove(redraw);                       // also follows price-axis drags

async function loadZones(fit) {
  const want = Z.coin + Z.tf;
  try {
    const r = await fetch(`/api/zones?coin=${Z.coin}&tf=${Z.tf}`);
    const d = await r.json();
    if (want !== Z.coin + Z.tf) return;
    if (!r.ok) throw new Error(d.error);
    Z.data = d;
    Z.bars = d.candles.map((c) => ({ ...c, time: c.time + TZ }));
    zSeries.setData(Z.bars);
    if (fit) zChart.timeScale().fitContent();
    $("zonoff").textContent = "Zones: " + (d.zones_on ? "on" : "off");
    $("zonoff").className = d.zones_on ? "primary" : "";
    $("zinfo").textContent = `· ${d.zones.length} zone(s) not yet touched` + (d.note ? " · " + d.note : "");
    setHtml("zlog", d.log.length ? "<tr><th>When (UTC)</th><th>What you did</th><th>Zone</th></tr>" +
      d.log.map((a) => `<tr><td>${esc(String(a.time).slice(0, 16).replace("T", " "))}</td><td>${esc(a.action)}</td>` +
        `<td>${esc(a.id === "*" ? "all" : a.id)}${a.bottom ? " " + num(a.bottom, 2) + " to " + num(a.top, 2) : ""}</td></tr>`).join("")
      : "<tr><td class='muted'>No edits yet.</td></tr>");
    if (Z.sel && !d.zones.some((z) => z.id === Z.sel)) Z.sel = null;
    $("zdel").disabled = !Z.sel;
    drawZones();
  } catch (e) {
    $("zinfo").textContent = "· could not load zones: " + e.message;
  }
}

async function zonePost(body) {
  try {
    const d = await post("/api/zones", { coin: Z.coin, tf: Z.tf, ...body });
    showMsg(d.message, d.ok);
  } catch (e) {
    showMsg("The app isn't answering: " + e.message, false);
  }
  await loadZones(false);
}

function pickSeg(id, key) {
  for (const b of document.querySelectorAll(`#${id} button`)) {
    b.onclick = () => {
      document.querySelectorAll(`#${id} button`).forEach((x) => x.classList.remove("on"));
      b.classList.add("on");
      Z[key] = b.dataset.v;
      Z.sel = null;
      loadZones(true);
    };
  }
}
pickSeg("zcoin", "coin");
pickSeg("ztf", "tf");

$("zonoff").onclick = () => zonePost({ action: Z.data && Z.data.zones_on ? "off" : "on" });
$("zdel").onclick = () => {
  if (!Z.sel) return;
  if (!confirm("Delete this zone? The bot forgets it from now on and it never comes back.")) return;
  zonePost({ action: "delete", id: Z.sel });
  Z.sel = null;
};
function setDraw(side) {
  Z.draw = Z.draw === side ? 0 : side;
  $("zlayer").classList.toggle("drawing", Z.draw !== 0);
  $("zdem").className = Z.draw === 1 ? "primary" : "";
  $("zsup").className = Z.draw === -1 ? "primary" : "";
  $("zhint").textContent = Z.draw ? "Press and drag up or down on the chart to draw the zone. Press the button again to cancel."
                                  : "Drag a zone's top or bottom edge to move it. Click a zone to select it.";
}
$("zdem").onclick = () => setDraw(1);
$("zsup").onclick = () => setDraw(-1);

const layerY = (ev) => ev.clientY - $("zlayer").getBoundingClientRect().top;

$("zlayer").addEventListener("mousedown", (ev) => {
  if (Z.draw) {                                             // drawing a new zone
    Z.ghost = { y0: layerY(ev), y1: layerY(ev) };
    ev.preventDefault();
    drawZones();
    return;
  }
  const box = ev.target.closest(".zone");
  if (!box) return;
  const id = box.dataset.id;
  Z.sel = id;
  $("zdel").disabled = false;
  const edge = ev.target.dataset.edge;
  if (edge) {                                               // start dragging an edge
    const z = Z.data.zones.find((q) => q.id === id);
    Z.drag = { id, edge, top: z.top, bottom: z.bottom, side: z.side };
    ev.preventDefault();
  }
  drawZones();
});

window.addEventListener("mousemove", (ev) => {
  if (Z.ghost) { Z.ghost.y1 = layerY(ev); drawZones(); return; }
  if (!Z.drag) return;
  const p = zSeries.coordinateToPrice(layerY(ev));
  if (p === null || !isFinite(p)) return;
  if (Z.drag.edge === "top") Z.drag.top = Math.max(p, Z.drag.bottom * 1.0001);
  else Z.drag.bottom = Math.min(p, Z.drag.top * 0.9999);
  drawZones();
});

window.addEventListener("mouseup", () => {
  if (Z.ghost) {
    const a = zSeries.coordinateToPrice(Z.ghost.y0), b = zSeries.coordinateToPrice(Z.ghost.y1);
    const side = Z.draw;
    Z.ghost = null;
    setDraw(0);
    if (a !== null && b !== null && Math.abs(a - b) > 0) {
      zonePost({ action: "add", side, bottom: Math.min(a, b), top: Math.max(a, b) });
    } else drawZones();
    return;
  }
  if (Z.drag) {
    const d = Z.drag;
    Z.drag = null;
    zonePost({ action: "edit", id: d.id, bottom: d.bottom, top: d.top, side: d.side });
  }
});

// ------------------------------------------------------------------ all paper tests
const pctv = (v) => (v === null || v === undefined) ? "--" : `<span class="${v >= 0 ? "up" : "down"}">${num(v, 2)}%</span>`;

async function loadTests() {
  try {
    renderTests(await (await fetch("/api/tests")).json());
  } catch (e) {}
}

function renderTests(d) {
  try {
    if (d.v18) renderV18(d.v18);
    if (d.v19) renderV19(d.v19);
    setHtml("fwdall", "<tr><th>Test</th><th>Since</th><th>Days</th><th>Return</th><th>Hold 3 coins</th>" +
      "<th>Trades</th><th>Winners</th><th>Sharpe</th><th>Worst drop</th></tr>" +
      d.forward.map((r) => r.started
        ? `<tr><td>${esc(r.label)}</td><td>${esc(String(r.started).slice(0, 10))}</td><td>${num(r.days, 1)}</td>` +
          `<td>${pctv(r.portfolio_pct)}</td><td>${pctv(r.basket_pct)}</td><td>${r.trades}</td>` +
          `<td>${r.win_pct === null ? "--" : num(r.win_pct, 0) + "%"}</td><td>${num(r.sharpe, 2)}</td><td>${pctv(r.max_dd_pct)}</td></tr>`
        : `<tr><td>${esc(r.label)}</td><td colspan="8" class="muted">not started: run python forward_test.py --catch-up</td></tr>`).join(""));
    const z = d.zones;
    if (!z) {
      setHtml("zonetests", "<tr><td class='muted'>Not started yet. It starts by itself within an hour of opening the dashboard, or run python zone_forward.py</td></tr>");
    } else {
      setHtml("zonetests", "<tr><th>Test</th><th>Return</th><th>Worst drop</th><th>Trades</th><th>Winners</th>" +
        "<th>In a trade now</th><th>Skipped: needs under 5x</th><th>Skipped: agents</th></tr>" +
        z.tests.map((r) => `<tr><td>${esc(r.test)}</td><td>${pctv(r.return_pct)}</td><td>${pctv(r.max_dd_pct)}</td>` +
          `<td>${r.trades}</td><td>${r.win_pct === null ? "--" : num(r.win_pct, 0) + "%"}</td>` +
          `<td>${esc(Object.keys(r.open || {}).join(", ") || "-")}</td>` +
          `<td>${(r.skipped || {}).leverage_under_min || 0}</td><td>${(r.skipped || {}).agents_stand_aside || 0}</td></tr>`).join(""));
      $("testsupd").textContent = "· zone test updated " + String(z.updated).slice(0, 16).replace("T", " ") + " UTC";
    }
    setHtml("zonetrades", d.zone_trades.length ? "<tr><th>Test</th><th>Coin</th><th>Side</th><th>Entry (UTC)</th>" +
      "<th>Leverage</th><th>Result</th><th>Why it closed</th></tr>" +
      d.zone_trades.map((t) => `<tr><td>${esc(t.test)}</td><td>${esc(t.coin)}</td><td>${t.side > 0 ? "long" : "short"}</td>` +
        `<td>${esc(String(t.entry_time).slice(0, 16).replace("T", " "))}</td><td>${num(t.leverage, 1)}x</td>` +
        `<td>${pctv(t.pnl * 100)}</td><td>${esc(t.reason)}</td></tr>`).join("")
      : "<tr><td class='muted'>No zone-test trades yet.</td></tr>");
  } catch (e) {}
}

// ------------------------------------------------------------------ 1.8 research, Monte Carlo, paper test
function renderV18(d) {
  if (d.error) { setHtml("v18research", `<tr><td class="muted">${esc(d.error)}</td></tr>`); return; }
  const R = d.research || [];
  setHtml("v18research", R.length
    ? "<tr><th>Strategy</th><th>Sharpe</th><th>At 2x costs</th><th>90-day parts up</th><th>Worst drop</th>" +
      "<th>%/month</th><th>Leverage</th><th>Last 12 months Sharpe</th><th>Last 12 months</th><th>Verdict</th></tr>" +
      R.map((r) => `<tr><td>${esc(r.name)}</td><td>${num(r.sharpe, 2)}</td><td>${num(r.sharpe_2x, 2)}</td>` +
        `<td>${esc(r.windows)}</td><td>${pctv(r.max_dd)}</td><td>${pctv(r.per_month)}</td>` +
        `<td>${r.lev === null || r.lev === undefined ? "--" : num(r.lev, 2) + "x"}</td>` +
        `<td>${num(r.hold_sharpe, 2)}</td><td>${pctv(r.hold_pct)}</td>` +
        `<td>${r.pass ? '<span class="up">edge</span>' : '<span class="muted">no edge</span>'}</td></tr>`).join("")
    : "<tr><td class='muted'>No results yet. Run python research_1_8.py on your laptop.</td></tr>");

  const M = d.montecarlo || {};
  const names = Object.keys(M);
  setHtml("v18mc", names.length
    ? "<tr><th>Strategy</th><th>Size</th><th>Typical year</th><th>Bad year (5%)</th><th>Chance of -20%</th>" +
      "<th>Chance of -30%</th><th>Chance of -50%</th><th>Chance of wipe-out</th></tr>" +
      names.map((n) => M[n].rows.map((r) => {
        const pick = M[n].unit === "vol" ? r.vol === M[n].suggested : String(r.size).startsWith(String(M[n].suggested));
        return `<tr${pick ? ' class="pick"' : ""}><td>${esc(n)}</td><td>${esc(r.size)}${pick ? " ✓" : ""}</td>` +
          `<td>${pctv(r.median_pct)}</td><td>${pctv(r.worst5_pct)}</td><td>${num(r.p_dd20, 1)}%</td>` +
          `<td>${num(r.p_dd30, 1)}%</td><td>${num(r.p_dd50, 1)}%</td><td>${num(r.p_ruin, 1)}%</td></tr>`;
      }).join("")).join("")
    : "<tr><td class='muted'>No Monte Carlo yet. It is made by research_1_8.py.</td></tr>");

  const P = d.paper;
  if (!P) {
    setHtml("v18paper", "<p class='muted'>Not started. It starts after research_1_8.py finds a strategy with an edge.</p>");
  } else if (P.status && P.status !== "running") {
    setHtml("v18paper", `<p class="muted">${esc(P.note || P.status)}</p>`);
  } else {
    const pos = Object.entries(P.positions || {}).filter(([, w]) => Math.abs(w) > 0.001)
      .map(([c, w]) => `${esc(c)} ${w > 0 ? "long" : "short"} ${num(Math.abs(w), 2)}x`).join(", ") || "none";
    setHtml("v18paper", `<p>Since ${esc(String(P.started).slice(0, 10))} · ${num(P.days, 0)} days · ` +
      `return ${pctv(P.return_pct)} · Sharpe ${num(P.sharpe, 2)} · worst drop ${pctv(P.max_dd_pct)} · ` +
      `leverage ${num(P.gross_leverage, 2)}x</p><p class="small">Strategies: ${esc(Object.keys(P.families || {}).join(", "))}</p>` +
      `<p class="small">Holding now: ${pos}</p>`);
  }
}

// ------------------------------------------------------------------ 1.9 research, Monte Carlo, paper test
// The verdict follows the rules written before the run (RESEARCH_1_9.md 4b), not just "passed".
function verdictCell(r) {
  if (!r.final) return r.pass ? '<span class="up">passed the gate</span>' : '<span class="muted">no edge</span>';
  const cls = r.final.startsWith("CANDIDATE") ? "up" : (r.final === "no edge" || r.final.startsWith("not used")) ? "muted" : "";
  return `<span class="${cls}">${esc(r.final)}</span>` + (r.why ? `<div class="small muted">${esc(r.why)}</div>` : "");
}

function renderV19(d) {
  if (d.error) { setHtml("v19research", `<tr><td class="muted">${esc(d.error)}</td></tr>`); return; }
  const R = d.research || [];
  const pbo = d.pbo && d.pbo.pbo !== null && d.pbo.pbo !== undefined ? num(d.pbo.pbo, 2) : "--";
  const lb = d.luck_bar ? `${num(d.luck_bar[0], 2)} to ${num(d.luck_bar[1], 2)}` : "--";
  setHtml("v19checks", R.length ? `Luck bar (Sharpe that pure luck reaches): ${lb} · ` +
    `chance that "pick the best backtest" picks a dud (PBO): ${pbo} (0 good, 0.5 coin flip)` : "");
  setHtml("v19research", R.length
    ? "<tr><th>Test</th><th>Sharpe</th><th>At 2x costs</th><th>90-day parts up</th><th>Worst drop</th>" +
      "<th>Yearly vol</th><th>%/mo at 20%</th><th>Last 12 months Sharpe</th><th>Last 12 months</th><th>Verdict</th></tr>" +
      R.map((r) => `<tr><td>${esc(r.name)}</td><td>${num(r.sharpe, 2)}</td><td>${num(r.sharpe_2x, 2)}</td>` +
        `<td>${esc(r.windows)}</td><td>${pctv(r.max_dd)}</td><td>${num(r.vol, 1)}%</td><td>${pctv(r.pm_20)}</td>` +
        `<td>${num(r.hold_sharpe, 2)}</td><td>${pctv(r.hold_pct)}</td>` +
        `<td>${verdictCell(r)}</td></tr>`).join("")
    : "<tr><td class='muted'>No results yet. Run python research_1_9.py on your laptop.</td></tr>");

  const M = d.montecarlo || {};
  const names = Object.keys(M);
  setHtml("v19mc", names.length
    ? "<tr><th>Strategy</th><th>Size</th><th>Typical year</th><th>Bad year (5%)</th><th>Chance of -20%</th>" +
      "<th>Chance of -30%</th><th>Chance of -50%</th><th>Chance of wipe-out</th>" +
      "<th>Typical year if the edge is half</th><th>Chance of -30% if the edge is half</th></tr>" +
      names.map((n) => M[n].rows.map((r) => {
        const pick = r.vol === M[n].suggested;
        const half = r.median_cut !== undefined;
        return `<tr${pick ? ' class="pick"' : ""}><td>${esc(n)}</td><td>${esc(r.size)}${pick ? " ✓" : ""}</td>` +
          `<td>${pctv(r.median_pct)}</td><td>${pctv(r.worst5_pct)}</td><td>${num(r.p_dd20, 1)}%</td>` +
          `<td>${num(r.p_dd30, 1)}%</td><td>${num(r.p_dd50, 1)}%</td><td>${num(r.p_ruin, 1)}%</td>` +
          `<td>${half ? pctv(r.median_cut) : "-"}</td><td>${half ? num(r.p_dd30_cut, 1) + "%" : "-"}</td></tr>`;
      }).join("")).join("") +
      `<tr><td colspan="10" class="muted small">✓ = largest size where the chance of a 30% drop stays under 5% ` +
      `even if the real edge is only half what the backtest shows (backtests usually look better than live).</td></tr>`
    : "<tr><td class='muted'>No Monte Carlo yet. It is made by research_1_9.py.</td></tr>");

  // Profit ladder: one row per size; the pick is the largest size that stays safe if the edge halves.
  const LD = d.ladder || {};
  const books = Object.keys(LD);
  setHtml("v19ladder", books.length
    ? "<tr><th>Book</th><th>Size</th><th>%/month</th><th>Typical year</th><th>Typical drop</th>" +
      "<th>Bad-year drop</th><th>Chance of -30%</th><th>%/month if the edge halves</th></tr>" +
      books.map((n) => (LD[n].rows || []).map((r, i) => {
        const pick = (LD[n].unit === "risk" ? r.risk : r.vol) === LD[n].suggested;
        return `<tr${pick ? ' class="pick"' : ""}><td>${i === 0 ? esc(n) : ""}</td><td>${esc(r.size)}${pick ? " ←" : ""}</td>` +
          `<td>${pctv(r.per_month_pct)}</td><td>${pctv(r.median_pct)}</td><td>${pctv(r.dd_median_pct)}</td>` +
          `<td>${pctv(r.dd_worst5_pct)}</td><td>${num(r.p_dd30, 1)}%</td>` +
          `<td>${r.per_month_cut === undefined ? "-" : pctv(r.per_month_cut)}</td></tr>`;
      }).join("")).join("")
    : "<tr><td class='muted'>No ladder yet. It is made by research_1_9.py.</td></tr>");

  // Order book: last snapshot per coin, and the paper test of the book filter
  const OB = d.orderbook || {};
  const obs = OB.latest || {};
  const st = OB.status || {};
  setHtml("v19book", Object.keys(obs).length
    ? "<tr><th>Coin</th><th>Price</th><th>Spread</th><th>Lean</th><th>Top 5 lean</th><th>Flow (5 min)</th><th>Time (UTC)</th></tr>" +
      Object.entries(obs).map(([c, r]) => `<tr><td>${esc(c)}</td><td>${num(r.mid, 2)}</td><td>${num(r.spread_bps, 2)} bp</td>` +
        `<td class="${r.lean >= 0 ? "up" : "down"}">${num(r.lean, 2)}</td><td>${num(r.lean5, 2)}</td>` +
        `<td class="${r.flow >= 0 ? "up" : "down"}">${num(r.flow, 2)}</td><td>${esc(String(r.time).slice(11, 16))}</td></tr>`).join("")
    : `<tr><td class="muted">${esc(st.note || "Waiting for the first snapshot (about a minute after the dashboard starts).")}</td></tr>`);
  const FD = d.feeds || [];
  setHtml("v19feeds", FD.length ? "<tr><th>Feed</th><th>State</th><th>Last</th><th>Note</th></tr>" +
    FD.map((f) => `<tr><td>${esc(f.feed)}</td><td>${f.ok === true ? '<span class="up">working</span>' :
      f.ok === false ? '<span class="down">failing</span>' : '<span class="muted">off / waiting</span>'}</td>` +
      `<td>${esc(f.last || "--")}</td><td class="small">${esc(f.note || "")}</td></tr>`).join("") : "");
  const BF = (d.paper || {}).book_filter;
  const rankNote = (d.paper || {}).rank_note ? `<span class="muted">${esc(d.paper.rank_note)}</span>` : "";
  const bookLine = !BF ? "" : BF.status !== "running" ? `<span class="muted">${esc(BF.note || "")}</span>` :
    `Book filter paper test on ${esc(BF.strategy)} since ${esc(BF.since)} (${num(BF.days, 0)} days, ` +
    `${num(BF.days_with_book, 0)} with a recorded book): plain ${pctv(BF.plain_pct)}, with the filter ${pctv(BF.filtered_pct)}, ` +
    `${num(BF.skipped, 0)} additions skipped. <span class="muted">${esc(BF.note || "")}</span>`;
  setHtml("v19bookf", [bookLine, rankNote].filter((x) => x).join("<br>"));

  const P = d.paper;
  if (!P || (P.status && P.status !== "running")) {
    setHtml("v19paper", `<tr><td class="muted">${esc((P && P.note) || "Not started. It starts after python research_1_9.py.")}</td></tr>`);
  } else {
    const F = P.families || {};
    setHtml("v19paper", "<tr><th>Strategy</th><th>Size</th><th>Equity</th><th>Return</th><th>Sharpe</th>" +
      "<th>Worst drop</th><th>Leverage</th><th>Holding now</th></tr>" +
      Object.keys(F).map((n) => {
        const f = F[n];
        const usd = f.dollars || {}, small = new Set(f.too_small || []);
        const pos = Object.entries(f.positions || {}).map(([c, w]) =>
          `${esc(c)} ${w > 0 ? "L" : "S"} ${num(Math.abs(w), 2)}x` +
          (usd[c] !== undefined ? ` ($${num(usd[c], 0)}${small.has(c) ? "*" : ""})` : "")).join(", ") || "none";
        const need = f.account_needed ? `<br><span class="muted">to place all of these: about $${num(f.account_needed, 0)}</span>` : "";
        const nr = f.normal_range;
        const range = nr ? `<br><span class="muted">normal range now: ${pctv(nr[0])} to ${pctv(nr[1])}` +
          ` (${esc(f.verdict || "")}; down ${num(nr[2], 0)}% of the time)</span>` : "";
        return `<tr><td>${esc(n)}</td><td>${esc(f.size)}</td><td>$${num(f.equity, 0)}</td><td>${pctv(f.return_pct)}</td>` +
          `<td>${num(f.sharpe, 2)}${range}</td><td>${pctv(f.max_dd_pct)}</td><td>${num(f.gross_leverage, 2)}x</td><td class="small">${pos}${need}</td></tr>`;
      }).join("") +
      `<tr><td><b>All together</b></td><td>since ${esc(String(P.started).slice(0, 10))}</td><td>$${num(P.equity, 0)}</td>` +
      `<td>${pctv(P.return_pct)}</td><td colspan="4" class="muted">${num(P.days, 0)} days</td></tr>` +
      `<tr><td colspan="8" class="muted small">* smaller than the smallest order Lighter takes ` +
      `(${esc(P.min_order_source || "assumed $10")}); with $1,000 per strategy these could not be placed exactly.` +
      (P.funding_note ? ` Funding charged: ${esc(P.funding_note)}.` : "") + `</td></tr>`);
  }
  const mf = d.mix_funding_2pct;
  setHtml("v19mf", mf ? `mix_funding at 2% risk runs in the 1.7 test (not twice): ${num(mf.days, 0)} days, ` +
    `${pctv(mf.portfolio_pct)}, ${num(mf.trades, 0)} trades, worst drop ${pctv(mf.max_dd_pct)}.`
    : "mix_funding at 2% risk runs in the 1.7 paper test (python forward_test.py --catch-up).");
}

// ------------------------------------------------------------------ start
(async () => {
  loadAgents();
  await loadZones(true);
  loadTests();
  setInterval(loadAgents, 30000);
  setInterval(() => { if (!Z.drag && !Z.ghost) loadZones(false); }, 60000);
  // 1.8: the live stream pushes the tests when they change; poll only if it is down
  const hook = () => {
    if (window.doomStream) window.doomStream.addEventListener("tests", (e) => {
      try { renderTests(JSON.parse(e.data)); } catch (err) {}
    });
    else setTimeout(hook, 500);
  };
  hook();
  setInterval(() => { if (!streamOpen()) loadTests(); }, 60000);
})();
