"""INST346 Mini-Project: Network Resilience Simulator (interactive map version)

Same simulation as resilience.py, but instead of a PNG it saves an interactive
web page (map_<GRAPH_TYPE>.html) that opens in your browser. In the page you can:
  - click a router to fail / restore it and watch the shortest path re-route
  - drag routers around to untangle the picture
  - run one random or targeted failure trial at any failure probability
  - run many trials in the browser and compare with the Python results

HOW TO USE: Edit ONLY the values in the SETTINGS block, then run the file.
"""
import json
import webbrowser
from pathlib import Path

import networkx as nx

from resilience import CAMPUS_POS, build_graph, simulate

# ===================== SETTINGS (students edit here) =====================
GRAPH_TYPE = "random"    # "campus", "hub", or "random"
FAIL_PROB  = 0.20        # chance each router fails (0.0 to 1.0)
TRIALS     = 1000        # number of simulated trials
ATTACK_MODE = "random"   # "random" or "targeted"
SEED       = 42          # same seed -> same results
OPEN_BROWSER = True      # True = open the map in your web browser when done
# =========================================================================


def layout(G, kind, seed):
    if kind == "campus" and all(n in CAMPUS_POS for n in G.nodes):
        pos = CAMPUS_POS
    else:
        pos = nx.spring_layout(G, seed=seed)
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    span_x = (max(xs) - min(xs)) or 1
    span_y = (max(ys) - min(ys)) or 1
    return {n: (70 + 860 * (pos[n][0] - min(xs)) / span_x,
                70 + 510 * (max(ys) - pos[n][1]) / span_y) for n in G.nodes}


def build_page(G, src, dst, kind, seed, results):
    pos = layout(G, kind, seed)
    nodes = list(G.nodes)
    index = {n: i for i, n in enumerate(nodes)}
    f, margin, avg_hops, avg_share = results
    data = {
        "kind": kind,
        "nodes": [{"label": str(n), "x": round(pos[n][0], 1), "y": round(pos[n][1], 1),
                   "deg": G.degree(n)} for n in nodes],
        "edges": [[index[u], index[v]] for u, v in G.edges],
        "src": index[src],
        "dst": index[dst],
        "p": FAIL_PROB,
        "mode": ATTACK_MODE,
        "trials": TRIALS,
        "py": {"f": f, "margin": margin,
               "hops": None if avg_hops != avg_hops else avg_hops,   # NaN -> null
               "share": avg_share},
    }
    return HTML_TEMPLATE.replace("__DATA__", json.dumps(data))


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Network Resilience - Interactive Map</title>
<style>
  :root { --ink:#1f2933; --muted:#616e7c; --line:#c9ccd1; --src:#2e9e5b;
          --hub:#2a78d6; --path:#e8833a; --fail:#d64545; --bg:#f5f7fa; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: system-ui, Segoe UI, Arial, sans-serif; color:var(--ink);
         background:var(--bg); display:flex; min-height:100vh; }
  #panel { width:330px; padding:20px; background:white; border-right:1px solid #e4e7eb;
           overflow-y:auto; }
  #main { flex:1; display:flex; flex-direction:column; padding:16px; min-width:0; }
  h1 { font-size:18px; margin:0 0 4px; }
  h2 { font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted);
       margin:22px 0 8px; }
  .sub { color:var(--muted); font-size:13px; margin:0; }
  .row { display:flex; justify-content:space-between; font-size:14px; padding:3px 0; }
  .row b { font-variant-numeric: tabular-nums; }
  label { font-size:14px; display:block; margin:8px 0 4px; }
  select, input[type=number] { width:100%; padding:6px; font-size:14px; border:1px solid #cbd2d9;
           border-radius:6px; }
  input[type=range] { width:100%; }
  button { width:100%; margin-top:8px; padding:8px; font-size:14px; border-radius:6px;
           border:1px solid #cbd2d9; background:#fff; cursor:pointer; }
  button.primary { background:var(--hub); color:white; border-color:var(--hub); }
  button:hover { filter:brightness(.95); }
  #status { margin-top:10px; padding:10px 12px; border-radius:8px; font-size:14px;
            font-weight:600; }
  #status.ok { background:#e3f9e5; color:#1f6f3b; }
  #status.bad { background:#ffe3e3; color:#9b1c1c; }
  .legend { display:flex; flex-wrap:wrap; gap:14px; font-size:13px; color:var(--muted);
            margin-bottom:8px; }
  .legend span { display:inline-flex; align-items:center; gap:6px; }
  .dot { width:13px; height:13px; border-radius:50%; border:1.5px solid var(--ink);
         display:inline-block; }
  .dash { width:22px; border-top:3px dashed var(--path); display:inline-block; }
  #svgwrap { background:white; border:1px solid #e4e7eb; border-radius:10px;
             position:relative; aspect-ratio:1000 / 650; max-height:calc(100vh - 80px); }
  svg { width:100%; height:100%; display:block; user-select:none; }
  .node { cursor:pointer; }
  .node text { font-size:15px; font-weight:600; pointer-events:none; text-anchor:middle;
               dominant-baseline:central; }
  #tip { position:absolute; pointer-events:none; background:var(--ink); color:white;
         font-size:12px; padding:6px 8px; border-radius:6px; display:none; white-space:nowrap; }
  .hint { font-size:12px; color:var(--muted); margin-top:6px; }
