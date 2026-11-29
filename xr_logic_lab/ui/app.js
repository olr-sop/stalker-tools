const $ = (id) => document.getElementById(id);

const SAMPLE = `[logic]
active = walker
combat_ignore = combat_ignore

[walker]
path_walk = test_walk
path_look = test_look
danger = danger_condition@test
meet = meet@test
on_info = {+test_done} remark
on_actor_dist_ge_nvis = 15| remark
on_timer = 30000| remark

[remark]
anim = wait
on_info = {-test_done} walker

[danger_condition@test]
ignore_distance = 10

[meet@test]
meet_state = 2 | wait@wait
victim = 2 | actor
use = true
`;

const state = {
  registry: [],
  selectedScheme: null,
  currentPath: null,
  diags: [],
  trace: null,
  graph: null,
  spawn: [],
  spawnCfg: null,
  gulag: [],
  gulagMode: false,
  gulagRoot: null,
  pendingEdit: null,
  editorSource: null,
  meta: null,
  corpus: null,
  checkFilter: "",
  fileEncoding: "cp1251",
  fileExternal: false,
  dirty: false,
  gamedata: "",
  configured: false,
  symbolCache: new Map(),
  hoverToken: null,
  hoverSeq: 0,
  knowledge: { functions: new Set(), infoportions: new Set() },
  sectionNames: new Set(),
  activeRange: null,
  activeNode: null,
  graphNodeOffsets: {},
  graphKey: null,
  analysisTarget: null,
};

function setStatus(text, kind = "") {
  const el = $("status");
  el.textContent = text;
  el.className = "status " + kind;
}

async function api(path, options) {
  const res = await fetch(path, options);
  const type = res.headers.get("content-type") || "";
  const data = type.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) throw new Error(data && data.error ? data.error : `HTTP ${res.status}`);
  return data;
}

// ---------------------------------------------------------------------------
// Gamedata selection
// ---------------------------------------------------------------------------
function showSetup(force = false) {
  if (!force && state.configured) return;
  $("setup").classList.remove("hidden");
  $("setup-path").value = localStorage.getItem("xr_logic_lab_gamedata") || "";
  $("setup-path").focus();
}

async function connectGamedata(rawPath) {
  const path = String(rawPath || "").trim();
  if (!path) {
    $("setup-status").textContent = "Укажите путь к папке gamedata.";
    return;
  }
  $("setup-status").textContent = "Загружаю реестр, all.spawn и индексы…";
  setStatus("подключаю gamedata…");
  try {
    const summary = await api("/api/gamedata", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path }),
    });
    state.gamedata = summary.gamedata;
    state.configured = true;
    localStorage.setItem("xr_logic_lab_gamedata", summary.gamedata);
    $("setup").classList.add("hidden");
    $("setup-status").textContent = "";
    state.corpus = null;
    state.spawn = [];
    state.symbolCache.clear();
    setStatus(`gamedata: ${summary.gamedata}`, "ok");
    await loadWorkspace();
  } catch (err) {
    $("setup-status").textContent = String(err);
    setStatus("gamedata не подключена", "err");
  }
}

async function loadWorkspace() {
  state.selectedScheme = null;
  state.currentPath = null;
  state.diags = [];
  state.trace = null;
  state.graph = null;
  state.meta = null;
  hideCfg();
  resetDashboard();
  await Promise.all([loadRegistry(), loadTree(), loadKnowledge()]);
  if (!state.corpus) runCorpus();
}

async function loadKnowledge() {
  try {
    const data = await api("/api/knowledge");
    state.knowledge = {
      functions: new Set(data.functions || []),
      infoportions: new Set(data.infoportions || []),
    };
  } catch (err) {
    state.knowledge = { functions: new Set(), infoportions: new Set() };
  }
}

async function checkHealth() {
  try {
    const data = await api("/api/health");
    state.configured = Boolean(data.configured);
    state.gamedata = data.gamedata || "";
    if (state.gamedata) localStorage.setItem("xr_logic_lab_gamedata", state.gamedata);
    if (!state.configured) {
      showSetup(true);
      const saved = localStorage.getItem("xr_logic_lab_gamedata");
      if (saved) await connectGamedata(saved);
      return;
    }
    await loadWorkspace();
  } catch (err) {
    setStatus("нет связи с сервером", "err");
    showSetup(true);
    $("setup-status").textContent = String(err);
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function colorCondition(raw) {
  let html = escapeHtml(raw);
  html = html.replace(/\{[^}]*\}/g, (m) => `<span class="ltx-infop">${m}</span>`);
  html = html.replace(/%[^%]*%/g, (m) => `<span class="ltx-effect">${m}</span>`);
  return html;
}

function highlightLtx(text, diags) {
  const lines = text.split("\n");
  const levels = new Map();
  const badFields = new Map();
  const rank = { P0: 0, P1: 1, P2: 2 };
  for (const d of diags || []) {
    if (!d.line) continue;
    const old = levels.get(d.line);
    if (!old || (rank[d.severity] ?? 9) < (rank[old] ?? 9)) levels.set(d.line, d.severity);
    if (d.field) badFields.set(d.line, String(d.field).toLowerCase());
  }
  const out = [];
  lines.forEach((line, index) => {
    const lineNo = index + 1;
    const level = levels.get(lineNo);
    let html = escapeHtml(line);
    const trimmed = line.trimStart();
    if (trimmed.startsWith(";")) {
      html = `<span class="ltx-comment">${html}</span>`;
    } else if (trimmed.startsWith("#include")) {
      html = `<span class="ltx-directive">${html}</span>`;
    } else {
      const section = line.match(/^(\s*)\[([^\]]+)\](.*)$/);
      if (section) {
        const tail = escapeHtml(section[3]);
        html = `${section[1]}<span class="ltx-section">[${escapeHtml(section[2])}]</span>${tail}`;
      } else {
        const eq = line.indexOf("=");
        if (eq > 0) {
          const key = line.slice(0, eq);
          let value = line.slice(eq + 1);
          let comment = "";
          const semi = value.indexOf(";");
          if (semi >= 0) {
            comment = value.slice(semi);
            value = value.slice(0, semi);
          }
          const trimmedValue = value.trim();
          let valueClass = "ltx-value";
          if (/^[+\-~=!%{}]/.test(trimmedValue) || trimmedValue.includes("%")) valueClass = "ltx-cond";
          else if (/^[-+]?\d+(?:\.\d+)?$/.test(trimmedValue)) valueClass = "ltx-number";
          const badKey = badFields.get(lineNo) === key.trim().toLowerCase();
          const keyClass = "ltx-key" + (badKey ? " ltx-bad-key" : "");
          const valueHtml = valueClass === "ltx-cond" ? colorCondition(value) : escapeHtml(value);
          html = `<span class="${keyClass}">${escapeHtml(key)}</span><span class="ltx-eq">=</span><span class="${valueClass}">${valueHtml}</span>${escapeHtml(comment)}`;
        }
      }
    }
    if (level === "P0" || level === "P1") html = `<span class="ltx-error">${html}</span>`;
    else if (level === "P2") html = `<span class="ltx-warn">${html}</span>`;
    out.push(html);
  });
  return out.join("\n");
}

function renderHighlight() {
  updateSectionNames();
  const code = document.querySelector("#editor-highlight code");
  if (!code) return;
  const diags = state.analysisTarget && state.currentPath !== state.analysisTarget ? [] : state.diags;
  code.innerHTML = highlightLtx($("editor").value, diags);
  const pre = $("editor-highlight");
  pre.scrollTop = $("editor").scrollTop;
  pre.scrollLeft = $("editor").scrollLeft;
  const numbers = $("line-numbers");
  if (numbers) {
    const count = $("editor").value.split("\n").length;
    numbers.textContent = Array.from({ length: count }, (_, i) => String(i + 1)).join("\n");
    numbers.scrollTop = $("editor").scrollTop;
  }
  updateSectionHighlight();
}

function updateSectionHighlight() {
  const box = $("section-highlight");
  if (!box) return;
  if (!state.activeRange) {
    box.classList.add("hidden");
    return;
  }
  const ta = $("editor");
  const m = editorMetrics();
  const start = state.activeRange.start;
  const end = state.activeRange.end;
  const top = m.paddingTop + (start - 1) * m.lineHeight - ta.scrollTop;
  const height = Math.max(m.lineHeight, (end - start + 1) * m.lineHeight);
  box.classList.remove("hidden");
  box.style.left = `${m.paddingLeft - 2}px`;
  box.style.top = `${top}px`;
  box.style.width = `${Math.max(20, ta.clientWidth - m.paddingLeft - 8)}px`;
  box.style.height = `${height}px`;
}

// ---------------------------------------------------------------------------
// Function / infoportion hover and click
// ---------------------------------------------------------------------------
let cachedCharWidth = 0;
function editorCharWidth() {
  if (cachedCharWidth) return cachedCharWidth;
  const ta = $("editor");
  const style = getComputedStyle(ta);
  const canvas = document.createElement("canvas");
  const ctx = canvas.getContext("2d");
  ctx.font = `${style.fontWeight || "400"} ${style.fontSize || "12.5px"} ${style.fontFamily || "monospace"}`;
  cachedCharWidth = Math.max(6, ctx.measureText("M").width);
  return cachedCharWidth;
}

function editorMetrics() {
  const ta = $("editor");
  const style = getComputedStyle(ta);
  return {
    lineHeight: parseFloat(style.lineHeight) || 18.75,
    paddingLeft: parseFloat(style.paddingLeft) || 0,
    paddingTop: parseFloat(style.paddingTop) || 0,
    charWidth: editorCharWidth(),
  };
}

function lineStartOffsets(text) {
  const lines = text.split("\n");
  const offsets = [];
  let offset = 0;
  for (const line of lines) {
    offsets.push(offset);
    offset += line.length + 1;
  }
  return offsets;
}

function indexFromPoint(clientX, clientY) {
  const ta = $("editor");
  const rect = ta.getBoundingClientRect();
  const m = editorMetrics();
  const x = clientX - rect.left + ta.scrollLeft - m.paddingLeft;
  const y = clientY - rect.top + ta.scrollTop - m.paddingTop;
  const lines = ta.value.split("\n");
  const row = Math.max(0, Math.min(lines.length - 1, Math.floor(y / m.lineHeight)));
  const col = Math.max(0, Math.min(lines[row].length, Math.round(x / m.charWidth)));
  const starts = lineStartOffsets(ta.value);
  return starts[row] + col;
}

