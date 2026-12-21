"use strict";

const AUTOCOMPLETE_ITEMS = [
  // Keywords
  { label: "create", kind: "keyword", insert: "create " },
  { label: "let", kind: "keyword", insert: "let " },
  { label: "fn", kind: "keyword", insert: "fn " },
  { label: "return", kind: "keyword", insert: "return " },
  { label: "for", kind: "keyword", insert: "for i in 0..6 {\n    \n}" },
  { label: "if", kind: "keyword", insert: "if " },
  { label: "else", kind: "keyword", insert: "else {\n    \n}" },
  { label: "True", kind: "const", insert: "True" },
  { label: "False", kind: "const", insert: "False" },
  // Primitives
  { label: "cube", kind: "primitive", insert: "cube(2)" },
  { label: "sphere", kind: "primitive", insert: "sphere(radius: 1.0, segments: 16, rings: 12)" },
  { label: "cylinder", kind: "primitive", insert: "cylinder(radius: 1.0, height: 2.0, segments: 24)" },
  { label: "cone", kind: "primitive", insert: "cone(radius: 1.0, height: 2.0, segments: 24)" },
  { label: "pyramid", kind: "primitive", insert: "pyramid(base: 2.0, height: 2.0, sides: 4)" },
  { label: "plane", kind: "primitive", insert: "plane(10, 10, subdivisions: 4)" },
  // Transforms & Scene
  { label: "move", kind: "transform", insert: "move(0, 1, 0)" },
  { label: "rotate", kind: "transform", insert: "rotate(0, 45, 0)" },
  { label: "scale", kind: "transform", insert: "scale(1, 1, 1)" },
  { label: "name", kind: "scene", insert: 'name("object")' },
  { label: "color", kind: "scene", insert: 'color("#F5CD30")' },
  { label: "material", kind: "scene", insert: 'material("textures/stone.png")' },
  { label: "merge", kind: "scene", insert: "merge()" },
  { label: "group", kind: "scene", insert: 'group("grp", )' },
  { label: "export", kind: "scene", insert: 'export("out/model.glb")' },
  { label: "load", kind: "scene", insert: 'load("models/model.obj")' },
  { label: "info", kind: "scene", insert: "info()" },
  // Templates & Cloning
  { label: "template", kind: "template", insert: "template()" },
  { label: "pub", kind: "template", insert: "pub(True)" },
  { label: "import", kind: "template", insert: 'import("dirt_block")' },
  { label: "clone", kind: "clone", insert: "clone(obj):\n    count(9)\n    area(expand)" },
  { label: "count", kind: "clone", insert: "count(9)" },
  { label: "area", kind: "clone", insert: "area(expand)" },
  // Area types
  ...["expand", "grid", "line", "stack", "wall", "circle", "spiral", "hex", "scatter", "terrain", "cube_grid"].map((a) => ({
    label: a,
    kind: "area",
    insert: a,
  })),
  // Math / Util
  { label: "sin", kind: "math", insert: "sin(" },
  { label: "cos", kind: "math", insert: "cos(" },
  { label: "sqrt", kind: "math", insert: "sqrt(" },
  { label: "rad", kind: "math", insert: "rad(" },
  { label: "str", kind: "util", insert: "str(" },
  { label: "push", kind: "util", insert: "push(" },
  { label: "print", kind: "util", insert: "print(" },
  { label: "println", kind: "util", insert: 'println("Hello world")' },
  { label: "PI", kind: "const", insert: "PI" },
  { label: "TAU", kind: "const", insert: "TAU" },
];

const DEFAULT_SCRIPT = `// Welcome to NodeLang 3D Studio!
// Edit code below for realtime 3D preview.

create dirt = cube(1.0, 0.78, 1.0):
    move(0, 0.39, 0)
    color("#8B5A2B")
    name("dirt")

create grass = cube(1.0, 0.22, 1.0):
    move(0, 0.89, 0)
    color("#55AA44")
    name("grass")

create block = template(dirt, grass)

clone(block):
    count(25)
    area(terrain)
`;