</style>
</head>
<body>
<div id="panel">
  <h1>Network Resilience Simulator</h1>
  <p class="sub" id="graphinfo"></p>

  <h2>Current network</h2>
  <div id="status"></div>
  <div class="row"><span>Failed routers</span><b id="nfailed"></b></div>
  <div class="row"><span>Hop count</span><b id="hops"></b></div>
  <div class="row"><span>Largest group share</span><b id="share"></b></div>
  <p class="hint">Click a router to fail or restore it. Drag routers to move them.</p>
  <button id="spread">Spread out routers</button>

  <h2>Failure trial</h2>
  <label for="mode">Attack mode</label>
  <select id="mode">
    <option value="random">random - each router fails with chance p</option>
    <option value="targeted">targeted - remove busiest routers first</option>
  </select>
  <label for="p">Failure probability p = <b id="pval"></b></label>
  <input type="range" id="p" min="0" max="1" step="0.01">
  <button class="primary" id="trial">Run one trial</button>
  <button id="reset">Restore all routers</button>

  <h2>Many trials (in browser)</h2>
  <label for="ntrials">Number of trials</label>
  <input type="number" id="ntrials" min="1" max="100000">
  <button id="sim">Simulate</button>
  <div id="simout"></div>

  <h2>Python results</h2>
  <div id="pyout"></div>
  <p class="hint">From resilience.py's simulate() with the SETTINGS values. Browser results use a
  different random number generator, so they will be close but not identical.</p>
</div>

<div id="main">
  <div class="legend">
    <span><i class="dot" style="background:var(--src)"></i>source / destination</span>
    <span><i class="dot" style="background:var(--hub)"></i>busiest router(s)</span>
    <span><i class="dot" style="background:white"></i>router</span>
    <span><i class="dot" style="background:#e4e7eb;border-color:var(--fail)"></i>failed</span>
    <span><i class="dash"></i>shortest path</span>
  </div>
  <div id="svgwrap">
    <svg id="svg" viewBox="0 0 1000 650" preserveAspectRatio="xMidYMid meet">
      <g id="edges"></g><g id="pathg"></g><g id="nodesg"></g>
    </svg>
    <div id="tip"></div>
  </div>
</div>

<script>
const DATA = __DATA__;
const N = DATA.nodes.length, SRC = DATA.src, DST = DATA.dst;
const NS = "http://www.w3.org/2000/svg";
const adj = Array.from({length: N}, () => []);
DATA.edges.forEach(([u, v]) => { adj[u].push(v); adj[v].push(u); });
const topDeg = Math.max(...DATA.nodes.map(n => n.deg));
const others = [...Array(N).keys()].filter(i => i !== SRC && i !== DST);
const ranked = [...others].sort((a, b) => (DATA.nodes[b].deg - DATA.nodes[a].deg) ||
  (DATA.nodes[a].label < DATA.nodes[b].label ? -1 : DATA.nodes[a].label > DATA.nodes[b].label ? 1 : 0));
