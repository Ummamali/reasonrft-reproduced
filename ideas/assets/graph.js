// Shared by every page of the idea site. A page loads its data file (which defines PAGE and IDEAS), then this script.
const PAGES = [["spatial_transformation.html", "Spatial Transformation"], ["visual_counting.html", "Visual Counting"]];
document.title = PAGE.title + ": idea graph";
const present = new Set(IDEAS.map(n => n.verdict));
const LEGEND = [["pro", "Promising: iterate on it"], ["neu", "Neutral: explore more"], ["unp", "Unpromising: negative results"],
  ["idea", "Untested: idea only, no results yet"], ["base", "Baseline"]];
document.body.insertAdjacentHTML("afterbegin", `
<div id="wrap"><svg id="g" role="img" aria-label="Graph of ideas tried on ${PAGE.title}"></svg></div>
<header class="panel" id="top">
  <nav aria-label="Tasks">${PAGES.map(([href, name]) =>
    `<a href="${href}"${name === PAGE.title ? ' aria-current="page"' : ""}>${name}</a>`).join("")}</nav>
  <h1>${PAGE.title}: idea graph</h1>
  <button id="aboutopen" aria-haspopup="dialog">About this task</button>
  <p class="sub">Arrow = parent idea to the idea that grew out of it. Click a node for its details, hover an arrow for why. Scroll to zoom, drag to pan. Add ideas in <code>${PAGE.data}</code>.</p>
  <div class="bar">
    ${LEGEND.filter(([v]) => present.has(v)).map(([v, text]) =>
      `<span><i style="color:var(--${v});background:var(--${v}-bg)"></i>${text}</span>`).join("")}
    ${IDEAS.some(n => n.best) ? '<span><i style="color:var(--best);background:transparent;border-style:dashed"></i>★ Best so far</span>' : ""}
    <span>The bar in a node's details shows how much of the benchmark (${PAGE.runs} runs × 1000 questions) it has been tested on.</span>
  </div>
</header>
<div class="panel zoom"><button id="zi" title="Zoom in" aria-label="Zoom in">+</button><span id="zl">100%</span><button id="zo" title="Zoom out" aria-label="Zoom out">−</button><button id="zr" title="Fit the whole graph">Fit</button></div>
<div id="tip" role="tooltip"></div>
<dialog id="about" aria-labelledby="abouttitle"><button id="aboutclose" title="Close (Esc)" aria-label="Close">×</button><div id="aboutbody"></div></dialog>
<aside id="side" aria-label="Idea details"><button id="sideclose" title="Close (Esc)" aria-label="Close">×</button><div id="sidebody"></div></aside>`);

const LABEL = { pro:"Promising", neu:"Neutral", unp:"Unpromising", idea:"Untested", base:"Baseline" };
const COLOR = { pro:["--pro","--pro-bg"], neu:["--neu","--neu-bg"], unp:["--unp","--unp-bg"], idea:["--idea","--idea-bg"], base:["--base","--base-bg"] };
const TOTAL = PAGE.runs * 1000;
const W = 200, H = 74, GX = 70, GY = 34, PAD = 20;
const byId = Object.fromEntries(IDEAS.map(n => [n.id, n]));
const depth = n => n.depth ?? (n.depth = n.parents.length ? 1 + Math.max(...n.parents.map(p => depth(byId[p]))) : 0);
IDEAS.forEach(depth);
const cols = {}; IDEAS.forEach(n => (cols[n.depth] ??= []).push(n));
const maxDepth = Math.max(...IDEAS.map(n => n.depth)), maxRows = Math.max(...Object.values(cols).map(c => c.length));
IDEAS.forEach(n => { const c = cols[n.depth]; n.x = PAD + n.depth * (W + GX); n.y = PAD + (c.indexOf(n) + (maxRows - c.length) / 2) * (H + GY); });
const svg = document.getElementById("g"), NS = "http://www.w3.org/2000/svg";
const FW = PAD * 2 + (maxDepth + 1) * W + maxDepth * GX, FH = PAD * 2 + maxRows * H + (maxRows - 1) * GY;
const el = (t, a, p = svg) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); p.appendChild(e); return e; };
const defs = el("defs", {}), mk = el("marker", { id:"ar", viewBox:"0 0 10 10", refX:9, refY:5, markerWidth:8, markerHeight:8, orient:"auto-start-reverse" }, defs);
el("path", { d:"M0 0L10 5L0 10z", fill:"var(--muted)" }, mk);
IDEAS.forEach(n => n.parents.forEach(pid => { const p = byId[pid];
  const x1 = p.x + W, y1 = p.y + H / 2, x2 = n.x, y2 = n.y + H / 2, mx = (x1 + x2) / 2;
  const d = `M${x1} ${y1} C${mx} ${y1} ${mx} ${y2} ${x2 - 2} ${y2}`;
  const g = el("g", { class:"edgeg" });
  const line = el("path", { class:"edge", d, "marker-end":"url(#ar)" }, g);
  el("path", { class:"hit", d }, g);  // wide invisible path so the thin line is easy to hover
  g.addEventListener("mouseenter", e => { line.classList.add("on"); fillEdgeTip(p, n); tip.style.display = "block"; placeTip(e.clientX, e.clientY); });
  g.addEventListener("mousemove", e => placeTip(e.clientX, e.clientY));
  g.addEventListener("mouseleave", () => { line.classList.remove("on"); tip.style.display = "none"; }); }));