const KW_RE = /^(create|let|fn|return|if|else|for|in|true|false|True|False|null)$/;
const PRIM_RE = /^(cube|sphere|cylinder|cone|pyramid|plane)$/;
const FN_RE = /^(move|translate|rotate|scale|name|color|material|merge|group|export|load|info|template|pub|import|clone|count|area|sin|cos|tan|sqrt|abs|min|max|floor|ceil|round|pow|rad|deg|print|println|str|int|float|len|push|range)$/;
const AREA_RE = /^(expand|grid|line|stack|wall|circle|spiral|hex|scatter|terrain|cube_grid)$/;
const CONST_RE = /^(PI|pi|TAU)$/;

function escHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function highlightNodeLang(code) {
  let out = "";
  let i = 0;
  const n = code.length;
  while (i < n) {
    const ch = code[i];
    const next = i + 1 < n ? code[i + 1] : "";
    if (ch === "#" || (ch === "/" && next === "/")) {
      let j = i;
      while (j < n && code[j] !== "\n") j += 1;
      out += `<span class="tok-com">${escHtml(code.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (ch === "/" && next === "*") {
      let j = code.indexOf("*/", i + 2);
      j = j === -1 ? n : j + 2;
      out += `<span class="tok-com">${escHtml(code.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (ch === '"') {
      let j = i + 1;
      while (j < n) {
        if (code[j] === "\\" && j + 1 < n) {
          j += 2;
          continue;
        }
        if (code[j] === '"') {
          j += 1;
          break;
        }
        j += 1;
      }
      out += `<span class="tok-str">${escHtml(code.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (ch >= "0" && ch <= "9") {
      let j = i + 1;
      while (j < n && /[0-9_.]/.test(code[j])) j += 1;
      out += `<span class="tok-num">${escHtml(code.slice(i, j))}</span>`;
      i = j;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(code[j])) j += 1;
      const word = code.slice(i, j);
      const rest = code.slice(j);
      if (KW_RE.test(word)) out += `<span class="tok-kw">${word}</span>`;
      else if (PRIM_RE.test(word)) out += `<span class="tok-prim">${word}</span>`;
      else if (FN_RE.test(word)) out += `<span class="tok-fn">${word}</span>`;
      else if (AREA_RE.test(word)) out += `<span class="tok-area">${word}</span>`;
      else if (CONST_RE.test(word)) out += `<span class="tok-const">${word}</span>`;
      else if (/^\s*:(?!\s*(?:\/\/.*|#.*)?$)/.test(rest)) out += `<span class="tok-param">${word}</span>`;
      else out += escHtml(word);
      i = j;
      continue;
    }
    if ((ch === "-" && next === ">") || (ch === "|" && next === ">")) {
      out += `<span class="tok-op">${escHtml(ch + next)}</span>`;
      i += 2;
      continue;
    }
    if ("+-*/%=<>!".includes(ch)) {
      out += `<span class="tok-op">${escHtml(ch)}</span>`;
      i += 1;
      continue;
    }
    out += escHtml(ch);
    i += 1;
  }
  return out + "\n";
}

// ---- App state ----
let viewer = null;
let activeFile = null;
let activeModel = null;
let isDirty = false;
let runTimer = null;
let acMatches = [];
let acIndex = 0;
let acPrefixStart = 0;
let currentBrowsePath = "";
let hasLoadedOnce = false;

const el = (id) => document.getElementById(id);

async function apiGet(url) {
  const res = await fetch(url);
  return res.json();
}

async function apiPost(url, payload) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.json();
}

function updateEditorVisuals() {
  const ed = el("codeEditor");
  const code = ed.value;
  el("editorHighlight").innerHTML = highlightNodeLang(code);
  const lines = code.split("\n").length;
  let gutter = "";
  for (let i = 1; i <= lines; i += 1) gutter += `${i}\n`;
  el("editorGutter").textContent = gutter;
  updateCursorPos();
}

function syncScroll() {
  const ed = el("codeEditor");
  el("editorHighlight").scrollTop = ed.scrollTop;
  el("editorHighlight").scrollLeft = ed.scrollLeft;
  el("editorGutter").scrollTop = ed.scrollTop;
}

function updateCursorPos() {
  const ed = el("codeEditor");
  const before = ed.value.slice(0, ed.selectionStart);
  const lines = before.split("\n");
  el("cursorPos").textContent = `Ln ${lines.length}, Col ${lines[lines.length - 1].length + 1}`;
}

function setDirty(dirty) {
  isDirty = dirty;
  el("dirtyDot").classList.toggle("hidden", !dirty);
}

function setStatus(msg, isError = false) {
  const st = el("statusText");
  st.textContent = msg;
  st.className = isError ? "status-err" : "status-ok";
}

function updateHud(meshJson) {
  if (!meshJson || !meshJson.stats) {
    el("hudParts").textContent = "Parts: 0";
    el("hudVerts").textContent = "Verts: 0";
    el("hudFaces").textContent = "Faces: 0";
    el("hudSize").textContent = "Size: 0 × 0 × 0";
    el("meshCountBadge").textContent = "0";
    el("meshList").innerHTML = "";
    return;
  }
  const st = meshJson.stats;
  el("hudParts").textContent = `Parts: ${st.parts}`;
  el("hudVerts").textContent = `Verts: ${st.vertices}`;
  el("hudFaces").textContent = `Faces: ${st.faces}`;
  el("hudSize").textContent = `Size: ${st.size[0]} × ${st.size[1]} × ${st.size[2]}`;
  el("meshCountBadge").textContent = String(st.parts);

  const list = el("meshList");
  list.innerHTML = "";
  (meshJson.parts || []).forEach((part, idx) => {
    const li = document.createElement("li");
    li.className = "mesh-item";
    const rgb = part.color.map((c) => Math.round(c * 255));
    const meta = document.createElement("div");
    meta.className = "mesh-meta";
    meta.innerHTML = `<span class="swatch" style="background:rgb(${rgb[0]},${rgb[1]},${rgb[2]})"></span><span class="file-name" title="${part.name}">${part.name}</span>`;
    meta.onclick = () => {
      viewer.selectedPart = viewer.selectedPart === idx ? -1 : idx;
      document.querySelectorAll(".mesh-item").forEach((m, mi) => m.classList.toggle("active", mi === viewer.selectedPart));
    };
    const eye = document.createElement("button");
    eye.className = "eye-btn";
    eye.textContent = "👁";
    eye.title = "Toggle visibility";
    eye.onclick = (e) => {
      e.stopPropagation();
      const vp = viewer.parts[idx];
      if (vp) {
        vp.visible = !vp.visible;
        eye.style.opacity = vp.visible ? "1" : "0.35";
      }
    };
    li.appendChild(meta);
    li.appendChild(eye);
    list.appendChild(li);
  });
}

async function runCode(autoFit = false) {
  const code = el("codeEditor").value;
  const overlay = el("viewerMessage");
  if (!code.trim()) {
    overlay.classList.add("hidden");
    activeModel = null;
    viewer.setMesh(null);
    updateHud(null);
    setStatus("Ready — blank editor");
    return;
  }
  setStatus("Running...");
  const res = await apiPost("/api/run", {
    content: code,
    path: activeFile,
    saveExports: false,
  });
  if (!res.ok) {
    const msg = res.error ? `${res.error.kind} (Ln ${res.error.line}:${res.error.col}): ${res.error.message}` : "Execution failed";
    setStatus(msg, true);
    overlay.textContent = res.error && res.error.formatted ? res.error.formatted : msg;
    overlay.classList.remove("hidden");
    return;
  }
  overlay.classList.add("hidden");
  activeModel = null;
  if (res.mesh) {
    viewer.setMesh(res.mesh, autoFit || !hasLoadedOnce);
    hasLoadedOnce = true;
    updateHud(res.mesh);
    setStatus(`OK — ${res.mesh.stats.parts} parts, ${res.mesh.stats.faces} faces`);
  } else {
    setStatus("OK (no Mesh output)");
  }
}

function ensureEditorVisible() {
  const main = el("studioMain");
  if (main.classList.contains("layout-viewer")) {
    document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.layout === "split"));
    main.className = "studio layout-split";
    requestAnimationFrame(() => viewer.resize());
  }
}

async function applyCompiled3DResult(res, label) {
  if (!res.ok) {
    setStatus(res.error || "Failed to compile 3D model", true);
    return;
  }
  activeFile = null;
  activeModel = null;
  el("activeFileLabel").textContent = res.suggestedName || "compiled.node";
  el("codeEditor").value = res.code || "";
  setDirty(true);
  updateEditorVisuals();
  ensureEditorVisible();
  highlightActiveItems();
  if (res.savedAsset) {
    await loadWorkspace();
  }
  await runCode(true);
  const s = res.summary || {};
  if (s.needsSourceFile) {
    setStatus(`Compiled ${label} → ${res.suggestedName} (load wrapper, ${s.parts || 0} parts)`);
  } else {
    setStatus(`Compiled ${label} → ${res.suggestedName} (${s.primitivesDetected || 0}/${s.parts || 0} primitives)`);
  }
}

async function compileWorkspaceModel(rel) {
  setStatus(`Compiling ${rel} → .node...`);
  const res = await apiPost("/api/compile-3d", { modelPath: rel });
  await applyCompiled3DResult(res, rel);
}

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

async function loadWorkspace() {
  const data = await apiGet("/api/workspace");
  el("workspacePath").textContent = data.root;
  el("workspacePath").title = data.root;

  const nodeList = el("nodeFileList");
  nodeList.innerHTML = "";
  (data.nodeFiles || []).forEach((rel) => {
    const li = document.createElement("li");
    li.className = `file-item${rel === activeFile ? " active" : ""}`;
    li.innerHTML = `<span class="file-name" title="${rel}">${rel}</span>`;
    li.onclick = () => openNodeFile(rel);
    nodeList.appendChild(li);
  });

  const modelList = el("modelFileList");
  modelList.innerHTML = "";
  (data.modelFiles || []).forEach((rel) => {
    const li = document.createElement("li");
    li.className = `file-item${rel === activeModel ? " active" : ""}`;
    const nameSpan = document.createElement("span");
    nameSpan.className = "file-name";
    nameSpan.title = rel;
    nameSpan.textContent = rel;
    const compileBtn = document.createElement("button");
    compileBtn.className = "compile-btn";
    compileBtn.textContent = "→ .node";
    compileBtn.title = `Compile ${rel} into editable .node code`;
    compileBtn.onclick = (e) => {
      e.stopPropagation();
      compileWorkspaceModel(rel);
    };
    li.appendChild(nameSpan);
    li.appendChild(compileBtn);
    li.onclick = () => openModelFile(rel);
    modelList.appendChild(li);
  });
}

async function openNodeFile(rel) {
  const res = await apiGet(`/api/file?path=${encodeURIComponent(rel)}`);
  if (res.error) {
    setStatus(res.error, true);
    return;
  }
  activeFile = res.path;
  activeModel = null;
  el("activeFileLabel").textContent = res.path;
  el("codeEditor").value = res.content;
  setDirty(false);
  updateEditorVisuals();
  highlightActiveItems();
  await runCode(true);
}

async function openModelFile(rel) {
  setStatus(`Loading ${rel}...`);
  const res = await apiGet(`/api/model?path=${encodeURIComponent(rel)}`);
  if (!res.ok) {
    setStatus(res.error || "Failed to load model", true);
    return;
  }
  activeModel = res.path;
  el("viewerMessage").classList.add("hidden");
  viewer.setMesh(res.mesh, true);
  hasLoadedOnce = true;
  updateHud(res.mesh);
  highlightActiveItems();
  setStatus(`Viewing ${res.path}`);
}

function highlightActiveItems() {
  document.querySelectorAll("#nodeFileList .file-item").forEach((elItem) => {
    const label = elItem.querySelector(".file-name");
    elItem.classList.toggle("active", (label ? label.textContent : elItem.textContent) === activeFile);
  });
  document.querySelectorAll("#modelFileList .file-item").forEach((elItem) => {
    const label = elItem.querySelector(".file-name");
    elItem.classList.toggle("active", (label ? label.textContent : elItem.textContent) === activeModel);
  });
}

async function saveActiveFile() {
  let target = activeFile;
  if (!target) {
    target = prompt("Save new file as (relative path):", "model.node");
    if (!target) return;
    if (!target.endsWith(".node")) target += ".node";
  }
  const res = await apiPost("/api/file", { path: target, content: el("codeEditor").value });
  if (!res.ok) {
    setStatus(res.error || "Save failed", true);
    return;
  }
  activeFile = res.path;
  el("activeFileLabel").textContent = res.path;
  setDirty(false);
  setStatus(`Saved ${res.path}`);
  await loadWorkspace();
}

async function exportCurrent() {
  const fmt = el("exportFormat").value || "glb";
  const payload = activeModel
    ? { modelPath: activeModel, format: fmt }
    : { content: el("codeEditor").value, path: activeFile, format: fmt, name: activeFile || "model" };

  const res = await fetch("/api/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: "Export failed" }));
    setStatus(err.error || (err.error && err.error.message) || "Export failed", true);
    return;
  }
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : `model.${fmt}`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
  setStatus(`Exported ${filename}`);
}

// ---- Autocomplete ----
function hideAutocomplete() {
  el("autocompleteMenu").classList.add("hidden");
  acMatches = [];
}

function showAutocomplete() {
  const ed = el("codeEditor");
  const pos = ed.selectionStart;
  const before = ed.value.slice(0, pos);
  const m = before.match(/([A-Za-z_][A-Za-z0-9_]*)$/);
  if (!m) {
    hideAutocomplete();
    return;
  }
  const prefix = m[1].toLowerCase();
  acPrefixStart = pos - m[1].length;
  acMatches = AUTOCOMPLETE_ITEMS.filter((it) => it.label.toLowerCase().startsWith(prefix) && it.label.toLowerCase() !== prefix).slice(0, 10);
  if (acMatches.length === 0) {
    hideAutocomplete();
    return;
  }
  acIndex = 0;
  renderAutocomplete();
}

function renderAutocomplete() {
  const menu = el("autocompleteMenu");
  const ed = el("codeEditor");
  const lines = ed.value.slice(0, ed.selectionStart).split("\n");
  const lineIdx = lines.length - 1;
  const colIdx = lines[lineIdx].length;
  menu.style.top = `${Math.min(ed.clientHeight - 80, 32 + lineIdx * 20 - ed.scrollTop)}px`;
  menu.style.left = `${Math.min(ed.clientWidth - 230, 14 + colIdx * 7.8 - ed.scrollLeft)}px`;
  menu.innerHTML = "";
  acMatches.forEach((it, idx) => {
    const li = document.createElement("li");
    li.className = `ac-item${idx === acIndex ? " active" : ""}`;
    li.innerHTML = `<span>${it.label}</span><span class="ac-kind">${it.kind}</span>`;
    li.onmousedown = (e) => {
      e.preventDefault();
      applyAutocomplete(idx);
    };
    menu.appendChild(li);
  });
  menu.classList.remove("hidden");
}

function applyAutocomplete(idx) {
  const item = acMatches[idx];
  if (!item) return;
  const ed = el("codeEditor");
  const pos = ed.selectionStart;
  const before = ed.value.slice(0, acPrefixStart);
  const after = ed.value.slice(pos);
  ed.value = before + item.insert + after;
  const newPos = before.length + item.insert.length;
  ed.selectionStart = ed.selectionEnd = newPos;
  hideAutocomplete();
  setDirty(true);
  updateEditorVisuals();
  scheduleRun();
}

function scheduleRun() {
  if (!el("chkLive").checked) return;
  clearTimeout(runTimer);
  runTimer = setTimeout(() => runCode(false), 320);
}

// ---- Folder Picker Modal ----
async function browseDir(path) {
  const res = await apiGet(`/api/browse?path=${encodeURIComponent(path || "")}`);
  if (res.error) {
    setStatus(res.error, true);
    return;
  }
  currentBrowsePath = res.path;
  el("browsePathInput").value = res.path;
  const ul = el("browseDirList");
  ul.innerHTML = "";
  (res.directories || []).forEach((d) => {
    const li = document.createElement("li");
    li.className = "dir-item";
    li.textContent = `📁 ${d.name}`;
    li.onclick = () => browseDir(d.path);
    ul.appendChild(li);
  });
  el("btnBrowseUp").onclick = () => browseDir(res.parent || "");
}

async function init() {
  viewer = new NodeViewer3D(el("glCanvas"));

  // Populate export formats
  const fmts = await apiGet("/api/formats");
  const sel = el("exportFormat");
  (fmts.export || []).forEach((f) => {
    const opt = document.createElement("option");
    opt.value = f.key;
    opt.textContent = `.${f.key}`;
    opt.title = f.description;
    if (f.key === "glb") opt.selected = true;
    sel.appendChild(opt);
  });

  // Load workspace files
  await loadWorkspace();

  // Initialize editor BLANK on startup
  el("codeEditor").value = "";
  el("activeFileLabel").textContent = "untitled.node";
  setDirty(false);
  updateEditorVisuals();
  viewer.setMesh(null);
  updateHud(null);
  setStatus("Ready — blank editor");

  // Wire editor events
  const ed = el("codeEditor");
  ed.addEventListener("input", () => {
    setDirty(true);
    updateEditorVisuals();
    showAutocomplete();
    scheduleRun();
  });
  ed.addEventListener("scroll", syncScroll);
  ed.addEventListener("click", () => {
    updateCursorPos();
    hideAutocomplete();
  });
  ed.addEventListener("keyup", (e) => {
    if (!["ArrowDown", "ArrowUp", "Enter", "Tab", "Escape"].includes(e.key)) {
      updateCursorPos();
    }
  });
  ed.addEventListener("keydown", (e) => {
    if (!el("autocompleteMenu").classList.contains("hidden")) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        acIndex = (acIndex + 1) % acMatches.length;
        renderAutocomplete();
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        acIndex = (acIndex - 1 + acMatches.length) % acMatches.length;
        renderAutocomplete();
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        applyAutocomplete(acIndex);
        return;
      }
      if (e.key === "Escape") {
        hideAutocomplete();
        return;
      }
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
      e.preventDefault();
      saveActiveFile();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      runCode(false);
      return;
    }
    if (e.key === "Tab") {
      e.preventDefault();
      const s = ed.selectionStart;
      const end = ed.selectionEnd;
      ed.value = ed.value.slice(0, s) + "    " + ed.value.slice(end);
      ed.selectionStart = ed.selectionEnd = s + 4;
      updateEditorVisuals();
      return;
    }
    if (e.key === "Enter") {
      const s = ed.selectionStart;
      const lineStart = ed.value.lastIndexOf("\n", s - 1) + 1;
      const curLine = ed.value.slice(lineStart, s);
      const indent = (curLine.match(/^\s*/) || [""])[0];
      const extra = /[:{]\s*$/.test(curLine) ? "    " : "";
      if (indent || extra) {
        e.preventDefault();
        const ins = "\n" + indent + extra;
        ed.value = ed.value.slice(0, s) + ins + ed.value.slice(ed.selectionEnd);
        ed.selectionStart = ed.selectionEnd = s + ins.length;
        updateEditorVisuals();
        scheduleRun();
      }
    }
  });

  // Topbar & Sidebar controls
  el("btnRun").onclick = () => runCode(false);
  el("btnSave").onclick = () => saveActiveFile();
  el("btnExport").onclick = () => exportCurrent();
  el("btnRefreshFiles").onclick = () => loadWorkspace();
  el("btnNewFile").onclick = () => {
    activeFile = null;
    activeModel = null;
    hasLoadedOnce = false;
    el("activeFileLabel").textContent = "untitled.node";
    el("codeEditor").value = "";
    el("viewerMessage").classList.add("hidden");
    setDirty(false);
    updateEditorVisuals();
    highlightActiveItems();
    viewer.setMesh(null);
    updateHud(null);
    setStatus("Ready — new blank file");
  };

  // Import local .node script into editor
  el("btnImportNode").onclick = () => el("fileImportNode").click();
  el("fileImportNode").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const text = await file.text();
    activeFile = null;
    activeModel = null;
    el("activeFileLabel").textContent = file.name;
    el("codeEditor").value = text;
    setDirty(true);
    updateEditorVisuals();
    ensureEditorVisible();
    highlightActiveItems();
    await runCode(true);
    setStatus(`Imported ${file.name}`);
  });

  // Import local 3D model (.obj/.stl/.off/.ply/.glb/.gltf/.3mf) and compile to .node
  el("btnImport3D").onclick = () => el("fileImport3D").click();
  el("fileImport3D").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setStatus(`Compiling ${file.name} → .node...`);
    const buf = await file.arrayBuffer();
    const res = await apiPost("/api/compile-3d", {
      filename: file.name,
      dataBase64: arrayBufferToBase64(buf),
    });
    await applyCompiled3DResult(res, file.name);
  });

  const sidebarEl = el("studioSidebar");
  const sidebarBackdrop = el("sidebarBackdrop");
  const btnToggleSidebar = el("btnToggleSidebar");
  const btnCloseSidebar = el("btnCloseSidebar");

  const openSidebar = () => {
    if (!sidebarEl) return;
    sidebarEl.classList.add("open");
    if (sidebarBackdrop) sidebarBackdrop.classList.remove("hidden");
    if (btnToggleSidebar) btnToggleSidebar.setAttribute("aria-expanded", "true");
  };
  const closeSidebar = () => {
    if (!sidebarEl) return;
    sidebarEl.classList.remove("open");
    if (sidebarBackdrop) sidebarBackdrop.classList.add("hidden");
    if (btnToggleSidebar) btnToggleSidebar.setAttribute("aria-expanded", "false");
  };

  const setLayout = (layout) => {
    el("studioMain").className = `studio layout-${layout}`;
    document.querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.layout === layout);
    });
    document.querySelectorAll(".mobile-nav-btn[data-mobile-view]").forEach((b) => {
      b.classList.toggle("active", b.dataset.mobileView === layout);
    });
    requestAnimationFrame(() => viewer.resize());
    setTimeout(() => viewer.resize(), 40);
  };

  if (btnToggleSidebar) {
    btnToggleSidebar.onclick = () => {
      if (sidebarEl && sidebarEl.classList.contains("open")) closeSidebar();
      else openSidebar();
    };
  }
  if (btnCloseSidebar) btnCloseSidebar.onclick = closeSidebar;
  if (sidebarBackdrop) sidebarBackdrop.onclick = closeSidebar;

  document.querySelectorAll(".mobile-nav-btn").forEach((btn) => {
    btn.onclick = () => {
      const view = btn.dataset.mobileView;
      if (view === "files") {
        openSidebar();
      } else {
        closeSidebar();
        setLayout(view);
      }
    };
  });

  // Auto-close mobile drawer after picking a file or model
  const autoCloseOnPick = (e) => {
    if (window.innerWidth <= 1024 && e.target.closest(".file-item")) {
      closeSidebar();
    }
  };
  el("nodeFileList").addEventListener("click", autoCloseOnPick);
  el("modelFileList").addEventListener("click", autoCloseOnPick);

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.onclick = () => setLayout(btn.dataset.layout);
  });

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      el("panelFiles").classList.toggle("active", btn.dataset.tab === "files");
      el("panelMeshes").classList.toggle("active", btn.dataset.tab === "meshes");
    };
  });

  el("btnShowAllParts").onclick = () => {
    viewer.parts.forEach((p) => { p.visible = true; });
    document.querySelectorAll(".eye-btn").forEach((b) => { b.style.opacity = "1"; });
  };
  el("btnHideAllParts").onclick = () => {
    viewer.parts.forEach((p) => { p.visible = false; });
    document.querySelectorAll(".eye-btn").forEach((b) => { b.style.opacity = "0.35"; });
  };

  // Viewer toolbar
  document.querySelectorAll("[data-cam]").forEach((btn) => {
    btn.onclick = () => viewer.setPreset(btn.dataset.cam);
  });
  el("btnGrid").onclick = (e) => { viewer.showGrid = !viewer.showGrid; e.target.classList.toggle("active", viewer.showGrid); };
  el("btnAxes").onclick = (e) => { viewer.showAxes = !viewer.showAxes; e.target.classList.toggle("active", viewer.showAxes); };
  el("btnWireframe").onclick = (e) => { viewer.showWireframe = !viewer.showWireframe; e.target.classList.toggle("active", viewer.showWireframe); };
  el("btnAutoRotate").onclick = (e) => { viewer.autoRotate = !viewer.autoRotate; e.target.classList.toggle("active", viewer.autoRotate); };
  el("btnThemeBg").onclick = (e) => { viewer.darkBg = !viewer.darkBg; e.target.classList.toggle("active", !viewer.darkBg); };

  // Folder Picker Modal
  el("btnChooseFolder").onclick = async () => {
    el("folderModal").classList.remove("hidden");
    await browseDir(el("workspacePath").textContent || "");
  };
  const closeModal = () => el("folderModal").classList.add("hidden");
  el("btnCloseModal").onclick = closeModal;
  el("btnCancelFolder").onclick = closeModal;
  el("btnBrowseGo").onclick = () => browseDir(el("browsePathInput").value);
  el("btnConfirmFolder").onclick = async () => {
    const target = el("browsePathInput").value || currentBrowsePath;
    if (!target) return;
    const res = await apiPost("/api/workspace", { path: target });
    if (res.error) {
      setStatus(res.error, true);
      return;
    }
    closeModal();
    activeFile = null;
    activeModel = null;
    await loadWorkspace();
    setStatus(`Workspace: ${res.root}`);
  };
}

window.addEventListener("DOMContentLoaded", init);