let failed = new Set();

const $ = id => document.getElementById(id);
const radius = i => 15 + 2.5 * DATA.nodes[i].deg;

// ---------- graph algorithms on surviving routers ----------
function bfs(start, dead) {
  const prev = new Array(N).fill(-2); prev[start] = -1;
  const q = [start];
  for (let h = 0; h < q.length; h++)
    for (const v of adj[q[h]])
      if (prev[v] === -2 && !dead.has(v)) { prev[v] = q[h]; q.push(v); }
  return {prev, reached: q};
}
function shortestPath(dead) {
  const {prev} = bfs(SRC, dead);
  if (prev[DST] === -2) return null;
  const path = [];
  for (let v = DST; v !== -1; v = prev[v]) path.push(v);
  return path.reverse();
}
function largestShare(dead) {
  const seen = new Set(dead); let best = 0, alive = N - dead.size;
  for (let i = 0; i < N; i++) if (!seen.has(i)) {
    const {reached} = bfs(i, dead); reached.forEach(v => seen.add(v));
    best = Math.max(best, reached.length);
  }
  return alive ? best / alive : 0;
}
function pickFailures(p, mode) {
  if (mode === "random") return new Set(others.filter(() => Math.random() < p));
  return new Set(ranked.slice(0, Math.floor(p * others.length)));
}

// ---------- drawing ----------
const edgeEls = DATA.edges.map(() => $("edges").appendChild(document.createElementNS(NS, "line")));
const nodeEls = DATA.nodes.map((n, i) => {
  const g = document.createElementNS(NS, "g"); g.setAttribute("class", "node");
  const c = document.createElementNS(NS, "circle"); c.setAttribute("r", radius(i));
  const x = document.createElementNS(NS, "path"); x.setAttribute("stroke", "var(--fail)");
  x.setAttribute("stroke-width", 2.5); x.setAttribute("stroke-linecap", "round");
  const t = document.createElementNS(NS, "text"); t.textContent = n.label;
  g.append(c, x, t); $("nodesg").appendChild(g);
  return {g, c, x, t};
});

function render() {
  const P = DATA.nodes;
  const path = shortestPath(failed);
  const onPath = new Set();
  if (path) for (let k = 0; k + 1 < path.length; k++) onPath.add(path[k] + "-" + path[k + 1]);

  DATA.edges.forEach(([u, v], k) => {
    const e = edgeEls[k], dead = failed.has(u) || failed.has(v);
    e.setAttribute("x1", P[u].x); e.setAttribute("y1", P[u].y);
    e.setAttribute("x2", P[v].x); e.setAttribute("y2", P[v].y);
    e.setAttribute("stroke", dead ? "#e4e7eb" : "var(--line)");
    e.setAttribute("stroke-width", 1.6);
    e.setAttribute("stroke-dasharray", dead ? "3 5" : "");
  });

  const pg = $("pathg"); pg.innerHTML = "";
  if (path) for (let k = 0; k + 1 < path.length; k++) {
    const a = P[path[k]], b = P[path[k + 1]], l = document.createElementNS(NS, "line");
    l.setAttribute("x1", a.x); l.setAttribute("y1", a.y);
    l.setAttribute("x2", b.x); l.setAttribute("y2", b.y);
    l.setAttribute("stroke", "var(--path)"); l.setAttribute("stroke-width", 4);
    l.setAttribute("stroke-dasharray", "10 6"); pg.appendChild(l);
  }

  P.forEach((n, i) => {
    const {g, c, x, t} = nodeEls[i], dead = failed.has(i), r = radius(i) * 0.5;
    g.setAttribute("transform", `translate(${n.x},${n.y})`);
    const fill = dead ? "#e4e7eb" : (i === SRC || i === DST) ? "var(--src)"
               : n.deg === topDeg ? "var(--hub)" : "white";
    c.setAttribute("fill", fill);
    c.setAttribute("stroke", dead ? "var(--fail)" : "var(--ink)");
    c.setAttribute("stroke-width", 1.8);
    x.setAttribute("d", dead ? `M${-r},${-r}L${r},${r}M${r},${-r}L${-r},${r}` : "");
    t.setAttribute("fill", dead ? "#9aa5b1" : (fill === "white" ? "var(--ink)" : "white"));
  });

  const s = $("status"), a = P[SRC].label, b = P[DST].label;
  s.className = path ? "ok" : "bad";
  s.textContent = path ? `${a} can reach ${b}` : `${a} is cut off from ${b}`;
  $("nfailed").textContent = `${failed.size} of ${others.length}`;
  $("hops").textContent = path ? path.length - 1 : "no path";
  $("share").textContent = largestShare(failed).toFixed(3);
}