function lineAt(text, index) {
  const start = text.lastIndexOf("\n", Math.max(0, index - 1)) + 1;
  let end = text.indexOf("\n", index);
  if (end < 0) end = text.length;
  return { start, end, text: text.slice(start, end) };
}

function cfgPathAt(text, index) {
  const line = lineAt(text, index);
  const match = line.text.match(/^(\s*)cfg\s*=\s*(.+?)\s*$/i);
  if (!match) return null;
  const raw = match[2].split(";")[0].trim();
  if (!raw) return null;
  const valueStart = line.start + line.text.indexOf(raw, match[1].length);
  const valueEnd = valueStart + raw.length;
  if (index < valueStart || index > valueEnd) return null;
  return { name: raw, start: valueStart, end: valueEnd, raw: line.text, kind: "cfg" };
}

function cfgRelativePath(raw) {
  let value = String(raw || "").trim().replaceAll("\\", "/");
  value = value.replace(/^\.?\//, "");
  value = value.replace(/^config\/scripts\//i, "");
  value = value.replace(/^scripts\//i, "");
  return value;
}

function openCfgPath(raw) {
  const rel = cfgRelativePath(raw);
  if (!rel) {
    setStatus("пустой путь cfg", "err");
    return;
  }
  setStatus(`открываю cfg: ${rel}`);
  openPath(rel);
}

function tokenAt(text, index) {
  const cfg = cfgPathAt(text, index);
  if (cfg) return cfg;
  const patterns = [
    { re: /\{[+\-~=!]([A-Za-z_]\w*)\}/g, kind: "infoportion" },
    { re: /%[=]?([A-Za-z_]\w*)%/g, kind: "function" },
  ];
  for (const { re, kind } of patterns) {
    for (const match of text.matchAll(re)) {
      const start = match.index;
      const innerStart = start + match[0].indexOf(match[1]);
      const innerEnd = innerStart + match[1].length;
      if (index < innerStart || index > innerEnd) continue;
      const name = match[1];
      if (kind === "infoportion" && !state.knowledge.infoportions.has(name)) return null;
      if (kind === "function" && !state.knowledge.functions.has(name)) return null;
      return { name, start: innerStart, end: innerEnd, raw: match[0] };
    }
  }
  const section = sectionTokenAt(text, index);
  if (section) return section;
  for (const match of text.matchAll(/\b([A-Za-z_]\w*)\b/g)) {
    const start = match.index;
    const innerEnd = start + match[1].length;
    if (index < start || index > innerEnd) continue;
    const name = match[1];
    if (state.knowledge.functions.has(name) || state.knowledge.infoportions.has(name)) {
      return { name, start, end: innerEnd, raw: match[0] };
    }
  }
  return null;
}

function sectionTokenAt(text, index) {
  const line = lineAt(text, index);
  if (/^\s*\[[^\]]+\]/.test(line.text) || /^\s*;/.test(line.text)) return null;
  const eq = line.text.indexOf("=");
  if (eq >= 0 && index < line.start + eq) return null;
  for (const match of line.text.matchAll(/[A-Za-z_][\w@.\-]*/g)) {
    const start = line.start + match.index;
    const end = start + match[0].length;
    if (index < start || index > end) continue;
    if (state.sectionNames.has(match[0].toLowerCase())) {
      return { name: match[0], start, end, raw: match[0], kind: "section" };
    }
  }
  return null;
}

function updateSectionNames() {
  state.sectionNames = new Set(textStates($("editor").value).map((x) => x.toLowerCase()));
}

function highlightSectionToken(name) {
  const line = findSectionLine(name);
  if (!line) return;
  focusSection(line);
  clearSymbol();
  const target = name.toLowerCase();
  for (const g of document.querySelectorAll(".graph-node")) {
    const match = g.__graphNode && String(g.__graphNode.name).toLowerCase() === target;
    g.classList.toggle("active", Boolean(match));
    if (match) state.activeNode = g.__graphNode.name;
  }
}

function tokenRect(token) {
  const ta = $("editor");
  const before = ta.value.slice(0, token.start);
  const row = before.split("\n").length - 1;
  const col = token.start - (before.lastIndexOf("\n") + 1);
  const m = editorMetrics();
  return {
    left: m.paddingLeft + col * m.charWidth - ta.scrollLeft,
    top: m.paddingTop + row * m.lineHeight - ta.scrollTop,
    width: (token.end - token.start) * m.charWidth,
    height: m.lineHeight,
  };
}

function clearSymbol() {
  state.hoverToken = null;
  $("symbol-underline").classList.add("hidden");
  $("symbol-tooltip").classList.add("hidden");
}

async function getSymbol(name) {
  if (state.symbolCache.has(name)) return state.symbolCache.get(name);
  const data = await api("/api/symbol?name=" + encodeURIComponent(name));
  state.symbolCache.set(name, data);
  return data;
}

function showSymbol(tok, data) {
  const first = data.matches && data.matches[0];
  if (!first) { clearSymbol(); return; }
  state.hoverToken = tok;
  const rect = tokenRect(tok);
  const underline = $("symbol-underline");
  underline.classList.remove("hidden");
  underline.style.left = `${rect.left}px`;
  underline.style.top = `${rect.top + rect.height - 2}px`;
  underline.style.width = `${Math.max(8, rect.width)}px`;
  const tip = $("symbol-tooltip");
  tip.textContent = "";
  tip.classList.remove("hidden");
  tip.append(el("div", "kind", first.kind === "function" ? "xr_conditions / xr_effects" : "infoportion"));
  tip.append(el("div", "", ""));
  const title = el("b", "", tok.name);
  tip.lastChild.append(title);
  if (first.kind === "function") {
    tip.append(el("div", "kind", `${first.file}:${first.line}`));
    tip.append(el("pre", "", (first.comment ? first.comment + "\n" : "") + first.signature));
  } else {
    tip.append(el("div", "kind", `${first.file}:${first.line}`));
    const details = [];
    if (first.tasks && first.tasks.length) details.push("tasks: " + first.tasks.join(", "));
    if (first.actions && first.actions.length) details.push("actions: " + first.actions.join(", "));
    tip.append(el("pre", "", details.length ? details.join("\n") : (first.body || "без действий")));
  }
  const editorRect = $("editor").getBoundingClientRect();
  const left = editorRect.left + rect.left;
  const top = editorRect.top + (rect.top > 90 ? rect.top - tip.offsetHeight - 8 : rect.top + rect.height + 6);
  tip.style.left = `${Math.max(4, Math.min(left, window.innerWidth - 390))}px`;
  tip.style.top = `${Math.max(4, top)}px`;
}

async function openSymbolModal(name, data) {
  const wrap = el("div");
  const kinds = new Set((data.matches || []).map((x) => x.kind));
  const hasInfoportion = kinds.has("infoportion");
  for (const item of data.matches || []) {
    const card = el("div", "modal-card");
    card.style.marginBottom = "10px";
    const kindLabel = item.kind === "infoportion" ? "Инфопорция" : "Функция";
    const head = el("h3", "", `${kindLabel}: ${item.name}`);
    card.append(head);
    card.append(el("div", "muted-line", `${item.file}:${item.line}`));
    if (item.comment) card.append(el("div", "muted-line", item.comment));
    const pre = document.createElement("pre");
    pre.className = "cfg-view";
    pre.textContent = item.kind === "function" ? item.source : (item.body || "без тела");
    card.append(pre);
    wrap.append(card);
  }
  const actions = el("div", "form-actions");
  actions.append(button("Скопировать", "ghost", async () => {
    try {
      await navigator.clipboard.writeText(name);
      setStatus(`скопировано: ${name}`, "ok");
    } catch (err) {
      setStatus("не удалось скопировать", "err");
    }
  }));
  if (hasInfoportion) {
    actions.append(button("Вставить в трассировку", "primary", () => {
      const input = $("sim-infos");
      const values = input.value.split(",").map((x) => x.trim()).filter(Boolean);
      if (!values.includes(name)) values.push(name);
      input.value = values.join(", ");
      closeModal();
      analyze();
    }));
  }
  actions.append(button("Закрыть", "ghost", closeModal));
  wrap.append(actions);
  const title = kinds.size > 1 ? `Символ: ${name}` : hasInfoportion ? `Инфопорция: ${name}` : `Функция: ${name}`;
  openModal(title, wrap);
}

function showCfgTooltip(tok) {
  state.hoverToken = tok;
  const rect = tokenRect(tok);
  const underline = $("symbol-underline");
  underline.classList.remove("hidden");
  underline.style.left = `${rect.left}px`;
  underline.style.top = `${rect.top + rect.height - 2}px`;
  underline.style.width = `${Math.max(8, rect.width)}px`;
  const tip = $("symbol-tooltip");
  tip.textContent = "";
  tip.classList.remove("hidden");
  tip.append(el("div", "kind", "cfg-файл"));
  tip.append(el("b", "", tok.name));
  tip.append(el("div", "", "Нажмите, чтобы открыть"));
  const editorRect = $("editor").getBoundingClientRect();
  const left = editorRect.left + rect.left;
  const top = editorRect.top + (rect.top > 90 ? rect.top - tip.offsetHeight - 8 : rect.top + rect.height + 6);
  tip.style.left = `${Math.max(4, Math.min(left, window.innerWidth - 390))}px`;
  tip.style.top = `${Math.max(4, top)}px`;
}

function showSectionTooltip(tok) {
  state.hoverToken = tok;
  const rect = tokenRect(tok);
  const underline = $("symbol-underline");
  underline.classList.remove("hidden");
  underline.style.left = `${rect.left}px`;
  underline.style.top = `${rect.top + rect.height - 2}px`;
  underline.style.width = `${Math.max(8, rect.width)}px`;
  const tip = $("symbol-tooltip");
  tip.textContent = "";
  tip.classList.remove("hidden");
  tip.append(el("div", "kind", "секция схемы"));
  tip.append(el("b", "", tok.name));
  tip.append(el("div", "", "Нажмите, чтобы подсветить блок"));
  const editorRect = $("editor").getBoundingClientRect();
  const left = editorRect.left + rect.left;
  const top = editorRect.top + (rect.top > 90 ? rect.top - tip.offsetHeight - 8 : rect.top + rect.height + 6);
  tip.style.left = `${Math.max(4, Math.min(left, window.innerWidth - 390))}px`;
  tip.style.top = `${Math.max(4, top)}px`;
}

function bindSymbolHover() {
  const ta = $("editor");
  let timer = null;
  ta.addEventListener("mousemove", (event) => {
    const token = tokenAt(ta.value, indexFromPoint(event.clientX, event.clientY));
    if (!token) {
      if (timer) clearTimeout(timer);
      clearSymbol();
      return;
    }
    if (token.kind === "cfg") {
      if (timer) clearTimeout(timer);
      showCfgTooltip(token);
      return;
    }
    if (token.kind === "section") {
      if (timer) clearTimeout(timer);
      showSectionTooltip(token);
      return;
    }
    if (state.hoverToken && state.hoverToken.name === token.name) return;
    if (timer) clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        const data = await getSymbol(token.name);
        if (data.found) showSymbol(token, data);
        else clearSymbol();
      } catch (err) {
        clearSymbol();
      }
    }, 120);
  });
  ta.addEventListener("mouseleave", () => {
    if (timer) clearTimeout(timer);
    clearSymbol();
  });
  ta.addEventListener("click", async () => {
    const token = tokenAt(ta.value, ta.selectionStart);
    if (!token) return;
    if (token.kind === "cfg") {
      openCfgPath(token.name);
      return;
    }
    if (token.kind === "section") {
      highlightSectionToken(token.name);
      return;
    }
    try {
      const data = await getSymbol(token.name);
      if (data.found) openSymbolModal(token.name, data);
    } catch (err) {
      // unknown identifiers are normal in LTX
    }
  });
}

