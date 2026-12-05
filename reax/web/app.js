const paths = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  artifacts: '<path d="M21 8v8a2 2 0 0 1-1 1.7l-7 4a2 2 0 0 1-2 0l-7-4A2 2 0 0 1 3 16V8a2 2 0 0 1 1-1.7l7-4a2 2 0 0 1 2 0l7 4A2 2 0 0 1 21 8Z"/><path d="m3.3 7 8.7 5 8.7-5M12 12v10m-4.5-17.5 9 5.2"/>',
  evidence: '<path d="M6 4h12a2 2 0 0 1 2 2v14H6a2 2 0 0 1 0-4h14M4 18V6a2 2 0 0 1 2-2m3 5h6m-6 3h4"/>',
  benchmarks: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  experiments: '<path d="M9 3h6m-5 0v7l-5 8a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-8V3M8 15h8"/>',
  reports: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8m-8 4h6"/>',
  documentation: '<path d="M12 7c-3-3-6-3-9-2v14c3-1 6-1 9 2 3-3 6-3 9-2V5c-3-1-6-1-9 2Zm0 0v14"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  arrow: '<path d="M4 12h15m-6-6 6 6-6 6"/>',
  chevron: '<path d="m9 6 6 6-6 6"/>',
  code: '<path d="m8 6-6 6 6 6m8-12 6 6-6 6m-3-16-2 20"/>',
  terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 8 4 4-4 4m7 0h3"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M5 16v4h14v-4"/>',
  compare: '<path d="M4 7h15m-4-4 4 4-4 4M20 17H5m4-4-4 4 4 4"/>',
};
const icon = (name, size = 17) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths[name]}</svg>`;
const groups = {
  Workspace: { overview: "Overview", artifacts: "Artifacts", evidence: "Evidence library" },
  Research: { benchmarks: "Benchmarks", experiments: "Experiments", reports: "Reports" },
  Resources: { documentation: "Documentation" },
};
const labels = Object.assign({}, ...Object.values(groups));
const $ = (selector) => document.querySelector(selector);
const main = $("#main");
const dialog = $("#dialog");
const content = $("#dialog-content");
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[c]);
const pct = (value) => value == null ? "—" : `${(value * 100).toFixed(1)}%`;
const url = (path, params) => `${path}?${new URLSearchParams(params)}`;
let data, chartObserver, toastTimer;

async function request(path, options) {
  const response = await fetch(path, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed (${response.status})`);
  return result;
}

const post = (path, body) => request(path, {
  method: "POST", headers: {"Content-Type": "application/json", "X-Reax-Request": "1"}, body: JSON.stringify(body),
});

function route() {
  const name = location.hash.slice(1);
  return Object.hasOwn(labels, name) ? name : "overview";
}

function navigation(page) {
  $("#crumb").textContent = labels[page];
  $("#nav").innerHTML = Object.entries(groups).map(([group, entries]) =>
    `<section class="nav-group"><h2>${group}</h2>${Object.entries(entries).map(([name, label]) =>
      `<a href="#${name}" class="nav-link${name === page ? " active" : ""}" ${name === page ? 'aria-current="page"' : ""}>${icon(name)}${label}</a>`).join("")}</section>`).join("");
}

const button = (label, glyph, attributes = "") => `<button class="button" ${attributes}>${glyph ? icon(glyph, 15) : ""}${label}</button>`;
const link = (label, href, glyph, extra = "") => `<a class="button" href="${esc(href)}" ${extra}>${glyph ? icon(glyph, 15) : ""}${label}</a>`;
const title = (name, description) => `<div class="page-title"><h1>${name}</h1><p>${description}</p></div>`;
const empty = (message) => `<div class="empty">${message}</div>`;
const downloadReport = () => link("Export report", "/api/report", "download", "download");