// tooltip (built with DOM calls, no innerHTML)
const tip = document.getElementById("tip");
const add = (p, tag, text, cls) => { const e = document.createElement(tag); if (text != null) e.textContent = text; if (cls) e.className = cls; p.appendChild(e); return e; };
const side = document.getElementById("side"), sideBody = document.getElementById("sidebody");
function fillTip(n) {
  const tip = sideBody;
  tip.replaceChildren();
  const h = add(tip, "h3", n.title + " "); add(h, "span", LABEL[n.verdict], "pill v-" + n.verdict); if (n.best) add(h, "span", "★ Best so far", "pill best");
  add(tip, "b", "Tested so far");
  const bar = add(tip, "div", null, "pbar"), fill = add(bar, "div", null, "pfill");
  fill.style.width = Math.max(n.tested > 0 ? 1 : 0, 100 * n.tested / TOTAL) + "%"; fill.style.background = `var(${COLOR[n.verdict][0]})`;
  add(tip, "p", `${n.stage}: ${n.tested.toLocaleString()} of ${TOTAL.toLocaleString()} questions (${(100 * n.tested / TOTAL).toFixed(1)}%). ${n.scope}`);
  add(tip, "b", "The idea"); add(tip, "p", n.summary);
  add(tip, "b", "Experiments"); expTable(tip, n.experiments);
  add(tip, "b", "Final verdict"); add(tip, "p", n.final);
  pathList(tip, "Code", n.code, "No code written yet.");
  pathList(tip, "Saved results", n.results, "No results saved in the project.");
}
// paths are relative to the project root
function pathList(tip, heading, paths, none) {
  add(tip, "b", heading);
  if (!paths.length) return add(tip, "p", none);
  const ul = add(tip, "ul");
  paths.forEach(p => add(add(ul, "li"), "code", p));
}
// full-screen "About this task" panel; a <dialog> closes with Esc by itself
const about = document.getElementById("about"), aboutBody = document.getElementById("aboutbody");
add(aboutBody, "h2", PAGE.title).id = "abouttitle";
add(aboutBody, "p", PAGE.about.line, "line");
const cases = add(aboutBody, "div", null, "cases");
PAGE.about.examples.forEach((ex, i) => {
  const card = add(cases, "section", null, "case");
  add(card, "h3", `Example ${i + 1}: ${ex.title}`);
  const input = add(card, "div", null, "io in");
  add(input, "b", "Input to the model");
  const pics = add(input, "div", null, "pics");
  ex.images.forEach(im => { const f = add(pics, "figure"), img = add(f, "img"); img.src = im.src; img.alt = im.label; add(f, "figcaption", im.label); });
  add(input, "p", ex.question, "q");
  add(card, "div", "↓", "arrow").setAttribute("aria-hidden", "true");
  const output = add(card, "div", null, "io out");
  add(output, "b", "Expected output"); add(output, "p", ex.answer, "a");
});
document.getElementById("aboutopen").onclick = () => about.showModal();
document.getElementById("aboutclose").onclick = () => about.close();
// experiment row: [label, score, reference score, reference name, wins-losses, p, delta override]
function expTable(tip, rows) {
  const t = add(tip, "table", null, "exp"), hr = add(add(t, "thead"), "tr");
  ["Experiment", "Score", "vs", "Δ", "+ / −", "p"].forEach(h => add(hr, "th", h));
  const tb = add(t, "tbody");
  rows.forEach(([label, score, ref, refName, wl, pv, delta]) => {
    const tr = add(tb, "tr"), num = typeof score === "number" && typeof ref === "number";
    const d = delta != null ? delta : num ? (score - ref >= 0 ? "+" : "−") + Math.abs(score - ref).toFixed(1) : "";
    add(tr, "td", label);
    add(tr, "td", typeof score === "number" ? score.toFixed(1) : score, "r");
    const v = add(tr, "td", typeof ref === "number" ? ref.toFixed(1) + " " : "", "r muted"); if (refName) add(v, "small", refName);
    add(tr, "td", d, "r " + (/^\+[0-9.]*[1-9]/.test(d) ? "up" : /^[−-]/.test(d) ? "down" : ""));
    add(tr, "td", wl, "r"); add(tr, "td", pv, "r");
  });
}
function fillEdgeTip(p, n) {
  tip.replaceChildren();
  add(tip, "h3", p.title + " → " + n.title);
  if (n.edge) add(tip, "b", n.edge);
  add(tip, "b", "Why this idea followed"); add(tip, "p", n.edgeWhy || "No explanation written yet.");
}
function placeTip(x, y) {
  const r = tip.getBoundingClientRect(); let l = x + 16, t = y + 16;
  if (l + r.width > innerWidth - 8) l = x - r.width - 16; if (t + r.height > innerHeight - 8) t = innerHeight - r.height - 8;
  tip.style.left = Math.max(8, l) + "px"; tip.style.top = Math.max(8, t) + "px";
}
// A title wider than the node is wrapped onto two lines (the second cut with "…" if still too long).
function titleLines(text, title, max) {
  text.textContent = title;
  if (text.getComputedTextLength() <= max) return 1;
  text.textContent = "";
  const words = title.split(" "), x = text.getAttribute("x"), y = +text.getAttribute("y");
  const one = el("tspan", { x, y:y - 7 }, text), two = el("tspan", { x, y:y + 10 }, text);
  let k = 1;
  for (; k < words.length; k++) { one.textContent = words.slice(0, k + 1).join(" "); if (one.getComputedTextLength() > max) break; }
  one.textContent = words.slice(0, k).join(" ");
  let rest = words.slice(k).join(" ");
  two.textContent = rest;
  while (two.getComputedTextLength() > max && rest.length > 1) { rest = rest.slice(0, -1); two.textContent = rest.trimEnd() + "…"; }
  return 2;
}
// details panel: opens on a click on a node, closes with ×, Esc or a click on the empty canvas
let selected = null;
function openSide(n, g) {
  fillTip(n); sideBody.scrollTop = 0; side.scrollTop = 0; side.classList.add("open");
  if (selected) selected.classList.remove("sel"); selected = g; g.classList.add("sel");
  svg.classList.add("focus"); centerOn(n);
}
// Glide so the node sits in the middle of the canvas left of the details panel, zoomed in if it was small.
let anim = 0;
function centerOn(n) {
  const r = svg.getBoundingClientRect(), free = r.width - side.offsetWidth, vis = free > W ? free : r.width;
  const k = Math.max(r.width / vb.w, Math.min(1.25, vis / (W * 1.6)));
  const to = { x:n.x + W / 2 - vis / 2 / k, y:n.y + H / 2 - r.height / 2 / k, w:r.width / k, h:r.height / k };
  glide(to);
}
function glide(to) {
  const from = { ...vb }, t0 = performance.now(), ms = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 400;
  cancelAnimationFrame(anim);
  const frame = now => { const t = ms ? Math.min(1, Math.max(0, (now - t0) / ms)) : 1, e = 1 - (1 - t) ** 3;
    for (const key in to) vb[key] = from[key] + (to[key] - from[key]) * e;
    apply(); if (t < 1) anim = requestAnimationFrame(frame); };
  anim = requestAnimationFrame(frame);
}
function closeSide() {
  if (!side.classList.contains("open")) return;
  glide(fitted());
  side.classList.remove("open"); svg.classList.remove("focus");
  if (selected) { selected.classList.remove("sel"); selected.focus({ preventScroll:true }); selected = null; }
}
document.getElementById("sideclose").onclick = closeSide;
addEventListener("keydown", e => { if (e.key === "Escape" && !about.open && side.classList.contains("open")) closeSide(); });
const nodes = {};
IDEAS.forEach(n => { const g = el("g", { class:"node", tabindex:0, role:"button", "aria-label":`${n.title}, ${LABEL[n.verdict]}` });
  if (n.best) el("rect", { class:"best-ring", x:n.x - 6, y:n.y - 6, width:W + 12, height:H + 12, rx:14 }, g);
  el("rect", { x:n.x, y:n.y, width:W, height:H, rx:10, fill:`var(${COLOR[n.verdict][1]})`, stroke:`var(${COLOR[n.verdict][0]})` }, g);
  if (n.best) { const tag = el("g", { class:"best-tag" }, g);
    el("rect", { x:n.x + W - 58, y:n.y - 16, width:56, height:20, rx:10 }, tag);
    const tt = el("text", { x:n.x + W - 30, y:n.y - 2, "text-anchor":"middle" }, tag); tt.textContent = "★ BEST"; }
  const lines = titleLines(el("text", { class:"t", x:n.x + 12, y:n.y + 30 }, g), n.title, W - 24);
  el("text", { class:"m", x:n.x + 12, y:n.y + (lines > 1 ? 62 : 52) }, g).textContent = LABEL[n.verdict] + " · " + n.date;
  g.addEventListener("click", () => { if (!moved) openSide(n, g); });
  g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openSide(n, g); } });
  nodes[n.id] = g; });