// ---------- interaction: click to fail, drag to move ----------
const svg = $("svg"), tip = $("tip");
let drag = null;
function svgPoint(ev) {
  const pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY;
  return pt.matrixTransform(svg.getScreenCTM().inverse());
}
nodeEls.forEach(({g}, i) => {
  g.addEventListener("pointerdown", ev => {
    drag = {i, start: svgPoint(ev), moved: false}; g.setPointerCapture(ev.pointerId);
  });
  g.addEventListener("pointermove", ev => {
    const n = DATA.nodes[i], role = i === SRC ? " (source)" : i === DST ? " (destination)"
            : n.deg === topDeg ? " (busiest)" : "";
    tip.style.display = "block";
    tip.textContent = `Router ${n.label}${role} - ${n.deg} links${failed.has(i) ? " - FAILED" : ""}`;
    const box = $("svgwrap").getBoundingClientRect();
    tip.style.left = (ev.clientX - box.left + 14) + "px";
    tip.style.top = (ev.clientY - box.top + 14) + "px";
    if (!drag || drag.i !== i) return;
    const p = svgPoint(ev);
    if (!drag.moved && Math.hypot(p.x - drag.start.x, p.y - drag.start.y) < 4) return;
    drag.moved = true;
    n.x = Math.max(20, Math.min(980, p.x)); n.y = Math.max(20, Math.min(630, p.y));
    render();
  });
  g.addEventListener("pointerup", () => {
    if (drag && !drag.moved && i !== SRC && i !== DST) {
      failed.has(i) ? failed.delete(i) : failed.add(i); render();
    }
    drag = null;
  });
  g.addEventListener("pointerleave", () => { tip.style.display = "none"; });
});

// ---------- controls ----------
$("graphinfo").textContent = `Graph: ${DATA.kind} - ${N} routers, ${DATA.edges.length} links. ` +
  `Source ${DATA.nodes[SRC].label}, destination ${DATA.nodes[DST].label}.`;
$("mode").value = DATA.mode;
$("p").value = DATA.p; $("pval").textContent = (+DATA.p).toFixed(2);
$("p").addEventListener("input", () => { $("pval").textContent = (+$("p").value).toFixed(2); });
$("ntrials").value = DATA.trials;
$("trial").addEventListener("click", () => { failed = pickFailures(+$("p").value, $("mode").value); render(); });
$("reset").addEventListener("click", () => { failed = new Set(); render(); });