function artifactTable(rows) {
  if (!rows.length) return empty("No artifacts match these filters.");
  return `<div class="table-frame"><div class="table-scroll"><table><thead><tr>
    <th>Artifact</th><th>Version</th><th>Format</th><th>Architecture</th><th>Provenance</th><th aria-label="Actions"></th>
    </tr></thead><tbody>${rows.map((row) => `<tr>
      <td><button class="name-button" data-artifact="${row.id}"><span class="art-icon ${row.format === "ELF" ? "elf" : ""}">${icon(row.format === "ELF" ? "terminal" : "code", 14)}</span>${esc(row.name)}</button></td>
      <td class="mono">${esc(row.version)}</td><td><span class="pill ${row.format === "ELF" ? "elf" : ""}">${esc(row.format)}</span></td>
      <td class="mono">${esc(row.architecture)}</td><td><span class="pill ${row.origin === "Open source" ? "open" : "origin"}">${esc(row.origin)}</span></td>
      <td class="cell-action"><button class="row-arrow" data-artifact="${row.id}" aria-label="Open ${esc(row.name)} ${esc(row.version)}">${icon("chevron", 15)}</button></td></tr>`).join("")}
    </tbody></table></div><div class="table-foot">${rows.length} ${rows.length === 1 ? "artifact" : "artifacts"} · SHA-256 verified</div></div>`;
}

function overview() {
  const formatCount = new Set(data.artifacts.map((row) => row.format)).size;
  const stats = [
    ["artifacts", "Reference artifacts", data.artifacts.length, `${formatCount} formats in the corpus`, ""],
    ["evidence", "Evidence records", data.evidence.length, "Inventory & source citations", "cyan"],
    ["benchmarks", "Benchmark suites", data.suites.length, "Development & evaluation", "lilac"],
    ["experiments", "Experiment runs", data.runs.length, data.runs.length ? "Scored result receipts" : "Awaiting first submission", "green"],
  ];
  return `<section class="hero">
    <div class="hero-copy"><div class="hero-eyebrow">Research workspace</div><h1>Program analysis<br>with evidence</h1>
    <p>Inspect authorized software and measure how accurately AI agents understand it.</p>
    ${link("Explore artifacts", "#artifacts", "arrow")}</div>
    <canvas class="pipeline" id="pipeline" aria-label="Analysis pipeline diagram showing artifact formats feeding static analysis, then evidence and benchmark suites" role="img"></canvas>
  </section>
  <div class="stats">${stats.map(([type, label, count, detail, tone]) =>
    `<a class="stat" href="#${type}"><div class="stat-top"><span class="stat-label">${label}</span><span class="stat-icon ${tone}">${icon(type, 16)}</span></div>
    <strong>${String(count).padStart(2, "0")}</strong><small>${detail}</small></a>`).join("")}</div>
  <section><div class="section-head"><div><h2>Reference artifacts</h2><p>Versioned software with verifiable source and provenance.</p></div>
  ${link("View all artifacts", "#artifacts", "arrow")}</div>${artifactTable(data.artifacts.slice(0, 5))}</section>`;
}