function focusLine(line) {
  const ta = $("editor");
  const lines = ta.value.split("\n");
  if (!line || line < 1 || line > lines.length) return;
  state.activeRange = { start: line, end: line };
  let offset = 0;
  for (let i = 0; i < line - 1; i++) offset += lines[i].length + 1;
  ta.focus();
  ta.setSelectionRange(offset, offset + lines[line - 1].length);
  const lineHeight = 12.5 * 1.5;
  ta.scrollTop = Math.max(0, (line - 3) * lineHeight);
  renderHighlight();
}

function focusSection(line) {
  const ta = $("editor");
  const lines = ta.value.split("\n");
  if (!line || line < 1 || line > lines.length) return;
  let end = line;
  while (end < lines.length && !/^\s*\[[^\]]+\]\s*$/.test(lines[end])) end += 1;
  state.activeRange = { start: line, end };
  let startOffset = 0;
  for (let i = 0; i < line - 1; i++) startOffset += lines[i].length + 1;
  let endOffset = startOffset;
  for (let i = line - 1; i < end; i++) endOffset += lines[i].length + 1;
  ta.focus();
  ta.setSelectionRange(startOffset, Math.max(startOffset, endOffset - 1));
  const lineHeight = 12.5 * 1.5;
  ta.scrollTop = Math.max(0, (line - 3) * lineHeight);
  renderHighlight();
}

function simParams() {
  return {
    infos: $("sim-infos").value.split(",").map((x) => x.trim()).filter(Boolean),
    dist: Number($("sim-dist").value || 10),
    steps: Number($("sim-steps").value || 10),
    dt: Number($("sim-dt").value || 1000),
    seed: Number($("sim-seed").value || 1),
    see_actor: $("sim-see").checked,
    inside: $("sim-inside").checked,
  };
}

function invalidateSimulation() {
  if (!state.trace) return;
  state.trace = null;
  renderTrace();
}