// zoom and pan through the viewBox
let vb = { x:0, y:0, w:FW, h:FH }, moved = false;
const zl = document.getElementById("zl");
function fitted() { const r = svg.getBoundingClientRect(), top = document.getElementById("top").offsetHeight + 20, bot = 40, side = 60;
  const k = Math.min((r.width - 2 * side) / FW, (r.height - top - bot) / FH, 1.5);
  const w = r.width / k, h = r.height / k;
  return { w, h, x:FW / 2 - w / 2, y:FH / 2 - h / 2 - (top - bot) / 2 / k }; }
function fit() { cancelAnimationFrame(anim); vb = fitted(); vb.base = vb.w; apply(); }
function apply() { svg.setAttribute("viewBox", `${vb.x} ${vb.y} ${vb.w} ${vb.h}`); zl.textContent = Math.round(vb.base / vb.w * 100) + "%"; }
function zoom(f, cx, cy) { cancelAnimationFrame(anim); const nw = Math.min(vb.base * 4, Math.max(vb.base / 4, vb.w * f)), k = nw / vb.w;
  vb.x = cx - (cx - vb.x) * k; vb.y = cy - (cy - vb.y) * k; vb.w = nw; vb.h *= k; apply(); }
const toSvg = (cx, cy) => { const r = svg.getBoundingClientRect(); return [vb.x + (cx - r.left) / r.width * vb.w, vb.y + (cy - r.top) / r.height * vb.h]; };
const mid = () => [vb.x + vb.w / 2, vb.y + vb.h / 2];
document.getElementById("zi").onclick = () => zoom(1 / 1.25, ...mid());
document.getElementById("zo").onclick = () => zoom(1.25, ...mid());
document.getElementById("zr").onclick = fit;
svg.addEventListener("wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 1 / 1.15 : 1.15, ...toSvg(e.clientX, e.clientY)); }, { passive:false });
let drag = null;
svg.addEventListener("pointerdown", e => { cancelAnimationFrame(anim); drag = { x:e.clientX, y:e.clientY, vx:vb.x, vy:vb.y }; moved = false; });
addEventListener("pointermove", e => { if (!drag) return; const r = svg.getBoundingClientRect(), dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 4) { moved = true; svg.classList.add("drag"); tip.style.display = "none"; }
  if (moved) { vb.x = drag.vx - dx / r.width * vb.w; vb.y = drag.vy - dy / r.height * vb.h; apply(); } });
addEventListener("pointerup", () => { drag = null; svg.classList.remove("drag"); setTimeout(() => moved = false, 0); });
svg.addEventListener("click", e => { if (!moved && !e.target.closest(".node")) closeSide(); });
addEventListener("resize", fit);

fit();