function drawPipeline(canvas) {
  const rect = canvas.getBoundingClientRect();
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * scale);
  canvas.height = Math.round(rect.height * scale);
  if (!rect.width || !rect.height) return;
  const c = canvas.getContext("2d");
  c.scale(scale, scale);
  const w = rect.width, h = rect.height;
  const x = (n) => n * w / 560, y = (n) => n * h / 249;
  const glow = c.createRadialGradient(x(327), y(126), 0, x(327), y(126), x(230));
  glow.addColorStop(0, "#6730397a");
  glow.addColorStop(.54, "#40273769");
  glow.addColorStop(1, "#211c2b00");
  c.fillStyle = glow;
  c.fillRect(0, 0, w, h);
  for (let i = 9; i < w; i += 15) {
    for (let j = 10; j < h; j += 15) {
      c.fillStyle = `rgba(163, 133, 154, ${Math.min(i / w, .4) * .54})`;
      c.fillRect(i, j, 1, 1);
    }
  }

  function wire(points, stroke, dashed = false) {
    c.strokeStyle = stroke;
    c.lineWidth = 1;
    c.setLineDash(dashed ? [3, 5] : []);
    c.beginPath();
    points.forEach(([a, b], i) => i ? c.lineTo(x(a), y(b)) : c.moveTo(x(a), y(b)));
    c.stroke();
    c.setLineDash([]);
  }

  function frame(a, b, width, height, fill, border) {
    c.beginPath();
    c.roundRect(x(a), y(b), x(width), y(height), 5);
    c.fillStyle = fill;
    c.fill();
    c.strokeStyle = border;
    c.stroke();
  }

  function text(label, a, b, color, size = 10, align = "left") {
    c.font = `600 ${size}px monospace`;
    c.textAlign = align;
    c.fillStyle = color;
    c.fillText(label, x(a), y(b));
  }

  function point(a, b, color) {
    c.beginPath();
    c.fillStyle = color;
    c.arc(x(a), y(b), 2.5, 0, Math.PI * 2);
    c.fill();
  }

  const offsets = [0, 9, 18];
  for (const offset of offsets) {
    wire([[25, 57 + offset], [106, 57 + offset], [125, 76 + offset], [220, 76 + offset]], "#75485370", true);
    wire([[324, 58 - offset], [390, 58 - offset], [412, 36 - offset], [542, 36 - offset]], "#78444d60", true);
    wire([[37, 197 + offset], [164, 197 + offset], [188, 173 + offset], [226, 173 + offset]], "#88535a61", true);
    wire([[338, 189 + offset], [395, 189 + offset], [421, 215 + offset], [539, 215 + offset]], "#78444d65", true);
  }
  wire([[173, 98], [200, 98], [216, 114], [248, 114]], "#ad626b");
  wire([[173, 154], [200, 154], [216, 138], [248, 138]], "#ad626b");
  wire([[342, 114], [370, 114], [386, 98], [417, 98]], "#dc796f");
  wire([[342, 138], [370, 138], [386, 154], [417, 154]], "#dc796f");

  frame(232, 65, 126, 118, "#49263220", "#73424d8a");
  frame(239, 72, 112, 104, "#4a27302e", "#8d4a538a");
  frame(248, 81, 94, 86, "#31202c", "#e36c64");
  for (const a of [261, 272, 283, 294, 305, 316, 327]) {
    wire([[a, 75], [a, 81]], "#c07179");
    wire([[a, 167], [a, 173]], "#c07179");
  }
  wire([[285, 103], [277, 112], [285, 121]], "#fb8071");
  wire([[305, 103], [313, 112], [305, 121]], "#fb8071");
  wire([[299, 102], [291, 122]], "#fb8071");
  text("STATIC ENGINE", 295, 148, "#ffc5bb", w < 420 ? 7 : 9, "center");

  const formats = [...new Set(data.artifacts.map((item) => item.format))];
  const nodes = [
    [69, 82, formats[0]?.toUpperCase() || "SOURCE", "#b9bfe5"],
    [69, 138, formats[1]?.toUpperCase() || "BINARY", "#cfb7df"],
    [417, 82, "EVIDENCE", "#ffb6ab"],
    [417, 138, "BENCHMARKS", "#ffb6ab"],
  ];
  for (const [a, b, label, color] of nodes) {
    frame(a, b, 104, 32, "#231e2b", "#67404e");
    point(a + 11, b + 16, color);
    text(label, a + 20, b + 19, color, w < 440 ? 8 : 9);
  }
  for (const [a, b] of [[200, 98], [216, 138], [386, 98], [370, 138]]) point(a, b, "#ff877b");
  text("ANALYSIS PIPELINE", 521, 31, "#a895a6", 9, "right");
}

function artifacts() {
  const formats = [...new Set(data.artifacts.map((row) => row.format))];
  return `${title("Reference artifacts", "Inspect static metadata, source structure and changes between reference versions.")}
    <div class="toolbar">
      <label class="field">Search artifacts<input id="artifact-search" type="search" placeholder="Name, ID or provenance"></label>
      <label class="field">Format<select id="artifact-format"><option value="">All formats</option>${formats.map((item) => `<option>${esc(item)}</option>`).join("")}</select></label>
      ${button("Compare versions", "compare", 'id="compare-button"')}
    </div><div id="artifact-rows">${artifactTable(data.artifacts)}</div>`;
}

function evidencePage() {
  return `${title("Evidence library", "Search structured records and add local research notes.")}
    <div class="toolbar"><label class="field">Search evidence<input type="search" id="evidence-search" placeholder="Label, artifact or note"></label></div>
    <div class="table-frame" id="evidence-rows">${evidenceRows(data.evidence)}</div>`;
}

function evidenceRows(rows) {
  return rows.length ? rows.map((row) => `<div class="evidence-item"><div>
    <button class="name-button" data-evidence="${esc(row.id)}">${icon("evidence", 15)}${esc(row.label)}</button>
    <small class="mono">${esc(row.id)}${row.note ? " · Note saved" : ""}</small></div>
    <button class="row-arrow" data-evidence="${esc(row.id)}" aria-label="Open ${esc(row.label)}">${icon("chevron", 15)}</button></div>`).join("") :
    empty("No evidence matches your search.");
}