async function startSimulation() {
  const button = $("btn-sim-start");
  const label = button.textContent;
  const advanced = document.querySelector(".sim-advanced");
  if (advanced) advanced.open = false;
  button.disabled = true;
  button.textContent = "Симуляция…";
  setStatus("запускаю симуляцию…");
  try {
    const data = await api("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: analysisText(), ...simParams() }),
    });
    state.trace = data;
    renderTrace();
    const transitions = (data.events || []).filter((e) => e.outcome === "switched").length;
    setStatus(`симуляция: ${transitions} ${pluralRu(transitions, "переход", "перехода", "переходов")}`, "ok");
  } catch (err) {
    state.trace = null;
    renderTrace();
    $("trace").className = "scroll";
    $("trace").textContent = `Не удалось запустить симуляцию: ${err}`;
    setStatus("ошибка симуляции", "err");
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

function resetSimulation() {
  state.trace = null;
  renderTrace();
  setStatus("симуляция сброшена", "ok");
}

// ---------------------------------------------------------------------------
// Tree
// ---------------------------------------------------------------------------
async function loadTree() {
  try {
    const tree = await api("/api/tree");
    const box = $("file-tree");
    box.textContent = "";
    for (const child of tree.children || []) renderTreeNode(child, box);
  } catch (err) {
    $("file-tree").textContent = String(err);
  }
}

function renderTreeNode(node, parent) {
  if (node.type === "dir") {
    const details = document.createElement("details");
    details.className = "tree-dir";
    const summary = document.createElement("summary");
    summary.textContent = node.name;
    details.append(summary);
    const children = el("div", "tree-children");
    for (const child of node.children || []) renderTreeNode(child, children);
    details.append(children);
    parent.append(details);
    return;
  }
  const file = document.createElement("button");
  file.type = "button";
  file.className = "tree-file";
  file.textContent = node.name;
  file.dataset.path = node.path;
  file.title = node.path;
  file.addEventListener("click", () => openPath(node.path));
  parent.append(file);
}

// ---------------------------------------------------------------------------
// Scheme catalog
// ---------------------------------------------------------------------------
async function loadRegistry() {
  try {
    const data = await api("/api/registry");
    state.registry = data.schemes || [];
    renderSchemeList();
    setStatus("готов", "ok");
  } catch (err) {
    setStatus("нет связи с сервером", "err");
    console.error(err);
  }
}

function stypeLabel(scheme) {
  const labels = {
    stype_stalker: "сталкеры",
    stype_mobile: "мутанты",
    stype_item: "предметы",
    stype_restrictor: "рестрикторы",
    stype_heli: "вертолёты",
  };
  return scheme.stype_label || labels[scheme.stype] || String(scheme.stype || "").replace("stype_", "");
}

function renderSchemeList() {
  const filter = $("scheme-filter").value.trim().toLowerCase();
  const list = $("scheme-list");
  list.textContent = "";
  for (const scheme of state.registry) {
    const haystack = `${scheme.scheme} ${scheme.file} ${scheme.stype} ${stypeLabel(scheme)}`.toLowerCase();
    if (filter && !haystack.includes(filter)) continue;
    const item = el("div", "scheme-item");
    if (state.selectedScheme === scheme.scheme) item.classList.add("active");
    item.append(el("span", "", scheme.scheme), el("span", "type", stypeLabel(scheme)));
    item.title = scheme.stype;
    item.addEventListener("click", () => showScheme(scheme.scheme));
    list.append(item);
  }
  const guideHaystack = "вложенные схемы generic helper справочник danger_condition meet wounded combat_ignore";
  if (!filter || guideHaystack.includes(filter)) {
    const item = el("div", "scheme-item");
    item.append(el("span", "", "Вложенные схемы"), el("span", "type", "справочник"));
    item.title = "Generic-схемы и helper-секции: danger_condition, meet, wounded, combat_ignore…";
    item.addEventListener("click", () => {
      state.selectedScheme = null;
      state.currentPath = null;
      renderSchemeList();
      renderSpawnList();
      showDocs("16_nested_schemes.md");
    });
    list.append(item);
  }
  const tutorialHaystack = "туториалы источники sdk сверка официальные неофициальные";
  if (!filter || tutorialHaystack.includes(filter)) {
    const item = el("div", "scheme-item");
    item.append(el("span", "", "Туториалы и сверка"), el("span", "type", "справочник"));
    item.title = "Неофициальные туториалы и отличия от текущего OLR";
    item.addEventListener("click", () => {
      state.selectedScheme = null;
      state.currentPath = null;
      renderSchemeList();
      renderSpawnList();
      showDocs("17_tutorial_crosscheck.md");
    });
    list.append(item);
  }
}

function resetDashboard() {
  state.diags = [];
  state.trace = null;
  state.graph = null;
  $("diag-count").textContent = "0";
  $("diagnostics").className = "scroll empty";
  $("diagnostics").textContent = "Выберите LTX-файл слева.";
  $("trace").className = "scroll empty";
  $("trace").textContent = "Выберите LTX-файл слева.";
  $("graph").className = "scroll empty";
  $("graph").textContent = "Выберите LTX-файл слева.";
  $("graph-detail").className = "graph-detail muted";
  $("graph-detail").textContent = "Кликните по узлу графа.";
}

async function showScheme(name) {
  state.selectedScheme = name;
  state.currentPath = null;
  renderSchemeList();
  renderSpawnList();
  setStatus("загружаю мануал…");
  try {
    const data = await api("/api/manual/" + encodeURIComponent(name));
    $("manual-content").innerHTML = data.html;
    for (const link of document.querySelectorAll("#manual-content [data-example-path]")) {
      link.addEventListener("click", () => openPath(link.dataset.examplePath));
    }
    activateSideTab("catalog");
    setStatus(`схема ${name}`, "ok");
  } catch (err) {
    setStatus("не удалось получить мануал", "err");
  }
}

async function showDocs(path) {
  setStatus("загружаю документ…");
  try {
    const data = await api("/api/docs/" + path.split("/").map(encodeURIComponent).join("/"));
    $("manual-content").innerHTML = data.html;
    activateSideTab("catalog");
    setStatus(path, "ok");
  } catch (err) {
    setStatus("не удалось открыть документ", "err");
  }
}

async function showDocModal(title, path) {
  const wrap = el("div", "manual-content modal-doc");
  wrap.textContent = "загрузка…";
  openModal(title, wrap);
  try {
    const data = await api("/api/docs/" + path.split("/").map(encodeURIComponent).join("/"));
    wrap.innerHTML = data.html;
  } catch (err) {
    wrap.textContent = String(err);
  }
}

async function showXlCodes() {
  const wrap = el("div");
  const filter = document.createElement("input");
  filter.className = "filter";
  filter.placeholder = "Фильтр: XL009, cfg, путь, звук…";
  const tableBox = el("div");
  const note = el("div", "muted-line", "P0 — схема/файл не запустится; P1 — почти наверняка ошибка поведения; P2 — подозрительно или мёртвый код.");
  const count = el("div", "muted-line", "");
  wrap.append(filter, note, count, tableBox);
  openModal("XL-коды — полный список", wrap);
  try {
    const data = await api("/api/xl_codes");
    const rules = data.rules || [];
    const draw = () => {
      const needle = filter.value.trim().toLowerCase();
      const table = document.createElement("table");
      table.className = "audit-table";
      const head = document.createElement("thead");
      head.innerHTML = "<tr><th>код</th><th>уровень</th><th>группа</th><th>что значит</th><th>как исправить</th></tr>";
      table.append(head);
      const body = document.createElement("tbody");
      let shown = 0;
      for (const rule of rules) {
        const haystack = `${rule.code} ${rule.severity} ${rule.group} ${rule.title} ${rule.description}`.toLowerCase();
        if (needle && !haystack.includes(needle)) continue;
        const row = document.createElement("tr");
        row.append(
          el("td", "kind", rule.code),
          el("td", "sev-" + rule.severity.split("/")[0], rule.severity),
          el("td", "", rule.group),
          el("td", "", `${rule.title}. ${rule.description}`),
          el("td", "", {
            XL009: "Перенести поле в state-секцию.",
            XL018: "Сделать нумерацию on_* непрерывной.",
            XL035: "Связать секцию с [logic] или удалить.",
            XL054: "Диапазон 0..10000.",
            XL059: "Проверить all.spawn; отключить --no-paths при динамике.",
            XL061: "Добавить ресурс в индекс.",
            XL062: "Добавить состояние в state_lib.",
          }[rule.code] || "См. описание и подсказку в диагностике."),
        );
        body.append(row);
        shown += 1;
      }
      table.append(body);
      tableBox.textContent = "";
      tableBox.append(table);
      count.textContent = `Показано: ${shown} из ${rules.length}. Это полный список кодов, которые понимает лаборатория.`;
    };
    filter.addEventListener("input", draw);
    draw();
  } catch (err) {
    tableBox.textContent = String(err);
  }
}

// ---------------------------------------------------------------------------
// Spawn custom data
// ---------------------------------------------------------------------------
async function loadSpawn() {
  const box = $("spawn-list");
  box.textContent = "загружаю all.spawn…";
  try {
    const data = await api("/api/spawn");
    state.spawn = data.objects || [];
    renderSpawnList();
    setStatus(`spawn: ${state.spawn.length} объектов с [logic]`);
  } catch (err) {
    box.textContent = String(err);
  }
}

function renderSpawnList() {
  const filter = $("spawn-filter").value.trim().toLowerCase();
  const list = $("spawn-list");
  list.textContent = "";
  let shown = 0;
  for (const item of state.spawn) {
    const haystack = `${item.name} ${item.section}`.toLowerCase();
    if (filter && !haystack.includes(filter)) continue;
    if (shown >= 400) break;
    const row = el("div", "scheme-item");
    if (state.currentPath === item.path) row.classList.add("active");
    row.append(el("span", "", item.name), el("span", "type", `${item.section} · ${item.states}`));
    row.title = item.path;
    row.addEventListener("click", () => openSpawn(item.name));
    list.append(row);
    shown += 1;
  }
  if (!shown) list.textContent = "Ничего не найдено.";
}

function hideCfg() {
  state.spawnCfg = null;
  $("cfg-block").classList.add("hidden");
  $("cfg-view").textContent = "";
  $("cfg-summary").textContent = "cfg";
}

function showCfg(cfg) {
  if (!cfg) {
    hideCfg();
    return;
  }
  state.spawnCfg = cfg;
  $("cfg-block").classList.remove("hidden");
  $("cfg-summary").textContent = `cfg: ${cfg.path}`;
  const code = $("cfg-view");
  code.innerHTML = highlightLtx(cfg.text || "", []);
}

function refreshCfgHighlight() {
  if (!state.spawnCfg) return;
  const code = $("cfg-view");
  code.innerHTML = highlightLtx(state.spawnCfg.text || "", state.diags);
}

async function openSpawn(name) {
  state.selectedScheme = null;
  renderSchemeList();
  activateSideTab("spawn");
  setStatus("загружаю spawn custom data…");
  try {
    const data = await api("/api/spawn/object?name=" + encodeURIComponent(name));
    state.currentPath = data.path;
    state.fileEncoding = "cp1251";
    state.gulagMode = false;
    state.gulagRoot = null;
    state.activeRange = null;
    state.activeNode = null;
    state.analysisTarget = null;
    state.fileExternal = true;
    state.dirty = false;
    $("current-file").textContent = `${data.path} · ${data.section}`;
    $("editor").value = data.text;
    localStorage.setItem("xr_logic_lab_editor", data.text);
    showCfg(data.cfg);
    renderSpawnList();
    renderHighlight();
    await analyze();
    markCheckActive();
  } catch (err) {
    setStatus("не удалось загрузить spawn-объект", "err");
  }
}

// ---------------------------------------------------------------------------
// Gulag jobs
// ---------------------------------------------------------------------------
async function loadGulag() {
  const box = $("gulag-list");
  box.textContent = "загружаю gulag_*.ltx…";
  try {
    const data = await api("/api/gulag");
    state.gulag = data.jobs || [];
    renderGulagList();
    setStatus(`gulag: ${state.gulag.length} работ`);
  } catch (err) {
    box.textContent = String(err);
  }
}

function renderGulagList() {
  const filter = $("gulag-filter").value.trim().toLowerCase();
  const list = $("gulag-list");
  list.textContent = "";
  const groups = new Map();
  for (const item of state.gulag) {
    const haystack = `${item.root} ${item.source} ${item.scheme}`.toLowerCase();
    if (filter && !haystack.includes(filter)) continue;
    if (!groups.has(item.source)) groups.set(item.source, []);
    groups.get(item.source).push(item);
  }
  if (!groups.size) {
    list.textContent = "Ничего не найдено.";
    return;
  }
  for (const [source, jobs] of groups) {
    const group = document.createElement("details");
    group.className = "gulag-group";
    group.open = Boolean(filter) || jobs.some((j) => state.currentPath === `${j.source}#${j.root}`);
    const summary = document.createElement("summary");
    summary.textContent = `${source} (${jobs.length})`;
    group.append(summary);
    const body = el("div", "gulag-jobs");
    for (const item of jobs) {
      const row = el("div", "scheme-item gulag-job");
      if (state.currentPath === `${item.source}#${item.root}`) row.classList.add("active");
      const flags = item.template ? "template" : item.test ? "test" : item.scheme;
      row.append(el("span", "", item.root), el("span", "type", flags));
      row.title = `${item.source}:${item.line} · active=${item.active}`;
      row.addEventListener("click", () => openGulagJob(item.root));
      body.append(row);
    }
    group.append(body);
    list.append(group);
  }
}

async function openGulagJob(root) {
  state.selectedScheme = null;
  state.gulagMode = true;
  renderSchemeList();
  activateSideTab("gulag");
  setStatus("загружаю gulag-работу…");
  try {
    const data = await api("/api/gulag/job?name=" + encodeURIComponent(root));
    state.currentPath = data.path;
    state.fileEncoding = "cp1251";
    state.gulagMode = true;
    state.gulagRoot = data.root;
    state.fileExternal = true;
    state.dirty = false;
    state.activeRange = null;
    state.activeNode = null;
    state.analysisTarget = null;
    $("current-file").textContent = data.path;
    $("editor").value = data.text;
    hideCfg();
    renderHighlight();
    await analyze();
    markCheckActive();
    if (data.line) setTimeout(() => focusSection(data.line), 0);
  } catch (err) {
    setStatus("не удалось загрузить gulag-работу", "err");
  }
}
function openModal(title, body) {
  $("modal-title").textContent = title;
  const box = $("modal-body");
  box.textContent = "";
  box.append(body);
  $("modal").classList.remove("hidden");
}

function closeModal() {
  $("modal").classList.add("hidden");
  state.pendingEdit = null;
}

function button(label, className, onClick) {
  const node = el("button", className || "", label);
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}

function fieldRow(label, control) {
  const row = el("div", "form-row");
  row.append(el("label", "", label), control);
  return row;
}

function selectStates(names, current) {
  const select = document.createElement("select");
  for (const name of names) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    if (name === current) option.selected = true;
    select.append(option);
  }
  return select;
}

function textStates(text) {
  const names = [];
  for (const match of text.matchAll(/^\s*\[([^\]]+)\]\s*$/gm)) names.push(match[1].trim());
  return names;
}

function editorStateNames() {
  const fromGraph = state.graph && state.graph.nodes ? Object.values(state.graph.nodes).map((n) => String(n.name).replace(/^\[|\]$/g, "")) : [];
  const names = [...new Set([...fromGraph, ...textStates($("editor").value)].filter(Boolean))];
  return names.length ? names : ["logic"];
}

function renderDiff(box, lines) {
  box.textContent = "";
  if (!lines || !lines.length) {
    box.append(el("div", "diff-line context", "Изменений нет."));
    return;
  }
  for (const line of lines) box.append(el("div", "diff-line " + line.kind, line.text));
}

async function runEdit(op, payload) {
  const text = $("editor").value;
  const data = await api("/api/edit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, op, ...payload }),
  });
  state.pendingEdit = data.text;
  return data;
}