// Force layout: routers repel each other, links pull their ends together.
// Each frame the drawing is stretched to fill the map area.
let spreading = false;
function fitToBox() {
  const xs = DATA.nodes.map(n => n.x), ys = DATA.nodes.map(n => n.y);
  const x0 = Math.min(...xs), y0 = Math.min(...ys);
  const sx = (Math.max(...xs) - x0) || 1, sy = (Math.max(...ys) - y0) || 1;
  DATA.nodes.forEach(n => { n.x = 60 + 880 * (n.x - x0) / sx; n.y = 55 + 540 * (n.y - y0) / sy; });
}
$("spread").addEventListener("click", () => {
  if (spreading) return;
  spreading = true;
  const P = DATA.nodes, k = Math.sqrt(880 * 540 / N), steps = 200;
  let step = 0;
  (function frame() {
    for (let rep = 0; rep < 2 && step < steps; rep++, step++) {
      const temp = 40 * (1 - step / steps) + 1;
      const dx = new Array(N).fill(0), dy = new Array(N).fill(0);
      for (let i = 0; i < N; i++) for (let j = i + 1; j < N; j++) {
        let ex = P[i].x - P[j].x, ey = P[i].y - P[j].y, d = Math.hypot(ex, ey);
        if (d < 0.01) { ex = (i - j) * 0.1; ey = 0.1; d = Math.hypot(ex, ey); }
        const f = k * k / d / d;
        dx[i] += ex * f; dy[i] += ey * f; dx[j] -= ex * f; dy[j] -= ey * f;
      }
      DATA.edges.forEach(([u, v]) => {
        const ex = P[u].x - P[v].x, ey = P[u].y - P[v].y, f = Math.hypot(ex, ey) / k;
        dx[u] -= ex * f; dy[u] -= ey * f; dx[v] += ex * f; dy[v] += ey * f;
      });
      for (let i = 0; i < N; i++) {
        const d = Math.hypot(dx[i], dy[i]) || 1, m = Math.min(d, temp);
        P[i].x += dx[i] / d * m; P[i].y += dy[i] / d * m;
      }
      fitToBox();
    }
    render();
    if (step < steps) requestAnimationFrame(frame); else spreading = false;
  })();
});

const row = (k, v) => `<div class="row"><span>${k}</span><b>${v}</b></div>`;
function statsHTML(f, margin, hops, share) {
  return row("P(source reaches dest)", `${f.toFixed(3)} &plusmn; ${margin.toFixed(3)}`) +
         row("Avg hops when connected", hops == null ? "n/a" : hops.toFixed(2)) +
         row("Avg largest group share", share.toFixed(3));
}
$("sim").addEventListener("click", () => {
  const p = +$("p").value, mode = $("mode").value;
  const T = Math.max(1, Math.min(100000, Math.round(+$("ntrials").value) || 1));
  let ok = 0, hopSum = 0, shareSum = 0;
  for (let k = 0; k < T; k++) {
    const dead = pickFailures(p, mode), path = shortestPath(dead);
    shareSum += largestShare(dead);
    if (path) { ok++; hopSum += path.length - 1; }
  }
  const f = ok / T;
  $("simout").innerHTML = `<p class="hint">mode=${mode}, p=${p.toFixed(2)}, trials=${T}</p>` +
    statsHTML(f, 1.96 * Math.sqrt(f * (1 - f) / T), ok ? hopSum / ok : null, shareSum / T);
});
$("pyout").innerHTML = `<p class="hint">mode=${DATA.mode}, p=${DATA.p}, trials=${DATA.trials}</p>` +
  statsHTML(DATA.py.f, DATA.py.margin, DATA.py.hops, DATA.py.share);

render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    G, SRC, DST = build_graph(GRAPH_TYPE, SEED)
    print(f"Graph: {GRAPH_TYPE} | nodes={G.number_of_nodes()} edges={G.number_of_edges()}")
    results = simulate(G, SRC, DST, FAIL_PROB, ATTACK_MODE, TRIALS, SEED)
    f, m, h, share = results
    print(f"Mode={ATTACK_MODE}, p={FAIL_PROB}, trials={TRIALS}")
    print(f"Probability {SRC} can reach {DST}: {f:.3f}  (about +/- {m:.3f})")
    print(f"Average hop count when a path exists: {h:.2f}")
    print(f"Average share of surviving routers in largest group: {share:.3f}")
    filename = Path(__file__).with_name(f"map_{GRAPH_TYPE}.html")
    filename.write_text(build_page(G, SRC, DST, GRAPH_TYPE, SEED, results), encoding="utf-8")
    print(f"Saved interactive map to {filename.name}")
    if OPEN_BROWSER:
        webbrowser.open(filename.resolve().as_uri())