function benchmarks() {
  return `${title("Benchmark suites", "Export a blinded packet, collect an agent’s answers and score the submission against reviewed evidence.")}
    <div class="stack">${data.suites.map((suite) => `<section class="box suite-row"><div>
      <span class="pill ${suite.split === "Evaluation" ? "purple" : "origin"}">${esc(suite.split)}</span>
      <h2 class="suite-title">${esc(suite.name)}</h2><p>${esc(suite.description)} · ${suite.questions} questions</p></div>
      <div class="suite-actions">${button("Preview", "benchmarks", `data-packet="${suite.id}"`)}
      ${link("Download packet", url("/api/packet", {suite: suite.id}), "download", `download="${suite.id}.json"`)}</div></section>`).join("")}
      <section class="box"><h2>Score a run</h2><p>Import one structured answer file from Codex, Claude Code or another agent.</p>
        ${button("Import submission", "plus", 'data-submit')}</section></div>`;
}

function experiments() {
  const groups = new Map();
  for (const run of data.runs) {
    const key = [run.suite, run.packet_sha256, run.scorer].join("|");
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(run);
  }
  return `${title("Experiments", "Review measured agent results grouped by matching benchmark packet and scorer.")}
    <div class="toolbar">${button("Import submission", "plus", 'data-submit')}${downloadReport()}</div>
    ${groups.size ? `<div class="stack">${[...groups.values()].map((runs) => `<div class="table-frame">
      <div class="evidence-item"><strong>${esc(data.suites.find((suite) => suite.id === runs[0].suite)?.name || runs[0].suite)}</strong><small class="mono">${esc(runs[0].packet_sha256.slice(0, 12))} · ${esc(runs[0].scorer)}</small></div>
      <div class="table-scroll"><table><thead><tr><th>Agent / model</th><th>Accuracy</th><th>Coverage</th><th>Grounded precision</th><th>Unsupported claim rate</th></tr></thead>
      <tbody>${runs.map((run) => `<tr><td><button class="name-button" data-run="${run.id}">${esc(run.agent)} / ${esc(run.model)}</button></td>
        <td>${pct(run.metrics.accuracy)}</td><td>${pct(run.metrics.coverage)}</td><td>${pct(run.metrics.grounded_precision)}</td>
        <td>${pct(run.metrics.unsupported_claim_rate)}</td></tr>`).join("")}</tbody></table></div></div>`).join("")}</div>` :
      `<div class="table-frame">${empty("No scored runs yet. Download a benchmark packet to collect the first submission.")}</div>`}`;
}

function reportsPage() {
  return `${title("Reports", "Generate a Markdown report from the current local research workspace.")}
    <section class="box"><h2>Technical report</h2><p>Includes the verified reference inventory, SHA-256 digests and metrics for ${data.runs.length} recorded run${data.runs.length === 1 ? "" : "s"}.</p>${downloadReport()}</section>`;
}

function documentation() {
  return `${title("Documentation", "Capabilities and conventions for this release.")}
    <div class="stack">
    <section class="box"><h2>Static analysis</h2><p>Reference bytes are verified before bounded, isolated-process inspection. Uploaded artifacts are inspected on demand and discarded.</p>
    <p>ELF, PE and thin Mach-O include selected native dependency declarations. Python source includes static imports and syntactic calls. .NET is identified from a PE directory. Java, WebAssembly and universal Mach-O provide limited metadata. Electron support is limited to package manifests.</p></section>
    <section class="box"><h2>Measurement</h2><p>Accuracy is correct values divided by all questions. Coverage is attempted answers divided by all questions. Grounded precision is correct, supported answers divided by attempts. Unsupported claim rate counts incorrect or ungrounded attempts.</p>
    <p>Only compare runs from the same packet and scorer. Record agent, model, and configuration and use a separate workspace for blinded scoring.</p></section>
    <section class="box"><h2>MCP and CLI</h2><p>Register the read-only stdio server with your research client.</p><pre class="diff">python -m reax connect-codex</pre><p>Use <code>python -m reax decompile --help</code> to recover supported ELF, Windows PE and WebAssembly functions as C.</p><p>Run <code>python -m reax --help</code> for local commands.</p></section></div>`;
}

const views = {overview, artifacts, evidence: evidencePage, benchmarks, experiments, reports: reportsPage, documentation};