function showEditor() {
  const names = editorStateNames();
  const wrap = el("div");
  const grid = el("div", "modal-grid");

  const statesCard = el("div", "modal-card");
  statesCard.append(el("h3", "", "Состояния"));
  const stateList = el("div", "state-list");
  for (const name of names) {
    const item = el("div", "state-item", name);
    item.title = "Перейти к секции";
    item.addEventListener("click", () => {
      const line = findSectionLine(name);
      if (line) focusLine(line);
      closeModal();
    });
    stateList.append(item);
  }
  statesCard.append(stateList);
  grid.append(statesCard);

  const addCard = el("div", "modal-card");
  addCard.append(el("h3", "", "Добавить / удалить"));
  const newName = document.createElement("input");
  newName.placeholder = "new_state";
  const addRow = el("div", "form-actions");
  addRow.append(button("Добавить состояние", "", async () => {
    try {
      const data = await runEdit("add_section", { name: newName.value });
      renderDiff(diffBox, data.diff);
      setStatus("предпросмотр: состояние добавлено", "ok");
    } catch (err) { setStatus(String(err), "err"); }
  }));
  addCard.append(fieldRow("имя", newName), addRow);

  const delSelect = selectStates(names);
  const delRow = el("div", "form-actions");
  delRow.append(button("Удалить состояние", "ghost", async () => {
    try {
      const data = await runEdit("delete_section", { name: delSelect.value });
      renderDiff(diffBox, data.diff);
      setStatus("предпросмотр: состояние удалено", "ok");
    } catch (err) { setStatus(String(err), "err"); }
  }));
  addCard.append(fieldRow("секция", delSelect), delRow);
  grid.append(addCard);
  wrap.append(grid);

  const transitionCard = el("div", "modal-card");
  transitionCard.style.marginTop = "14px";
  transitionCard.append(el("h3", "", "Добавить переход"));
  const source = selectStates(names);
  const target = selectStates(names, names[names.length - 1]);
  const field = document.createElement("select");
  for (const value of ["on_info", "on_signal", "on_timer", "on_game_timer", "on_actor_dist_le", "on_actor_dist_ge", "on_actor_dist_le_nvis", "on_actor_dist_ge_nvis", "on_actor_inside", "on_actor_outside"]) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = value;
    field.append(option);
  }
  const prefix = document.createElement("input");
  prefix.placeholder = "5000 / 30 / signal";
  const condition = document.createElement("input");
  condition.placeholder = "{+flag} или пусто";
  const transRow = el("div", "form-row");
  transRow.append(el("label", "", "из"), source, el("label", "", "поле"), field, el("label", "", "префикс"), prefix, el("label", "", "условие"), condition, el("label", "", "в"), target);
  transitionCard.append(transRow);
  const transActions = el("div", "form-actions");
  transActions.append(button("Предпросмотр перехода", "", async () => {
    try {
      const data = await runEdit("add_transition", {
        source: source.value, field: field.value, target: target.value,
        prefix: prefix.value, condition: condition.value,
      });
      renderDiff(diffBox, data.diff);
      setStatus("предпросмотр: переход добавлен", "ok");
    } catch (err) { setStatus(String(err), "err"); }
  }));
  transitionCard.append(transActions);
  wrap.append(transitionCard);

  const diffBox = el("div", "diff-box");
  wrap.append(diffBox);
  const actions = el("div", "form-actions");
  actions.append(button("Применить к редактору", "primary", async () => {
    if (!state.pendingEdit) { setStatus("сначала сделайте предпросмотр", "err"); return; }
    $("editor").value = state.pendingEdit;
    localStorage.setItem("xr_logic_lab_editor", state.pendingEdit);
    closeModal();
    renderHighlight();
    await analyze();
  }));
  actions.append(button("Закрыть", "ghost", closeModal));
  wrap.append(actions);
  openModal("Редактор состояний", wrap);
}

function findSectionLine(name) {
  const lines = $("editor").value.split("\n");
  const wanted = name.toLowerCase();
  for (let i = 0; i < lines.length; i++) {
    const match = lines[i].match(/^\s*\[([^\]]+)\]/);
    if (match && match[1].trim().toLowerCase() === wanted) return i + 1;
  }
  return 0;
}

function checkPath(d) {
  return String(d.file || "").replaceAll("\\", "/").replace(/^config\/scripts\//, "");
}

async function runCorpus(refresh = false) {
  $("check-summary").textContent = "Проверяю все LTX…";
  $("check-list").textContent = "Загрузка…";
  setStatus("проверяю корпус…");
  try {
    const data = await api("/api/corpus" + (refresh ? "?refresh=1" : ""));
    state.corpus = data;
    renderCheckList();
    const sev = data.by_severity || {};
    setStatus(`схемы: ${data.files} файлов, ${data.diagnostics.length} диагностик`, (sev.P0 || 0) ? "err" : "ok");
  } catch (err) {
    $("check-summary").textContent = String(err);
    $("check-list").textContent = "";
  }
}

function renderCheckList() {
  const box = $("check-list");
  box.textContent = "";
  const data = state.corpus;
  if (!data) {
    $("check-summary").textContent = "Проверка ещё не запускалась.";
    return;
  }
  const sev = data.by_severity || {};
  $("check-summary").textContent = `файлов: ${data.files} · диагностик: ${data.diagnostics.length} · P0 ${sev.P0 || 0}, P1 ${sev.P1 || 0}, P2 ${sev.P2 || 0}`;
  const filter = $("check-filter").value.trim().toLowerCase();
  let shown = 0;
  for (const d of data.diagnostics || []) {
    const haystack = `${d.severity} ${d.rule} ${d.file} ${d.section} ${d.message}`.toLowerCase();
    if (filter && !haystack.includes(filter)) continue;
    const item = el("div", "check-item");
    const path = checkPath(d);
    if (state.currentPath === path) item.classList.add("active");
    item.dataset.path = path;
    item.append(
      el("span", "sev " + d.severity, d.severity),
      el("span", "rule", d.rule),
      el("span", "where", `${path || d.file}${d.line ? ":" + d.line : ""}`),
      el("span", "msg", `${d.section ? "[" + d.section + "] " : ""}${d.message}`),
    );
    item.title = `${path}:${d.line || 0} ${d.message}`;
    item.addEventListener("click", () => {
      if (path) openPath(path, true, d.line || 0);
    });
    box.append(item);
    shown += 1;
  }
  if (!shown) box.textContent = "Ничего не найдено.";
}

function markCheckActive() {
  for (const item of document.querySelectorAll("#check-list .check-item")) {
    item.classList.toggle("active", item.dataset.path === state.currentPath);
  }
}

function openCheckTab() {
  activateSideTab("check");
  if (!state.corpus) runCorpus();
  else renderCheckList();
}

// ---------------------------------------------------------------------------
// File open + full analysis
// ---------------------------------------------------------------------------
async function openPath(path, keepSide = false, line = 0) {
  state.currentPath = path;
  state.selectedScheme = null;
  state.spawnCfg = null;
  state.gulagMode = false;
  state.gulagRoot = null;
  state.activeRange = null;
  state.activeNode = null;
  state.analysisTarget = null;
  hideCfg();
  renderSchemeList();
  renderSpawnList();
  if (!keepSide) activateSideTab("tree");
  $("current-file").textContent = path;
  for (const node of document.querySelectorAll(".tree-file")) {
    node.classList.toggle("active", node.dataset.path === path);
  }
  setStatus("загружаю файл…");
  try {
    const data = await api("/api/file?path=" + encodeURIComponent(path));
    $("editor").value = data.text;
    localStorage.setItem("xr_logic_lab_editor", data.text);
    state.currentPath = data.path;
    state.fileEncoding = data.encoding || "cp1251";
    state.fileExternal = false;
    state.dirty = false;
    renderHighlight();
    await analyze();
    markCheckActive();
    if (line) focusLine(line);
  } catch (err) {
    setStatus("не удалось загрузить файл", "err");
  }
}

const NEW_FILE_TEMPLATE = `[logic]
active = walker

[walker]
path_walk = my_walk
path_look = my_look
on_info = {+quest_done} remark

[remark]
anim = wait
`;

function newFile() {
  if (state.dirty && !confirm("Несохранённые изменения будут потеряны. Создать новый файл?")) return;
  state.currentPath = null;
  state.fileExternal = true;
  state.gulagMode = false;
  state.gulagRoot = null;
  state.dirty = true;
  $("current-file").textContent = "Новый LTX (не сохранён)";
  $("editor").value = NEW_FILE_TEMPLATE;
  hideCfg();
  renderHighlight();
  analyze();
  $("editor").focus();
}

function openLocalFile() {
  $("file-input").value = "";
  $("file-input").click();
}

async function loadLocalFile(file) {
  try {
    const buffer = await file.arrayBuffer();
    let text = "";
    let encoding = "utf-8";
    try {
      text = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
    } catch {
      text = new TextDecoder("windows-1251").decode(buffer);
      encoding = "cp1251";
    }
    text = text.replace(/^\uFEFF/, "");
    state.currentPath = file.name;
    state.gulagMode = false;
    state.fileExternal = true;
    state.fileEncoding = encoding;
    state.dirty = false;
    $("current-file").textContent = file.name;
    $("editor").value = text;
    localStorage.setItem("xr_logic_lab_editor", text);
    hideCfg();
    renderHighlight();
    await analyze();
    setStatus(`загружен файл: ${file.name} (${encoding})`, "ok");
  } catch (err) {
    setStatus("не удалось прочитать файл", "err");
  }
}

async function saveFile() {
  let path = state.currentPath;
  if (!path || path.startsWith("@spawn/") || state.fileExternal) {
    path = prompt("Куда сохранить LTX? Можно указать абсолютный путь.", path && !path.startsWith("@spawn/") ? path : "new_scheme.ltx");
    if (!path) return;
    state.fileExternal = true;
  }
  const text = $("editor").value;
  const payload = {
    path,
    text,
    encoding: state.fileEncoding || "cp1251",
    create: true,
    overwrite: false,
  };
  try {
    let data;
    try {
      data = await api("/api/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch (err) {
      if (!String(err).includes("exists")) throw err;
      if (!confirm(`Файл уже существует:\n${path}\nПерезаписать?`)) return;
      data = await api("/api/save", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...payload, overwrite: true }),
      });
    }
    state.dirty = false;
    if (data.relative) {
      state.currentPath = data.relative;
      state.fileExternal = false;
      $("current-file").textContent = data.relative;
    } else {
      state.currentPath = data.path;
      state.fileExternal = true;
      $("current-file").textContent = data.path;
    }
    for (const node of document.querySelectorAll(".tree-file")) {
      node.classList.toggle("active", node.dataset.path === state.currentPath);
    }
    setStatus(`сохранено: ${data.path} (${data.bytes} байт)`, "ok");
  } catch (err) {
    setStatus(`не удалось сохранить: ${err}`, "err");
  }
}

function analysisText() {
  let text = $("editor").value;
  if (state.gulagMode && state.gulagRoot) {
    const escaped = state.gulagRoot.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    text = text.replace(new RegExp(`^(\\s*)\\[${escaped}\\]`, "m"), "$1[logic]");
  }
  return text;
}