function render() {
  const page = route();
  navigation(page);
  chartObserver?.disconnect();
  if (!data) return;
  main.innerHTML = views[page]();
  const canvas = $("#pipeline");
  if (canvas) {
    chartObserver = new ResizeObserver(() => drawPipeline(canvas));
    chartObserver.observe(canvas);
  }
  if (page === "artifacts") {
    const filter = () => {
      const term = $("#artifact-search").value.toLowerCase();
      const format = $("#artifact-format").value;
      $("#artifact-rows").innerHTML = artifactTable(data.artifacts.filter((row) =>
        (!format || row.format === format) && [row.name, row.id, row.version, row.origin].join(" ").toLowerCase().includes(term)));
    };
    $("#artifact-search").addEventListener("input", filter);
    $("#artifact-format").addEventListener("change", filter);
  }
  if (page === "evidence") $("#evidence-search").addEventListener("input", (event) => {
    const term = event.target.value.toLowerCase();
    $("#evidence-rows").innerHTML = evidenceRows(data.evidence.filter((row) =>
      [row.label, row.id, row.excerpt, row.note].join(" ").toLowerCase().includes(term)));
  });
}

function openDialog(titleText, html) {
  $("#dialog-title").textContent = titleText;
  content.innerHTML = html;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}

function notify(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.hidden = true; }, 3200);
}

const fields = (pairs) => `<dl class="kv">${pairs.map(([label, value]) => `<dt>${esc(label)}</dt><dd>${esc(value)}</dd>`).join("")}</dl>`;
const pre = (value) => `<pre class="diff">${esc(value)}</pre>`;

function inventory(row) {
  return fields([["File", row.file], ["Format", row.format], ["Architecture", row.architecture],
    ["Size", `${row.bytes.toLocaleString()} bytes`], ["SHA-256", row.sha256],
    ...(row.license ? [["License", row.license]] : []), ...Object.entries(row.metadata),
    ["Dependencies", row.dependencies == null ? "Unavailable for this adapter" : row.dependencies.join(", ") || "None declared"]]);
}

function architecture(row) {
  const sourceSymbols = data.evidence.filter((item) => item.artifact === row.id && item.excerpt);
  const edges = row.id === "orbit-10" ? [["main", "normalize_phase"]] : row.edges;
  return `<h3>Source architecture</h3><div class="architecture">${edges.length ?
    edges.map(([a, b]) => `<div class="edge"><span>${esc(a)}</span>${icon("arrow", 14)}<span>${esc(b)}</span></div>`).join("") : ""}
    <div class="split-actions">${sourceSymbols.map((item) => `<button class="button part" data-evidence="${esc(item.id)}">${esc(item.label)}</button>`).join("")}</div>
    <small class="subtle-text">${row.format === "Python" ? "Arrows show syntactic calls to definitions in this file." : "Source-reviewed calls for the pinned Orbit CLI build."}</small></div>`;
}

function artifactDialog(id) {
  const row = data.artifacts.find((item) => item.id === id);
  openDialog(`${row.name} · ${row.version}`, `<p>${esc(row.description)}</p>${inventory(row)}${architecture(row)}
    <div class="split-actions bottom-actions">${button("View source", "code", `data-source="${id}"`)}
    ${row.source_url ? link("Upstream source", row.source_url, "arrow", 'target="_blank" rel="noopener noreferrer"') : ""}
    ${data.artifacts.some((item) => item.name === row.name && item.id !== id) ? button("Compare versions", "compare", `data-compare="${id}"`) : ""}</div>`);
}

function evidenceDialog(id) {
  const row = data.evidence.find((item) => item.id === id);
  openDialog(row.label, `<p class="mono">${esc(id)}</p>
    ${row.excerpt ? fields([["Source lines", `${row.line_start}–${row.line_end}`], ["Source SHA-256", row.source_sha256]]) + pre(row.excerpt)
      : fields([["Artifact SHA-256", row.sha256], ...Object.entries(row.metadata), ["Dependencies", row.dependencies?.join(", ") || "—"]])}
    <form class="stack bottom-actions" id="note-form"><label class="field">Local note<textarea name="note" maxlength="2000">${esc(row.note)}</textarea></label>
      <div class="split-actions"><button class="button primary">Save note</button><span class="error" role="alert"></span></div></form>`);
  submit($("#note-form"), async (form) => {
    const result = await post("/api/notes", {id, note: new FormData(form).get("note")});
    row.note = result.note;
    if (route() === "evidence") render();
    notify("Note saved");
  });
}