async function analyze() {
  if (document.querySelector(".layout").classList.contains("catalog-mode")) activateSideTab("tree");
  clearSymbol();
  const text = analysisText();
  state.trace = null;
  renderTrace();
  setStatus("проверяю…");
  try {
    const data = await api("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, path: state.currentPath || "<editor>", gulag: state.gulagMode }),
    });
    state.diags = data.diagnostics || [];
    state.trace = null;
    state.graph = data.graph || null;
    state.analysisTarget = data.analysis_target || null;
    state.meta = { paths: data.paths_checked || 0, resources: data.resources || null };
    renderSummary(data.scheme);
    renderHighlight();
    renderDiagnostics();
    renderTrace();
    renderGraph();
    refreshCfgHighlight();
    const p0 = state.diags.filter((d) => d.severity === "P0").length;
    const p1 = state.diags.filter((d) => d.severity === "P1").length;
    setStatus(`диагностик: ${state.diags.length} (P0 ${p0}, P1 ${p1})`, p0 ? "err" : p1 ? "" : "ok");
  } catch (err) {
    setStatus("ошибка анализа", "err");
    $("diagnostics").className = "scroll";
    $("diagnostics").textContent = String(err);
  }
}

// ---------------------------------------------------------------------------
// Scheme summary
// ---------------------------------------------------------------------------
function renderSummary(info) {
  const box = $("scheme-summary");
  box.textContent = "";
  if (!info) {
    box.append(el("div", "muted", "Схема не определена: [logic] active отсутствует или ведёт на незарегистрированную секцию."));
    return;
  }
  const head = el("div", "summary-head");
  head.append(el("h2", "", info.scheme || "—"));
  if (info.origin === "olr" || info.origin === "xrs") {
    head.append(el("span", "origin-badge", "OLR custom"));
  }
  box.append(head);
  box.append(el("div", "meta", `${info.stype || "?"} · ${info.file || "?"}.script`));
  if (info.origin_note && info.origin !== "standard") {
    box.append(el("div", "meta muted", info.origin_note));
  }
  const actions = el("div", "summary-actions");
  const manual = el("button", "ghost", "Открыть мануал схемы");
  manual.addEventListener("click", () => showScheme(info.scheme));
  actions.append(manual);
  box.append(actions);
  if ((info.examples || []).length) {
    const link = el("div", "meta", `Примеров в config/scripts: ${info.examples.length} — они кликабельны в мануале.`);
    box.append(link);
  }
}

// ---------------------------------------------------------------------------
// Diagnostics
// ---------------------------------------------------------------------------
function renderDiagnostics() {
  const box = $("diagnostics");
  box.textContent = "";
  box.className = "scroll";
  $("diag-count").textContent = String(state.diags.length);
  if (!state.diags.length) {
    box.className = "scroll empty";
    box.textContent = "Ошибок не найдено.";
    return;
  }
  for (const d of state.diags) {
    const card = el("div", "diag " + (d.severity || "INFO"));
    const head = el("div", "diag-head");
    head.append(
      el("span", "diag-sev", d.severity || ""),
      el("span", "diag-rule", d.rule || ""),
      el("span", "diag-loc", `${d.file || ""}${d.line ? ":" + d.line : ""}`),
      el("span", "diag-loc", d.section ? `[${d.section}${d.field ? "." + d.field : ""}]` : ""),
    );
    card.append(head);
    card.append(el("div", "diag-msg", d.message || ""));
    if (d.explanation) card.append(el("div", "diag-expl", d.explanation));
    if (d.snippet) card.append(el("div", "diag-snippet", d.snippet));
    if (d.fix_hint) card.append(el("div", "diag-expl", "Подсказка: " + d.fix_hint));
    if (d.line) {
      card.style.cursor = "pointer";
      card.title = "Перейти к строке " + d.line;
      card.addEventListener("click", () => {
        if (state.analysisTarget) openPath(cfgRelativePath(state.analysisTarget), false, d.line);
        else focusLine(d.line);
      });
    }
    box.append(card);
  }
}

// ---------------------------------------------------------------------------
// Trace
// ---------------------------------------------------------------------------
const TRACE_OUTCOMES = {
  activated: "стартовая схема",
  switched: "переход",
  matched: "условие совпало",
  skipped: "пропущено",
  "effects-only": "только эффекты",
  "no-match": "без перехода",
  "no-section": "секция не найдена",
  unknown: "неизвестное условие",
};

const TRACE_FIELDS = {
  active: "выбор стартовой схемы",
  on_info: "проверка инфопорций",
  on_signal: "проверка сигнала",
  on_timer: "проверка таймера",
  on_game_timer: "проверка игрового таймера",
  on_actor_dist_le: "актор близко и виден",
  on_actor_dist_ge: "актор далеко и виден",
  on_actor_dist_le_nvis: "актор близко без проверки видимости",
  on_actor_dist_ge_nvis: "актор далеко без проверки видимости",
  on_actor_in_zone: "актор в зоне",
  on_actor_not_in_zone: "актор вне зоны",
  on_actor_inside: "актор внутри",
  on_actor_outside: "актор снаружи",
  on_combat: "проверка боя",
  on_hit: "проверка попадания",
  on_death: "проверка смерти",
  on_use: "проверка использования",
};

function traceTime(ms) {
  return Number.isFinite(Number(ms)) ? `${Number(ms)} мс` : "—";
}

function pluralRu(n, one, few, many) {
  const value = Math.abs(Number(n));
  if (value % 10 === 1 && value % 100 !== 11) return one;
  if (value % 10 >= 2 && value % 10 <= 4 && (value % 100 < 10 || value % 100 >= 20)) return few;
  return many;
}

function traceField(field) {
  if (!field) return "—";
  return `${field} · ${TRACE_FIELDS[field] || "проверка условия"}`;
}

function traceOutcome(outcome) {
  return TRACE_OUTCOMES[outcome] || outcome || "событие";
}

function traceDetail(detail) {
  const text = String(detail || "").trim();
  const map = {
    "no transition matched": "Ни одно условие не совпало.",
    "section is nil": "Секция nil — активной схемы нет.",
    "activated": "Схема активирована.",
    "switched": "Выполнен переход в другую секцию.",
  };
  return map[text] || text;
}

function traceEventCard(event, step) {
  const card = el("div", "trace-item " + (event.outcome || ""));
  const head = el("div", "trace-head");
  head.append(
    el("span", "trace-step", `#${step}`),
    el("span", "trace-time", traceTime(event.time)),
    el("span", "trace-field", traceField(event.field)),
    el("span", "trace-outcome", traceOutcome(event.outcome)),
  );
  card.append(head);

  const place = [];
  if (event.section) place.push(`Секция: ${event.section}`);
  if (event.target) place.push(`→ ${event.target}`);
  if (place.length) card.append(el("div", "trace-detail", place.join("  ")));

  const detail = traceDetail(event.detail);
  if (detail && event.outcome !== "activated" && event.outcome !== "switched") {
    card.append(el("div", "trace-detail", detail));
  }
  if ((event.effects || []).length) card.append(el("div", "trace-effects", "Эффекты: " + event.effects.join(", ")));
  if (event.clause && event.clause.raw) card.append(el("div", "trace-clause", event.clause.raw));
  return card;
}

function renderTrace() {
  const box = $("trace");
  box.textContent = "";
  box.className = "scroll";
  const data = state.trace;
  if (!data) {
    box.className = "scroll empty";
    box.textContent = "Симуляция не запущена. Задайте инфопорции и нажмите «Начать симуляцию».";
    return;
  }

  const events = data.events || [];
  const finalSection = data.final && data.final.section ? data.final.section : "—";
  const transitions = events.filter((e) => e.outcome === "switched").length;
  const summary = el("div", "trace-item trace-summary");
  summary.append(el("div", "trace-detail", `${data.initial || "—"}  →  ${finalSection}`));
  summary.append(el("div", "trace-detail", `Событий: ${events.length} · переходов: ${transitions}`));
  for (const warning of data.warnings || []) summary.append(el("div", "warning", "! " + warning));
  box.append(summary);

  if (!events.length) {
    box.append(el("div", "trace-item no-match", "Переходов не было: за выбранные шаги ни одно условие не совпало."));
    return;
  }

  let index = 0;
  let step = 0;
  while (index < events.length) {
    const event = events[index];
    step += 1;
    if (event.outcome === "no-match") {
      let end = index;
      while (
        end + 1 < events.length
        && events[end + 1].outcome === "no-match"
        && events[end + 1].section === event.section
        && events[end + 1].field === event.field
        && (events[end + 1].detail || "") === (event.detail || "")
      ) {
        end += 1;
      }
      if (end > index) {
        const last = events[end];
        const card = el("div", "trace-item no-match");
        const head = el("div", "trace-head");
        head.append(
          el("span", "trace-step", `#${step}`),
          el("span", "trace-time", `${traceTime(event.time)}–${traceTime(last.time)}`),
          el("span", "trace-field", traceField(event.field)),
          el("span", "trace-outcome", `без перехода ×${end - index + 1}`),
        );
        card.append(head);
        if (event.section) card.append(el("div", "trace-detail", `Секция: ${event.section}`));
        card.append(el("div", "trace-detail", "Условие не совпало; схема осталась прежней."));
        box.append(card);
        index = end + 1;
        continue;
      }
    }
    box.append(traceEventCard(event, step));
    index += 1;
  }
}

// ---------------------------------------------------------------------------
// Graph
// ---------------------------------------------------------------------------
function renderGraph() {
  const box = $("graph");
  box.textContent = "";
  box.className = "scroll";
  const data = state.graph;
  if (!data) {
    box.className = "scroll empty";
    box.textContent = "Нет графа.";
    return;
  }
  const summary = el("div", "trace-item");
  summary.append(el("div", "trace-head", `узлов: ${data.nodes.length}, рёбер: ${data.edges.length}, недостижимых: ${data.unreachable.length}`));
  if (data.unreachable.length) summary.append(el("div", "warning", "недостижимые: " + data.unreachable.join(", ")));
  box.append(summary);
  box.append(renderGraphSvg(data));
  const detail = $("graph-detail");
  detail.className = "graph-detail muted";
  const res = state.meta && state.meta.resources;
  const stats = state.meta && state.meta.paths
    ? `AI-пути: ${state.meta.paths}${res ? ` · звуки ${res.sounds} · анимации ${res.animations} · диалоги ${res.dialogs}` : ""}`
    : "";
  detail.textContent = "Кликните по узлу графа." + (stats ? "  " + stats : "");
}