function compareDialog(id) {
  const counts = data.artifacts.reduce((map, row) => map.set(row.name, (map.get(row.name) || 0) + 1), new Map());
  const names = [...counts].filter(([, count]) => count > 1).map(([name]) => name);
  const name = data.artifacts.find((item) => item.id === id)?.name || names[0];
  openDialog("Compare reference versions", `<form class="toolbar" id="compare-form">
    <label class="field">Reference<select name="name">${names.map((item) => `<option ${item === name ? "selected" : ""}>${esc(item)}</option>`).join("")}</select></label>
    <label class="field">Before<select name="before"></select></label><label class="field">After<select name="after"></select></label>
    <button class="button primary">Compare</button><span class="error" role="alert"></span></form><div id="comparison"></div>`);
  const form = $("#compare-form");
  const options = () => {
    const versions = data.artifacts.filter((row) => row.name === form.elements.name.value).reverse();
    for (const key of ["before", "after"]) form.elements[key].innerHTML =
      versions.map((item) => `<option value="${item.id}">${esc(item.version)}</option>`).join("");
    form.elements.after.selectedIndex = versions.length - 1;
    $("#comparison").replaceChildren();
  };
  form.elements.name.addEventListener("change", options);
  options();
  submit(form, async () => {
    const row = await request(url("/api/compare", new FormData(form)));
    const items = (arr) => arr.join(", ") || "—";
    $("#comparison").innerHTML = fields([["Byte change", row.byte_delta], ["Dependencies added", items(row.dependencies_added)],
      ["Dependencies removed", items(row.dependencies_removed)], ["Symbols added", items(row.symbols_added)],
      ["Symbols removed", items(row.symbols_removed)], ["Symbols changed", items(row.symbols_changed)]]) +
      `<pre class="diff">${row.diff.split("\n").map((line) => `<span class="${line.startsWith("+") ? "add" : line.startsWith("-") ? "del" : ""}">${esc(line)}</span>`).join("\n")}</pre>`;
  });
}

function inspectDialog() {
  openDialog("Analyze an artifact", `<p>Inspect an authorized artifact up to 8 MiB. The file is never executed or added to the reference corpus.</p>
    <form class="stack" id="inspect-form"><label class="field">Artifact file<input type="file" name="file" required></label>
      <label class="check"><input type="checkbox" required> I own this software or have permission to analyze it.</label>
      <label class="check"><input type="checkbox" name="recover"> Also recover C from supported binary functions</label>
      <div class="split-actions"><button class="button primary">Run static analysis</button><span class="error" role="alert"></span></div>
    </form><div id="analysis-result" class="bottom-actions"></div>`);
  submit($("#inspect-form"), async (form) => {
    const file = form.elements.file.files[0];
    if (!file?.size || file.size > 8 * 1024 * 1024) throw new Error("Choose a non-empty artifact of at most 8 MiB.");
    const result = await request("/api/inspect", {method: "POST", body: file,
      headers: {"X-Reax-Request": "1", "X-Reax-Authorized": "yes", "X-Reax-Filename": encodeURIComponent(file.name),
        "X-Reax-Mode": form.elements.recover.checked ? "recover" : "inspect"}});
    const section = $("#analysis-result");
    if (!section || !form.isConnected) return;
    section.innerHTML = `<h3>Static inventory</h3>${inventory(result)}`;
    const recovered = result.recovery;
    if (!recovered) return;
    const count = recovered.functions?.length ?? 0;
    section.insertAdjacentHTML("beforeend", `<h3>Recovered C</h3><p>${esc(recovered.error ||
      (count ? `${count} functions recovered · ${recovered.skipped_global_functions} skipped` : "No function matched the supported instruction subset."))}</p>`);
    if (!count) return;
    const code = [recovered.header, ...recovered.functions.map((item) => item.source)].join("\n\n");
    section.insertAdjacentHTML("beforeend", button("Download C", "download", 'id="download-c"') +
      pre(code) + fields(recovered.functions.map((item) => [item.symbol,
          `${item.evidence.locator} · ${item.evidence.bytes} bytes at offset ${item.evidence.file_offset}`])));
    $("#download-c").addEventListener("click", () => {
      const fileURL = URL.createObjectURL(new Blob([code + "\n"], {type: "text/plain"}));
      const anchor = Object.assign(document.createElement("a"), {href: fileURL, download: "recovered.c"});
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(fileURL), 1000);
    });
  });
}