function showNodeDetail(node, data) {
  const detail = $("graph-detail");
  if (!detail) return;
  detail.className = "graph-detail";
  detail.textContent = "";
  detail.append(el("div", "trace-field", node.name));
  detail.append(el("div", "trace-detail", `scheme: ${node.scheme || "—"}  reachable: ${node.reachable ? "yes" : "no"}  exists: ${node.exists ? "yes" : "no"}`));
  const incoming = data.edges.filter((e) => e.target.toLowerCase() === node.name.toLowerCase());
  const outgoing = data.edges.filter((e) => e.source.toLowerCase() === node.name.toLowerCase());
  detail.append(el("div", "trace-detail", `incoming: ${incoming.length}, outgoing: ${outgoing.length}`));
  for (const edge of outgoing) {
    const line = el("div", "trace-detail", `→ ${edge.target}  (${edge.field})${edge.missing ? "  [MISSING]" : ""}`);
    if (edge.missing) line.classList.add("warning");
    detail.append(line);
  }
  for (const edge of incoming) detail.append(el("div", "trace-detail", `← ${edge.source}  (${edge.field})`));
}

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
  return node;
}

function renderGraphSvg(data) {
  if (state.graphKey !== state.currentPath) {
    state.graphNodeOffsets = {};
    state.graphKey = state.currentPath;
  }
  const offsets = state.graphNodeOffsets;
  const byName = new Map(data.nodes.map((n) => [n.name.toLowerCase(), n]));
  const adjacency = new Map();
  const incoming = new Map();
  const outdegree = new Map();
  for (const node of data.nodes) {
    const key = node.name.toLowerCase();
    adjacency.set(key, []);
    incoming.set(key, []);
    outdegree.set(key, 0);
  }
  for (const edge of data.edges) {
    const source = edge.source.toLowerCase();
    const target = edge.target.toLowerCase();
    if (!adjacency.has(source)) adjacency.set(source, []);
    adjacency.get(source).push(edge);
    if (!incoming.has(target)) incoming.set(target, []);
    incoming.get(target).push(edge);
    outdegree.set(source, (outdegree.get(source) || 0) + 1);
  }
  const depth = new Map();
  const queue = ["[logic]"];
  depth.set("[logic]", 0);
  while (queue.length) {
    const current = queue.shift();
    for (const edge of adjacency.get(current) || []) {
      const target = edge.target.toLowerCase();
      if (!byName.has(target) && target !== "[logic]") continue;
      if (!depth.has(target)) {
        depth.set(target, depth.get(current) + 1);
        queue.push(target);
      }
    }
  }
  let maxDepth = Math.max(0, ...Array.from(depth.values()));
  for (const node of data.nodes) {
    const key = node.name.toLowerCase();
    if (!depth.has(key)) depth.set(key, maxDepth + 1);
  }
  // Sink helpers (danger_condition, wounded, death, ...) are placed to the
  // right of every state pointing at them so converging paths stay visible.
  for (const node of data.nodes) {
    const key = node.name.toLowerCase();
    if (key === "[logic]" || (outdegree.get(key) || 0) > 0) continue;
    let parentDepth = -1;
    for (const edge of incoming.get(key) || []) {
      parentDepth = Math.max(parentDepth, depth.get(edge.source.toLowerCase()) ?? -1);
    }
    if (parentDepth >= 0) depth.set(key, Math.max(depth.get(key) || 0, parentDepth + 1));
  }
  maxDepth = Math.max(0, ...Array.from(depth.values()));
  const groups = new Map();
  for (const node of data.nodes) {
    const d = depth.get(node.name.toLowerCase()) ?? maxDepth + 1;
    if (!groups.has(d)) groups.set(d, []);
    groups.get(d).push(node);
  }
  const levels = [...groups.keys()].sort((a, b) => a - b);
  for (const level of levels) groups.get(level).sort((a, b) => a.name.localeCompare(b.name));
  // Barycenter ordering keeps branches that converge on one helper close
  // together instead of scattering them by alphabet.
  const rowIndex = new Map();
  for (let pass = 0; pass < 4; pass += 1) {
    for (const level of levels) {
      const group = groups.get(level);
      if (level === levels[0]) {
        group.forEach((node, index) => rowIndex.set(node.name.toLowerCase(), index));
        continue;
      }
      const score = new Map();
      for (const node of group) {
        const key = node.name.toLowerCase();
        const parents = (incoming.get(key) || [])
          .map((edge) => rowIndex.get(edge.source.toLowerCase()))
          .filter((value) => value !== undefined);
        score.set(key, parents.length
          ? parents.reduce((sum, value) => sum + value, 0) / parents.length
          : group.length + node.name.length / 1000);
      }
      group.sort((a, b) => (score.get(a.name.toLowerCase()) - score.get(b.name.toLowerCase()))
        || a.name.localeCompare(b.name));
      group.forEach((node, index) => rowIndex.set(node.name.toLowerCase(), index));
    }
  }
  const nodeW = 190, nodeH = 26, gapX = 60, gapY = 10;
  let maxRows = 1;
  for (const group of groups.values()) maxRows = Math.max(maxRows, group.length);
  const width = (maxDepth + 1) * (nodeW + gapX) + 20;
  const height = maxRows * (nodeH + gapY) + 20;
  const positions = new Map();
  const svg = svgEl("svg", {
    class: "graph-svg",
    viewBox: `0 0 ${width} ${height}`,
    width,
    height,
    preserveAspectRatio: "xMinYMin meet",
  });
  const defs = svgEl("defs");
  const marker = svgEl("marker", { id: "arrow", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" });
  const markerPath = svgEl("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: "#5f7186" });
  marker.append(markerPath);
  defs.append(marker);
  svg.append(defs);
  for (const [d, group] of groups) {
    group.sort((a, b) => a.name.localeCompare(b.name));
    group.forEach((node, index) => {
      positions.set(node.name.toLowerCase(), { x: 10 + d * (nodeW + gapX), y: 10 + index * (nodeH + gapY), node });
    });
  }
  const edgeViews = [];
  const nodeViews = new Map();
  const edgePath = (sourceKey, targetKey) => {
    const source = positions.get(sourceKey);
    const target = positions.get(targetKey);
    if (!source || !target) return "";
    const so = offsets[sourceKey] || { x: 0, y: 0 };
    const to = offsets[targetKey] || { x: 0, y: 0 };
    const x1 = source.x + so.x + nodeW;
    const y1 = source.y + so.y + nodeH / 2;
    const x2 = target.x + to.x;
    const y2 = target.y + to.y + nodeH / 2;
    return `M ${x1} ${y1} C ${x1 + gapX / 2} ${y1}, ${x2 - gapX / 2} ${y2}, ${x2} ${y2}`;
  };
  for (const edge of data.edges) {
    const sourceKey = edge.source.toLowerCase();
    const targetKey = edge.target.toLowerCase();
    if (!positions.has(sourceKey) || !positions.has(targetKey)) continue;
    const path = svgEl("path", {
      d: "",
      fill: "none",
      stroke: edge.missing ? "#ff5f5f" : "#5f7186",
      "stroke-width": 1.1,
      "marker-end": "url(#arrow)",
      opacity: edge.missing ? 0.9 : 0.55,
    });
    const title = svgEl("title", {});
    title.textContent = `${edge.source} --${edge.field}--> ${edge.target}`;
    path.append(title);
    svg.append(path);
    edgeViews.push({ edge, path, sourceKey, targetKey });
  }
  for (const node of data.nodes) {
    const key = node.name.toLowerCase();
    const pos = positions.get(key);
    if (!pos) continue;
    const cls = node.is_logic ? "logic" : (!node.exists ? "missing" : (!node.reachable ? "unreachable" : "reachable"));
    const g = svgEl("g", { class: "graph-node " + cls + (state.activeNode === node.name ? " active" : "") });
    g.append(svgEl("rect", { x: pos.x, y: pos.y, width: nodeW, height: nodeH, rx: 6 }));
    const text = svgEl("text", { x: pos.x + 7, y: pos.y + 17 });
    text.textContent = node.name.length > 26 ? node.name.slice(0, 25) + "…" : node.name;
    g.append(text);
    const title = svgEl("title", {});
    title.textContent = `${node.name}\nscheme: ${node.scheme || "—"}${node.reachable ? "" : "\nunreachable"}${node.exists ? "" : "\nmissing"}`;
    g.append(title);
    g.__graphNode = node;
    g.__graphData = data;
    g.__graphKey = key;
    svg.append(g);
    nodeViews.set(key, g);
  }
  const updateNodePositions = () => {
    for (const item of edgeViews) item.path.setAttribute("d", edgePath(item.sourceKey, item.targetKey));
    for (const [key, g] of nodeViews) {
      const off = offsets[key] || { x: 0, y: 0 };
      g.setAttribute("transform", `translate(${off.x} ${off.y})`);
    }
  };
  updateNodePositions();
  const setEdgeHighlight = (name) => {
    const key = name.toLowerCase();
    for (const item of edgeViews) {
      const connected = item.sourceKey === key || item.targetKey === key;
      item.path.setAttribute("opacity", connected ? "0.95" : "0.12");
      item.path.setAttribute("stroke-width", connected ? "2.1" : "1.1");
      item.path.setAttribute("stroke", connected ? "#7cc4ff" : (item.edge.missing ? "#ff5f5f" : "#5f7186"));
    }
  };
  if (state.activeNode) setEdgeHighlight(state.activeNode);

  const wrap = el("div", "graph-wrap");
  const canvas = el("div", "graph-canvas");
  canvas.append(svg);
  wrap.append(canvas);

  // Free pan/zoom plus draggable nodes.
  let tx = 0, ty = 0, scale = 1;
  const apply = () => { canvas.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`; };
  const fit = () => {
    const rect = wrap.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    let minX = 0, minY = 0, maxX = width, maxY = height;
    for (const [key, pos] of positions) {
      const off = offsets[key] || { x: 0, y: 0 };
      minX = Math.min(minX, pos.x + off.x);
      minY = Math.min(minY, pos.y + off.y);
      maxX = Math.max(maxX, pos.x + off.x + nodeW);
      maxY = Math.max(maxY, pos.y + off.y + nodeH);
    }
    const bboxW = Math.max(1, maxX - minX);
    const bboxH = Math.max(1, maxY - minY);
    const availableW = Math.max(40, rect.width - 28);
    const availableH = Math.max(40, rect.height - 56);
    scale = Math.min(1.5, Math.max(0.18, Math.min(availableW / bboxW, availableH / bboxH)));
    tx = (rect.width - bboxW * scale) / 2 - minX * scale;
    ty = 34 + Math.min(90, Math.max(0, (availableH - bboxH * scale) / 2)) - minY * scale;
    apply();
  };
  wrap.__fitGraph = fit;
  let fitted = false;
  const ensureFit = () => {
    if (fitted || !wrap.isConnected) return;
    const rect = wrap.getBoundingClientRect();
    if (!rect.width || !rect.height) {
      requestAnimationFrame(ensureFit);
      return;
    }
    fitted = true;
    fit();
  };
  requestAnimationFrame(ensureFit);
  setTimeout(ensureFit, 80);
  const activateNode = (nodeEl) => {
    state.activeNode = nodeEl.__graphNode.name;
    for (const g of document.querySelectorAll(".graph-node")) g.classList.toggle("active", g === nodeEl);
    setEdgeHighlight(nodeEl.__graphNode.name);
    showNodeDetail(nodeEl.__graphNode, nodeEl.__graphData);
    if (nodeEl.__graphNode.line) focusSection(nodeEl.__graphNode.line);
  };
  let drag = null;
  let dragNode = null;
  let moved = false;
  let suppressClick = false;
  wrap.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    if (event.target.closest && event.target.closest(".graph-controls")) return;
    const nodeEl = event.target.closest ? event.target.closest(".graph-node") : null;
    if (nodeEl && nodeEl.__graphNode) {
      event.preventDefault();
      const key = nodeEl.__graphKey;
      const off = offsets[key] || { x: 0, y: 0 };
      dragNode = {
        el: nodeEl, key, startX: event.clientX, startY: event.clientY,
        ox: off.x, oy: off.y,
      };
      moved = false;
      suppressClick = false;
      wrap.setPointerCapture(event.pointerId);
      return;
    }
    event.preventDefault();
    drag = { x: event.clientX, y: event.clientY, tx, ty };
    moved = false;
    wrap.classList.add("panning");
    wrap.setPointerCapture(event.pointerId);
  });
  wrap.addEventListener("pointermove", (event) => {
    if (dragNode) {
      const dx = event.clientX - dragNode.startX;
      const dy = event.clientY - dragNode.startY;
      if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      offsets[dragNode.key] = { x: dragNode.ox + dx / scale, y: dragNode.oy + dy / scale };
      updateNodePositions();
      return;
    }
    if (!drag) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 4) moved = true;
    tx = drag.tx + dx;
    ty = drag.ty + dy;
    apply();
  });
  const finishNodeDrag = () => {
    if (!dragNode) return;
    const nodeEl = dragNode.el;
    const didMove = moved;
    dragNode = null;
    if (didMove) {
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 0);
    } else {
      activateNode(nodeEl);
    }
  };
  const stopPan = () => {
    if (!drag) return;
    drag = null;
    wrap.classList.remove("panning");
    if (moved) {
      suppressClick = true;
      setTimeout(() => { suppressClick = false; }, 0);
    }
  };
  wrap.addEventListener("pointerup", () => {
    if (dragNode) finishNodeDrag();
    else stopPan();
  });
  wrap.addEventListener("pointercancel", () => {
    drag = null;
    dragNode = null;
    wrap.classList.remove("panning");
  });
  wrap.addEventListener("click", (event) => {
    if (!suppressClick) return;
    event.stopPropagation();
    event.preventDefault();
  }, true);
  wrap.addEventListener("wheel", (event) => {
    if (event.target.closest && event.target.closest(".graph-controls")) return;
    event.preventDefault();
    const old = scale;
    scale = Math.min(3, Math.max(0.18, scale - event.deltaY * 0.0015));
    const rect = wrap.getBoundingClientRect();
    const mx = event.clientX - rect.left;
    const my = event.clientY - rect.top;
    tx = mx - (mx - tx) * (scale / old);
    ty = my - (my - ty) * (scale / old);
    apply();
  }, { passive: false });
  const controls = el("div", "graph-controls");
  controls.append(button("−", "ghost", () => { scale = Math.max(0.18, scale - 0.15); apply(); }));
  controls.append(button("+", "ghost", () => { scale = Math.min(3, scale + 0.15); apply(); }));
  controls.append(button("По размеру", "ghost", fit));
  controls.append(button("Сброс", "ghost", () => { tx = 0; ty = 0; scale = 1; apply(); }));
  for (const control of controls.querySelectorAll("button")) {
    const labels = { "−": "Уменьшить масштаб", "+": "Увеличить масштаб", "По размеру": "Вписать весь граф", "Сброс": "Сбросить масштаб и сдвиг" };
    control.title = labels[control.textContent] || "";
  }
  wrap.title = "Колесо — масштаб, перетаскивание фона — сдвиг, узла — перемещение";
  wrap.append(controls);
  apply();

  const legend = el("div", "graph-legend");
  for (const [cls, text] of [["logic", "[logic]"], ["reachable", "reachable"], ["unreachable", "unreachable"], ["missing", "missing"]]) {
    const item = el("span", "legend-item");
    item.append(el("span", "legend-dot " + cls), document.createTextNode(text));
    legend.append(item);
  }
  wrap.append(legend);
  return wrap;
}

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------
function activateSideTab(view) {
  for (const tab of document.querySelectorAll(".side-tab")) tab.classList.toggle("active", tab.dataset.view === view);
  for (const body of document.querySelectorAll(".side-view")) body.classList.toggle("active", body.id === view + "-view");
  document.querySelector(".layout").classList.toggle("catalog-mode", view === "catalog");
  document.querySelector(".layout").classList.toggle("check-mode", view === "check");
  if (view === "spawn" && !state.spawn.length) loadSpawn();
  if (view === "gulag" && !state.gulag.length) loadGulag();
}

function init() {
  const saved = localStorage.getItem("xr_logic_lab_editor");
  $("editor").value = saved || SAMPLE;
  renderHighlight();
  $("editor").addEventListener("input", () => {
    state.dirty = true;
    state.activeRange = null;
    invalidateSimulation();
    localStorage.setItem("xr_logic_lab_editor", $("editor").value);
    renderHighlight();
    clearSymbol();
  });
  $("editor").addEventListener("scroll", () => {
    const pre = $("editor-highlight");
    pre.scrollTop = $("editor").scrollTop;
    pre.scrollLeft = $("editor").scrollLeft;
    const numbers = $("line-numbers");
    if (numbers) numbers.scrollTop = $("editor").scrollTop;
    updateSectionHighlight();
    clearSymbol();
  });

  $("btn-check").addEventListener("click", analyze);
  $("btn-sim-start").addEventListener("click", startSimulation);
  $("btn-sim-reset").addEventListener("click", resetSimulation);
  for (const id of ["sim-infos", "sim-dist", "sim-steps", "sim-dt", "sim-seed"]) {
    $(id).addEventListener("input", invalidateSimulation);
  }
  for (const id of ["sim-see", "sim-inside"]) {
    $(id).addEventListener("change", invalidateSimulation);
  }
  $("btn-open-cfg").addEventListener("click", () => {
    if (state.spawnCfg && state.spawnCfg.path) openCfgPath(state.spawnCfg.path);
  });
  $("btn-new").addEventListener("click", newFile);
  $("btn-open").addEventListener("click", openLocalFile);
  $("btn-save").addEventListener("click", saveFile);
  $("file-input").addEventListener("change", () => {
    const file = $("file-input").files && $("file-input").files[0];
    if (file) loadLocalFile(file);
  });
  $("btn-editor").addEventListener("click", showEditor);
  $("btn-graph-detail").addEventListener("click", () => {
    const card = document.querySelector(".graph-card");
    const expanded = card.classList.toggle("graph-expanded");
    $("btn-graph-detail").textContent = expanded ? "Свернуть" : "Развернуть";
    $("btn-graph-detail").title = expanded ? "Свернуть граф" : "Развернуть граф на всё окно";
    const refit = () => {
      const wrap = document.querySelector(".graph-wrap");
      if (wrap && wrap.__fitGraph) wrap.__fitGraph();
    };
    refit();
    setTimeout(refit, 80);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const card = document.querySelector(".graph-card.graph-expanded");
    if (!card) return;
    card.classList.remove("graph-expanded");
    $("btn-graph-detail").textContent = "Развернуть";
    $("btn-graph-detail").title = "Развернуть граф на всё окно";
    const refit = () => {
      const wrap = document.querySelector(".graph-wrap");
      if (wrap && wrap.__fitGraph) wrap.__fitGraph();
    };
    refit();
    setTimeout(refit, 80);
  });
  $("btn-corpus").addEventListener("click", openCheckTab);
  $("btn-check-refresh").addEventListener("click", () => runCorpus(true));
  $("check-filter").addEventListener("input", renderCheckList);
  $("btn-gamedata").addEventListener("click", () => showSetup(true));
  $("setup-connect").addEventListener("click", () => connectGamedata($("setup-path").value));
  $("setup-path").addEventListener("keydown", (event) => {
    if (event.key === "Enter") connectGamedata($("setup-path").value);
  });
  $("modal-close").addEventListener("click", closeModal);
  $("modal").addEventListener("click", (event) => { if (event.target === $("modal")) closeModal(); });
  $("btn-xl").addEventListener("click", showXlCodes);
  $("btn-trace-help").addEventListener("click", () => showDocModal("Трассировка", "TRACE.md"));
  $("btn-example").addEventListener("click", () => {
    $("editor").value = SAMPLE;
    state.currentPath = null;
    state.fileExternal = true;
    state.dirty = true;
    $("current-file").textContent = "LTX (пример)";
    localStorage.setItem("xr_logic_lab_editor", SAMPLE);
    hideCfg();
    renderHighlight();
    analyze();
  });
  $("btn-clear").addEventListener("click", () => {
    $("editor").value = "";
    state.dirty = true;
    localStorage.setItem("xr_logic_lab_editor", "");
    renderHighlight();
    clearSymbol();
    setStatus("очищено");
  });
  $("scheme-filter").addEventListener("input", renderSchemeList);
  $("spawn-filter").addEventListener("input", renderSpawnList);
  $("gulag-filter").addEventListener("input", renderGulagList);
  for (const tab of document.querySelectorAll(".side-tab")) {
    tab.addEventListener("click", () => {
      if (tab.dataset.view === "check") openCheckTab();
      else activateSideTab(tab.dataset.view);
    });
  }
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !$("modal").classList.contains("hidden")) {
      closeModal();
    } else if (event.ctrlKey && event.key === "Enter") {
      event.preventDefault();
      analyze();
    } else if (event.ctrlKey && event.key.toLowerCase() === "s") {
      event.preventDefault();
      saveFile();
    } else if (event.key === "F8") {
      event.preventDefault();
      analyze();
    }
  });
  bindSymbolHover();
  checkHealth();
}

init();