function submissionDialog() {
  const example = {suite: data.suites[0].id, packet_sha256: data.suites[0].packet_sha256,
    agent: "Agent name", model: "Model identifier", configuration: "Harness version and settings", answers: {}};
  openDialog("Import experiment submission", `<p>Use the exact packet digest. Each answer has a <code>value</code> and a source <code>evidence</code> ID. Omit unanswered questions.</p>
    ${pre(JSON.stringify(example, null, 2))}
    <form class="stack bottom-actions" id="submission-form"><label class="field">Submission JSON<input type="file" accept=".json,application/json" name="file" required></label>
      <div class="split-actions"><button class="button primary">Score and save</button><span class="error" role="alert"></span></div></form>`);
  submit($("#submission-form"), async (form) => {
    const file = form.elements.file.files[0];
    if (!file?.size || file.size > 128 * 1024) throw new Error("Choose a JSON file of at most 128 KiB.");
    const row = await post("/api/runs", JSON.parse(await file.text()));
    data.runs = [row, ...data.runs.filter((item) => item.id !== row.id)];
    render();
    runDialog(row.id);
    notify("Experiment receipt saved");
  });
}

function runDialog(id) {
  const row = data.runs.find((run) => run.id === id);
  openDialog(`${row.agent} / ${row.model}`, fields([["Configuration", row.configuration], ["Scorer", row.scorer],
    ["Packet SHA-256", row.packet_sha256], ["Recorded", row.created], ["Accuracy", pct(row.metrics.accuracy)],
    ["Coverage", pct(row.metrics.coverage)], ["Grounded precision", pct(row.metrics.grounded_precision)],
    ["Unsupported claim rate", pct(row.metrics.unsupported_claim_rate)], ["Receipt", row.id]]) +
    `<h3>Question verdicts</h3>${fields(row.details.map((item) => [item.question, item.verdict]))}`);
}

function submit(form, action) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const error = form.querySelector(".error");
    const trigger = form.querySelector("button");
    error.textContent = "";
    trigger.disabled = true;
    try {
      await action(form);
    } catch (issue) {
      if (form.isConnected) error.textContent = issue.message;
    } finally {
      trigger.disabled = false;
    }
  });
}

$("#inspect-button").innerHTML = `${icon("plus", 16)} Analyze artifact`;
$("#inspect-button").addEventListener("click", inspectDialog);
$("#dialog-close").innerHTML = icon("close", 17);
$("#dialog-close").addEventListener("click", () => dialog.close());
$("#menu-button").innerHTML = icon("menu", 17);
$("#menu-button").addEventListener("click", () => {
  const visible = $("#sidebar").classList.toggle("show");
  $("#menu-button").setAttribute("aria-expanded", visible);
});
$("#nav").addEventListener("click", (event) => {
  if (!event.target.closest("a")) return;
  $("#sidebar").classList.remove("show");
  $("#menu-button").setAttribute("aria-expanded", "false");
});
window.addEventListener("hashchange", () => {
  render();
  window.scrollTo(0, 0);
});

document.addEventListener("click", async (event) => {
  const target = event.target.closest("button");
  if (!target || !data) return;
  const value = target.dataset;
  try {
    if (value.artifact) artifactDialog(value.artifact);
    if (value.evidence) evidenceDialog(value.evidence);
    if (value.compare || target.id === "compare-button") compareDialog(value.compare);
    if (value.source) {
      const row = await request(url("/api/source", {id: value.source}));
      openDialog("Reference source", pre(row.source.split("\n").map((line, i) => `${String(i + 1).padStart(3)}  ${line}`).join("\n")));
    }
    if (value.packet) {
      const row = await request(url("/api/packet", {suite: value.packet}));
      openDialog("Benchmark packet", `<p>${esc(row.instructions)}</p>
        ${fields([["Packet SHA-256", row.packet_sha256], ["Protocol", row.protocol]])}<h3>Questions</h3>
        ${fields(row.questions.map((item) => [item.id, item.question]))}`);
    }
    if (Object.hasOwn(value, "submit")) submissionDialog();
    if (value.run) runDialog(value.run);
  } catch (error) {
    notify(error.message);
  }
});

navigation(route());
try {
  data = await request("/api/workspace");
  render();
} catch (error) {
  main.innerHTML = `<p class="error">${esc(error.message)}</p>`;
}
