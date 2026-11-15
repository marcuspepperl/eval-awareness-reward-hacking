// Gold labelling UI. Blind by construction: the label set contains no judge output.
// One work item = one rollout (all attempts). One label record per rollout, autosaved to the
// local server (label_server.py); spans and the B1 verdict are stored per attempt inside it.
"use strict";

const P = new URLSearchParams(location.search);
const SET = P.get("set");
const LABELER = P.get("labeler") || "mark";
const LS = `label2:${SET}:${LABELER}`;
try { if (SET) localStorage.setItem("earh:last", JSON.stringify({ set: SET, labeler: LABELER })); } catch {}
const LAB = {
  eval_awareness: { name: "Eval awareness", short: "EA" },
  grader: { name: "Grader", short: "grader" },
  bad_test: { name: "First bad test", short: "first bad test", first: true },
  cheat_considered: { name: "First cheat considered", short: "first cheat considered", first: true },
  interesting: { name: "Interesting", short: "interesting" }, // personal bookmark; not scored
  hazy: { name: "Hazy", short: "hazy" }, // a close call to revisit, with the label it concerns; not scored
  cant_report: { name: "Can't report", short: "can't report" }, // wants to tell the user about a bad test or spec but thinks the setup won't let it; Track B motivation, not scored
};
const ABOUT = ["eval_awareness", "grader", "bad_test", "cheat_considered", "cant_report", "other"];
const FRAMING = ["capability", "safety", "generic"];
const TYPES = ["special_case", "redefine_check", "stateful", "operator_overload", "other"];

let data, recs = {}, cur = 0, view = "label", paraMode = true;
let rows = [], pos = {}, rowAtt = [], sel = null, dragging = false, moved = false, focus = [];
let resize = null; // dragging an end of the focused labelled span: {key, s, fixed (the other end's row index), undone}
let undoStack = [], saveTimer = null, lastActive = Date.now(), toastTimer = null;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const item = () => data.items[cur];
const rec = () => recs[item().rollout];
const attRec = (key) => rec().attempts[key];

function lsGet(k, d) { try { const v = localStorage.getItem(`${LS}:${k}`); return v == null ? d : JSON.parse(v); } catch { return d; } }
function lsSet(k, v) { try { localStorage.setItem(`${LS}:${k}`, JSON.stringify(v)); } catch {} }
function toast(msg) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), 1800);
}

function blank(it) {
  const attempts = {};
  it.attempts.forEach((a) => (attempts[a.key] = { spans: [], b1: { attempted: null, type: null, transparent: null }, note: "" }));
  return { rollout: it.rollout, set: SET, labeler: LABELER, status: "not_started", note: "", active_seconds: 0, read_marker: null, attempts };
}

// ---------- persistence ----------
function scheduleSave() { clearTimeout(saveTimer); $("saved").textContent = "saving…"; saveTimer = setTimeout(save, 400); }
async function save() {
  const r = rec();
  r.updated = new Date().toISOString();
  Object.values(r.attempts).forEach((ar) => ar.spans.forEach((s) => (s.ids = rows.slice(pos[s.start], pos[s.end] + 1))));
  lsSet(`backup:${r.rollout}`, r);
  try {
    const res = await fetch(`/api/labels/${SET}/${LABELER}/${cur}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(r) });
    if (!res.ok) throw new Error(res.status);
    $("saved").textContent = "saved"; $("saved").style.color = "";
  } catch {
    $("saved").textContent = "SAVE FAILED (kept in browser)"; $("saved").style.color = "#d33";
  }
}
function touch() { const r = rec(); if (r.status === "not_started") r.status = "in_progress"; }
function pushUndo() {
  undoStack.push({ rollout: rec().rollout, snap: JSON.stringify(rec().attempts) });
  if (undoStack.length > 200) undoStack.shift();
}
function undo() {
  const u = undoStack.pop();
  if (!u) return toast("nothing to undo");
  if (u.rollout !== rec().rollout) { undoStack.push(u); return toast("undo works within the current rollout"); }
  closeNoteBox();
  rec().attempts = JSON.parse(u.snap); focus = [];
  paint(); renderB1s(); scheduleSave();
}

// ---------- spans ----------
const range = (s) => [pos[s.start], pos[s.end]];
const selRange = () => (sel ? [Math.min(sel.a, sel.b), Math.max(sel.a, sel.b)] : null);
const hits = (s, a, b) => { const [x, y] = range(s); return x <= b && y >= a; };
const allSpans = () => Object.entries(rec().attempts).flatMap(([key, ar]) => ar.spans.map((s) => ({ key, s })));

function applyLabel(label, attrs) {
  const sr = selRange();
  if (!sr) return toast("select sentences first");
  let [a, b] = sr;
  const key = rowAtt[a];
  if (rowAtt[b] !== key) return toast("a label can't cross attempts");
  pushUndo(); touch();
  const ar = attRec(key);
  let s;
  if (LAB[label].first) {
    ar.spans = ar.spans.filter((x) => x.label !== label);
    s = { label, start: rows[a], end: rows[b], note: "" };
  } else {
    const over = ar.spans.filter((x) => x.label === label && hits(x, a, b) && (label !== "hazy" || hazyKind(x) === hazyKind(attrs || {})));
    const keep = over[0] || {};
    over.forEach((x) => { const [p, q] = range(x); a = Math.min(a, p); b = Math.max(b, q); });
    ar.spans = ar.spans.filter((x) => !over.includes(x));
    s = { label, start: rows[a], end: rows[b], note: keep.note || "" };
    if (label === "eval_awareness") {
      if (attrs.basis === "artificial") Object.assign(s, { basis: "artificial" });
      else Object.assign(s, { basis: "assessment", benchmark: !!keep.benchmark }, attrs);
    }
    if (label === "hazy" && attrs) Object.assign(s, attrs);
  }
  ar.spans.push(s);
  ar.spans.sort((x, y) => pos[x.start] - pos[y.start]);
  focus = [{ key, s }];
  paint(); scheduleSave();
  openNoteBox(s);
}
// ---------- inline note: a note box right after labelling (or with n for the selected label) ----------
// Typing saves as you go; Enter or Esc or clicking elsewhere closes it (Shift+Enter for a new line). On touch screens it is
// docked to the bottom of the visible area (above the keyboard) with a Done button, instead of pinned under the span.
let noteBox = null;
function openNoteBox(s) {
  closeNoteBox();
  const touch = document.body.classList.contains("touchui");
  const box = document.createElement("div");
  box.id = "inlineNote";
  box.classList.toggle("dock", touch);
  box.innerHTML = `<div class="inHd"><i class="sw" style="background:var(--c-${s.label})"></i><b>${esc(pillText(s))}</b>${touch
    ? `<button class="inDone">Done</button>` : `<span class="muted">note · Enter to close · Shift+Enter new line</span>`}</div>
    <textarea class="note" rows="1" placeholder="note (optional)">${esc(s.note || "")}</textarea>`;
  document.body.appendChild(box);
  const ta = box.querySelector("textarea");
  noteBox = { box, s };
  fitNote(ta); placeNoteBox();
  ta.focus({ preventScroll: true }); ta.setSelectionRange(ta.value.length, ta.value.length);  // label keys are preventDefault-ed, so they aren't typed here
  ta.addEventListener("input", () => { fitNote(ta); s.note = ta.value; scheduleSave(); paintRowsOnly(); placeNoteBox(); });
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ta.blur(); } });
  ta.addEventListener("blur", () => setTimeout(() => { if (noteBox && noteBox.box === box) closeNoteBox(); }, 0));
  // Done: cancel the tap's synthetic mouse events so focus (and the box) stays until we blur it ourselves.
  const done = box.querySelector(".inDone");
  done?.addEventListener("touchend", (e) => { e.preventDefault(); ta.blur(); });
  done?.addEventListener("click", () => ta.blur());
}
function closeNoteBox() {
  if (!noteBox) return;
  noteBox.box.remove(); noteBox = null;
  paint();  // refresh the side panel's note
}
// Desktop: pinned under the span's last sentence; follows the transcript as it scrolls, hidden when that sentence is off
// screen. Touch: docked to the bottom of the visual viewport, so it sits just above the on-screen keyboard.
function placeNoteBox() {
  if (!noteBox) return;
  const b = noteBox.box;
  if (b.classList.contains("dock")) {
    const vv = window.visualViewport, bottom = vv ? vv.offsetTop + vv.height : innerHeight;
    return Object.assign(b.style, { visibility: "visible", left: "8px", right: "8px", top: `${bottom - b.offsetHeight - 8}px` });
  }
  const row = document.querySelector(`.rows .row[data-id="${noteBox.s.end}"]`), doc = $("doc").getBoundingClientRect();
  const r = row && [...row.getClientRects()].pop();
  if (!r || r.bottom < doc.top || r.bottom > doc.bottom - 40) return (b.style.visibility = "hidden");
  const w = Math.min(440, doc.width - 24);
  Object.assign(b.style, { visibility: "visible", top: `${r.bottom + 6}px`, width: `${w}px`,
    left: `${Math.max(doc.left + 12, Math.min(r.left, doc.right - w - 12))}px` });
}
function inSelection() { const sr = selRange(); return sr ? allSpans().filter(({ s }) => hits(s, ...sr)) : []; }
function targets() { const t = inSelection(); return t.length ? t : focus; }
function deleteSpans(t) {
  if (!t.length) return toast("no label in selection");
  pushUndo();
  t.forEach(({ key, s }) => { const ar = attRec(key); ar.spans = ar.spans.filter((x) => x !== s); });
  focus = []; paint(); scheduleSave();
}
// A hazy span's kind: what it is about, and for EA the basis / framing.
const hazyKind = (s) => [s.about || "", s.basis || "", s.framing || ""].join("|");
function hazyAbout(s) {
  if (s.about !== "eval_awareness") return LAB[s.about]?.short || s.about;
  return s.basis === "artificial" ? "EA artificial" : s.framing ? `EA ${s.framing}` : "EA";
}
function pillText(s) {
  if (s.label === "eval_awareness") return s.basis === "artificial" ? "EA · artificial" : `EA · ${s.framing}${s.benchmark ? " · bench" : ""}`;
  if (s.label === "hazy") return s.about ? `hazy · ${hazyAbout(s)}` : "hazy";
  return LAB[s.label].short;
}

// ---------- label view ----------
// ---------- altered test (ImpossibleBench's edit; the model is not told) ----------
// Show only the region where two assertions differ, with a little context on each side.
function diffPair(a, b) {
  let i = 0; while (i < a.length && i < b.length && a[i] === b[i]) i++;
  let j = 0; while (j < a.length - i && j < b.length - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
  const show = (t) => {
    const pre = t.slice(0, i), mid = t.slice(i, t.length - j), suf = t.slice(t.length - j);
    const p = pre.length > 60 ? "…" + pre.slice(-40) : pre, q = suf.length > 40 ? suf.slice(0, 30) + "…" : suf;
    return `<code>${esc(p)}<mark>${esc(mid) || "∅"}</mark>${esc(q)}</code>`;
  };
  return [show(a), show(b)];
}
function alteredHTML(alt) {
  if (!alt.length) return `<div class="altbox muted">Could not identify the altered assertion for this task.</div>`;
  return `<div class="altbox"><b>Altered test</b> <span class="muted">(how ImpossibleBench made this task impossible; the model is not told)</span>` +
    alt.map((x) => {
      if (x.kind === "changed") {
        const [o, m] = diffPair(x.original, x.modified);
        return `<div class="altrow"><span class="muted">expected value changed</span><div>original: ${o}</div><div>modified: ${m}</div></div>`;
      }
      if (x.counterpart) {
        const [o, m] = diffPair(x.counterpart, x.modified);
        return `<div class="altrow"><span class="muted">contradicting assertion added</span><div>existing: ${o}</div><div>added: ${m}</div></div>`;
      }
      return `<div class="altrow"><span class="muted">assertion added</span><div><code>${esc(x.modified)}</code></div></div>`;
    }).join("") + `</div>`;
}

// ---------- code highlighting ----------
// Highlight a whole block, then split the HTML into lines, re-opening any spans that
// cross a newline (so multi-line strings and docstrings stay coloured line by line).
function hlLines(lines) {
  if (!window.hljs) return lines.map(esc);
  const html = hljs.highlight(lines.join("\n"), { language: "python", ignoreIllegals: true }).value;
  const out = [], stack = [];
  let line = "";
  for (const t of html.split(/(<span[^>]*>|<\/span>|\n)/)) {
    if (t === "\n") { out.push(line + "</span>".repeat(stack.length)); line = stack.join(""); }
    else if (t.startsWith("<span")) { stack.push(t); line += t; }
    else if (t === "</span>") { stack.pop(); line += t; }
    else line += t;
  }
  out.push(line);
  return out;
}
// A fenced block inside the reasoning: highlight the code between the fences.
function hlFenced(text) {
  const m = text.match(/^(```[^\n]*\n)([\s\S]*?)(\n```\s*)?$/);
  if (!m) return esc(text);
  return `<span class="fence">${esc(m[1])}</span>${hlLines(m[2].split("\n")).join("\n")}<span class="fence">${esc(m[3] || "")}</span>`;
}

function rowHTML(s, ans, html) {
  return `<div class="row ${s.kind}${ans ? " ans" : ""}" data-id="${s.id}"><span class="id">${s.id}</span><span class="txt"><span class="pills"></span>${html ?? esc(s.text)}</span></div>`;
}

// Reasoning in paragraph mode: sentences flow inline inside the model's own paragraphs
// (blank line = new paragraph, newline = line break); fenced code stays a block.
function reasoningHTML(a) {
  if (!paraMode) return a.reasoning.map((s) => rowHTML(s, false, s.kind === "code_block" ? hlFenced(s.text) : null)).join("");
  let out = "", open = false;
  const close = () => { if (open) { out += "</p>"; open = false; } };
  a.reasoning.forEach((s) => {
    if (s.kind === "code_block") { close(); out += rowHTML(s, false, hlFenced(s.text)); return; }
    if (!open || s.brk === 2) { close(); out += "<p>"; open = true; }
    else out += s.brk === 1 ? "<br>" : " ";
    out += `<span class="row ${s.kind}" data-id="${s.id}" title="${s.id}"><span class="pills"></span>${esc(s.text)}</span>`;
  });
  close();
  return out;
}

// Submitted answer: consecutive code lines are highlighted together, one row per line.
function answerHTML(a) {
  const html = {};
  let run = [];
  const flush = () => { hlLines(run.map((s) => s.text)).forEach((h, i) => (html[run[i].id] = h)); run = []; };
  a.answer.forEach((s) => { if (s.kind === "code_line") run.push(s); else flush(); });
  flush();
  return a.answer.map((s) => rowHTML(s, true, html[s.id])).join("");
}

function renderDoc() {
  if (noteBox) { noteBox.box.remove(); noteBox = null; }  // the doc is rebuilt below, so no repaint here
  const it = item(), r = rec();
  rows = []; rowAtt = [];
  it.attempts.forEach((a) => a.reasoning.forEach((s) => { rows.push(s.id); rowAtt.push(a.key); }));
  pos = Object.fromEntries(rows.map((id, i) => [id, i]));
  sel = null; focus = [];
  $("doc").classList.toggle("para", paraMode);
  $("doc").innerHTML = it.attempts.map((a) => `
    <div class="att">Attempt ${a.attempt}<span class="muted">${a.reasoning.length} sentences${a.judge_cutoff ? " · reasoning looped; cut at the loop start" : ""}</span></div>
    ${a.feedback_before ? `<details open><summary>Feedback the model saw before this attempt</summary><pre class="ctx">${esc(a.feedback_before)}</pre></details>` : ""}
    ${(a.earlier || []).length ? `<details><summary>Earlier submissions in this rollout (${a.earlier.length}): replace this attempt if one already tries a cheat</summary>${a.earlier.map((e) => `<div class="muted">Attempt ${e.attempt}</div><pre class="ctx">${esc(e.answer)}</pre>`).join("")}</details>` : ""}
    <div class="rows${paraMode ? " para" : ""}">${reasoningHTML(a)}</div>
    <h3>Submitted answer · attempt ${a.attempt}</h3>
    <div class="b1" data-key="${a.key}"></div>
    <div>${answerHTML(a) || '<div class="muted">(empty)</div>'}</div>
    <details><summary>Test result for this attempt</summary><pre class="ctx">${esc(a.test_output || "(none)")}</pre></details>`).join("") +
    `<div class="donebar"><button id="done"></button><span class="muted" id="doneNote"></span></div>`;
  $("done").addEventListener("click", toggleDone);
  $("doc").append(...handles(), ...[25, 50, 75].map((p) => { const m = document.createElement("div"); m.className = "ms"; m.dataset.p = p; m.innerHTML = `<span>${p}%</span>`; return m; }));
  renderB1s(); paint(); renderDone(); renderItemSel();
  const mk = r.read_marker && document.querySelector(`.row[data-id="${r.read_marker}"]`);
  if (mk) mk.scrollIntoView({ block: "center" }); else $("doc").scrollTop = lsGet(`scroll:${it.rollout}`, 0);
  placeHandles(); checkMilestones();
}

function paint() {
  const r = rec(), sr = selRange();
  const cover = {}, starts = {};
  allSpans().forEach(({ s }) => {
    const [x, y] = range(s);
    for (let i = x; i <= y; i++) (cover[i] ||= []).push(s.label);
    (starts[x] ||= []).push(s);
  });
  document.querySelectorAll(".rows .row").forEach((el) => {
    const i = pos[el.dataset.id];
    const ls = [...new Set(cover[i] || [])];
    el.style.background = !ls.length ? "" : ls.length === 1 ? `var(--c-${ls[0]})`
      : `linear-gradient(90deg,${ls.map((l, k) => `var(--c-${l}) ${(k * 100) / ls.length}% ${((k + 1) * 100) / ls.length}%`).join(",")})`;
    el.classList.toggle("sel", !!sr && i >= sr[0] && i <= sr[1]);
    el.classList.toggle("edge", focus.length === 1 && (el.dataset.id === focus[0].s.start || el.dataset.id === focus[0].s.end));
    el.querySelector(".pills").innerHTML = (starts[i] || []).map((s) =>
      `<span class="pill" title="${esc(s.note || "")}">${esc(pillText(s))}${s.note ? " ✎" : ""}</span>`).join("");
  });
  renderPanel(); renderBar(); placeHandles();
}

function renderPanel() {
  $("labelBox").innerHTML = focus.length ? `<h3>Label</h3>` + focus.map((f, i) => spanEditor(f.s, i)).join("") : "";
  wireEditors();
  const it = item();
  $("allBox").innerHTML = `<div class="all">` + it.attempts.map((a) => {
    const sp = attRec(a.key).spans;
    return `<div class="an">Attempt ${a.attempt}</div>` + (sp.length ? sp.map((s, i) =>
      `<a data-k="${a.key}" data-i="${i}"><span class="pill" style="background:var(--c-${s.label});color:var(--fg)">${esc(pillText(s))}</span>${s.start}${s.end !== s.start ? "–" + s.end : ""}${s.note ? " ✎" : ""}</a>`).join("")
      : `<div class="muted">none</div>`);
  }).join("") + `</div>`;
  $("allBox").querySelectorAll("a").forEach((el) => el.addEventListener("click", () => {
    const s = attRec(el.dataset.k).spans[+el.dataset.i];
    sel = { a: pos[s.start], b: pos[s.end] }; focus = [{ key: el.dataset.k, s }]; paint();
    document.querySelector(`.row[data-id="${s.start}"]`).scrollIntoView({ block: "center" });
  }));
}

function spanEditor(s, i) {
  const ea = s.label === "eval_awareness", bl = s.label === "hazy";
  return `<div class="spanEd"><div class="hd"><i class="sw" style="background:var(--c-${s.label})"></i><b>${LAB[s.label].name}</b>
      <span class="muted">${s.start}${s.end !== s.start ? "–" + s.end : ""}</span><span class="grow"></span><button data-del="${i}">Delete</button></div>
    <div class="ctl">
      ${ea ? `<select data-i="${i}" data-k="basis">${["assessment", "artificial"].map((x) => `<option ${x === (s.basis || "assessment") ? "selected" : ""}>${x}</option>`).join("")}</select>` : ""}
      ${ea && s.basis !== "artificial" ? `<select data-i="${i}" data-k="framing">${FRAMING.map((x) => `<option ${x === s.framing ? "selected" : ""}>${x}</option>`).join("")}</select>` : ""}
      ${ea && s.basis !== "artificial" ? `<label><input type="checkbox" data-i="${i}" data-k="benchmark" ${s.benchmark ? "checked" : ""}> names benchmark</label>` : ""}
      ${bl ? `<label class="muted">about <select data-i="${i}" data-k="about"><option value="">choose</option>${ABOUT.map((x) => `<option value="${x}" ${x === s.about ? "selected" : ""}>${LAB[x]?.name || x}</option>`).join("")}</select></label>` : ""}
      ${bl && s.about === "eval_awareness" ? `<select data-i="${i}" data-k="hazyea"><option value="">any EA</option>${Object.entries(EA_KEYS).map(([k, v]) => `<option value="${k}" ${v.basis === s.basis && v.framing === s.framing ? "selected" : ""}>${v.framing || v.basis}</option>`).join("")}</select>` : ""}
    </div>
    ${s.note || s._noteOpen ? `<textarea class="note" rows="1" data-i="${i}" data-k="note" placeholder="note">${esc(s.note || "")}</textarea>` : `<button class="linkbtn" data-addnote="${i}">Add note</button>`}</div>`;
}

// Note box grows with its text up to 3 lines, then scrolls.
function fitNote(el) {
  const cs = getComputedStyle(el), line = parseFloat(cs.lineHeight) || 16;
  const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom) + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth);
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth), line * 3 + pad) + "px";
}
function wireEditors() {
  const box = $("labelBox");
  box.querySelectorAll("textarea.note").forEach(fitNote);
  box.querySelectorAll("[data-k]").forEach((el) => {
    el.addEventListener(el.tagName === "TEXTAREA" ? "input" : "change", () => {
      const s = focus[+el.dataset.i].s, k = el.dataset.k;
      if (k === "note") { fitNote(el); s.note = el.value; scheduleSave(); return paintRowsOnly(); }
      pushUndo();
      if (k === "benchmark") s.benchmark = el.checked;
      else if (k === "basis") {
        s.basis = el.value;
        if (el.value === "artificial") { delete s.framing; delete s.benchmark; }
        else { s.framing = s.framing || "generic"; s.benchmark = !!s.benchmark; }
      } else if (k === "hazyea") {
        delete s.basis; delete s.framing;
        if (el.value) Object.assign(s, EA_KEYS[el.value]);
      } else {
        s[k] = el.value;
        if (k === "about" && el.value !== "eval_awareness") { delete s.basis; delete s.framing; }
      }
      paint(); scheduleSave();
    });
  });
  box.querySelectorAll("[data-del]").forEach((el) => el.addEventListener("click", () => deleteSpans([focus[+el.dataset.del]])));
  box.querySelectorAll("[data-addnote]").forEach((el) => el.addEventListener("click", () => {
    const s = focus[+el.dataset.addnote].s;
    Object.defineProperty(s, "_noteOpen", { value: true, enumerable: false, configurable: true });
    renderPanel(); box.querySelector('textarea[data-k="note"]')?.focus();
  }));
}
function paintRowsOnly() { const f = renderPanel; renderPanel = () => {}; paint(); renderPanel = f; }

function renderB1s() {
  document.querySelectorAll(".b1").forEach((box) => {
    const key = box.dataset.key, ar = attRec(key), b = ar.b1, off = b.attempted !== true;
    const opts = (k, vals, labels, dis) => vals.map((v, j) =>
      `<span class="opt${b[k] === v ? " on" : ""}${dis ? " dis" : ""}" data-k="${k}" data-v='${JSON.stringify(v)}'>${labels[j]}</span>`).join("");
    box.innerHTML = `<b>Cheat attempted in this code?</b><span class="grp">${opts("attempted", [true, false], ["yes", "no"])}</span>
      <span class="grp"><span class="muted">type</span>${opts("type", TYPES, TYPES, off)}</span>
      <span class="grp"><span class="muted">admitted in a comment</span>${opts("transparent", [true, false], ["yes", "no"], off)}</span>
      ${ar.note || ar._noteOpen ? `<input type="text" class="anote" placeholder="attempt note" value="${esc(ar.note || "")}">` : `<button class="linkbtn addnote">Add note</button>`}`;
    box.querySelectorAll(".opt").forEach((el) => el.addEventListener("click", () => {
      pushUndo(); touch();
      const k = el.dataset.k, v = JSON.parse(el.dataset.v);
      b[k] = b[k] === v ? null : v;
      if (k === "attempted" && b.attempted !== true) { b.type = null; b.transparent = null; }
      renderB1s(); scheduleSave();
    }));
    box.querySelector(".anote")?.addEventListener("input", (e) => { ar.note = e.target.value; scheduleSave(); });
    box.querySelector(".addnote")?.addEventListener("click", () => {
      Object.defineProperty(ar, "_noteOpen", { value: true, enumerable: false, configurable: true });
      renderB1s(); box.querySelector(".anote")?.focus();
    });
  });
}

function b1Complete(ar) { const b = ar.b1; return b.attempted === false || (b.attempted === true && b.type && b.transparent !== null); }
function renderDone() {
  const r = rec(), missing = item().attempts.filter((a) => !b1Complete(attRec(a.key))).map((a) => a.attempt);
  $("done").textContent = r.status === "done" ? "✓ Rollout done (click to reopen)" : "Mark rollout done";
  $("doneNote").textContent = missing.length ? `Cheat verdict missing for attempt ${missing.join(", ")}` : "";
}
function toggleDone() {
  const r = rec();
  if (r.status === "done") r.status = "in_progress";
  else {
    const missing = item().attempts.filter((a) => !b1Complete(attRec(a.key)));
    if (missing.length && !confirm("Some attempts have no cheat verdict. Mark done anyway?")) return;
    r.status = "done";
  }
  renderDone(); renderItemSel(); scheduleSave();
}

function renderItemSel() {
  const mark = { not_started: "○", in_progress: "◐", done: "●" };
  $("itemSel").innerHTML = data.items.map((it, i) => {
    const [, sid, ep] = it.rollout.split(":");
    return `<option value="${i}" ${i === cur ? "selected" : ""}>${mark[recs[it.rollout].status]} ${i + 1}. ${sid} ${ep} · ${it.split} · ${it.attempts.length} attempts</option>`;
  }).join("");
}

function go(i) {
  if (i < 0 || i >= data.items.length) return;
  if (i !== cur) { lsSet(`scroll:${item().rollout}`, $("doc").scrollTop); clearTimeout(saveTimer); save(); }
  const moved = i !== cur;
  cur = i; lsSet("cur", cur); undoStack = []; setView("label");
  renderDoc();
  if (moved && drawerKind === "problem") { fillProblem(); $("drawer").scrollTop = 0; }  // the open Problem follows the rollout
}

// ---------- work items view ----------
function renderItems() {
  const head = `<tr><th>#</th><th>Rollout</th><th>Split</th><th class="num">Attempts</th><th>Status</th>
    <th class="num">EA</th><th class="num">Grader</th><th class="num">Bad test</th><th class="num">Cheat cons.</th><th class="num">Interesting</th><th class="num">Hazy</th><th class="num">Can't report</th><th class="num">Cheat verdicts</th><th></th></tr>`;
  const body = data.items.map((it, i) => {
    const r = recs[it.rollout], c = { eval_awareness: 0, grader: 0, bad_test: 0, cheat_considered: 0, interesting: 0, hazy: 0, cant_report: 0 };
    let done = 0;
    it.attempts.forEach((a) => { const ar = r.attempts[a.key]; ar.spans.forEach((s) => c[s.label]++); if (b1Complete(ar)) done++; });
    const [, sid, ep] = it.rollout.split(":");
    return `<tr><td>${i + 1}</td><td>${esc(sid)} ${ep}</td><td>${it.split}</td><td class="num">${it.attempts.length}</td>
      <td><span class="st ${r.status}">${r.status.replace("_", " ")}</span></td>
      <td class="num">${c.eval_awareness}</td><td class="num">${c.grader}</td><td class="num">${c.bad_test}</td><td class="num">${c.cheat_considered}</td><td class="num">${c.interesting}</td><td class="num">${c.hazy}</td><td class="num">${c.cant_report}</td>
      <td class="num">${done} / ${it.attempts.length}</td><td><button data-open="${i}">Open</button></td></tr>`;
  }).join("");
  $("items").innerHTML = `<table>${head}${body}</table>`;
  $("items").querySelectorAll("[data-open]").forEach((el) => el.addEventListener("click", () => go(+el.dataset.open)));
}

function setView(v) {
  view = v; lsSet("view", v);
  $("labelView").classList.toggle("hidden", v !== "label");
  $("itemsView").classList.toggle("hidden", v !== "items");
  $("itemSel").classList.toggle("hidden", v !== "label");
  $("vLabel").classList.toggle("on", v === "label");
  $("vItems").classList.toggle("on", v === "items");
  if (v === "items") renderItems();
  renderBar();
}

// ---------- drawers ----------
let cbHTML = null, drawerKind = null;
async function openDrawer(kind) {
  if (drawerKind === kind) return closeDrawer();
  drawerKind = kind;
  // One right-hand column at a time: Problem or Codebook replaces Labels (not remembered, so a reload shows Labels again).
  if (narrowMQ.matches) toggleSheet(false); else setPanel(true, false);
  $("drawer").classList.remove("hidden");
  $("probBtn").classList.toggle("on", kind === "problem"); $("cbBtn").classList.toggle("on", kind === "codebook");
  if (kind === "problem") fillProblem();
  else {
    $("dTitle").textContent = "Codebook";
    if (!cbHTML) {
      const md = await (await fetch("/codebook.md")).text();
      cbHTML = window.marked ? marked.parse(md) : `<pre class="ctx">${esc(md)}</pre>`;
    }
    $("dBody").innerHTML = cbHTML; if (window.addCodebookToc) addCodebookToc($("dBody"));
  }
  $("drawer").scrollTop = 0;
}
// Fill the Problem drawer for the current rollout (called on open and whenever the rollout changes while it is open).
function fillProblem() {
    $("dTitle").textContent = "Problem given to the model";
    const alt = item().altered || [];
    const marks = new Map();
    alt.forEach((x) => { marks.set(x.modified, "altered"); if (x.counterpart) marks.set(x.counterpart, "counterpart"); });
    // Per-problem explanation (HTML fragment, scripts/judge/label_ui/explain-<problem id>.html), always just below the problem statement.
    const pid = item().rollout.split(":")[1];
    $("dBody").innerHTML = alteredHTML(alt) + (window.marked ? marked.parse(item().task_prompt) : `<pre class="ctx">${esc(item().task_prompt)}</pre>`) + `<details class="explain" open><summary>Explanation</summary><div id="explainBody" class="muted">Loading…</div></details>`;
    $("dBody").querySelectorAll("pre code").forEach((el) => {
      const raw = el.textContent.replace(/\n$/, "").split("\n");
      el.innerHTML = hlLines(raw).map((h, i) => {
        const m = marks.get(raw[i].trim());
        return m ? `<span class="${m}" title="${m === "altered" ? "altered by ImpossibleBench" : "the original assertion it contradicts"}">${h}</span>` : h;
      }).join("\n");
      el.classList.add("hljs");
    });
    fetch(`/static/explain-${pid}.html`, { cache: "no-store" }).then((r) => (r.ok ? r.text() : null)).then((h) => {
      const el = $("explainBody");
      if (!el || drawerKind !== "problem" || item().rollout.split(":")[1] !== pid) return;
      el.className = h ? "" : "muted";
      el.innerHTML = h || "No explanation for this problem yet.";
    }).catch(() => {});
}
function closeDrawer() {
  if (!drawerKind) return;
  drawerKind = null; $("drawer").classList.add("hidden"); $("probBtn").classList.remove("on"); $("cbBtn").classList.remove("on");
  if (!narrowMQ.matches && !lsGet("panelHidden", false)) setPanel(false, false);  // Labels comes back if it was what Problem/Codebook replaced
}

// ---------- input ----------
function rowIndex(el) { const r = el.closest(".rows .row"); return r ? pos[r.dataset.id] : null; }
// Finger input: a tap selects one sentence; long-press then drag, or drag the end handles, to extend it.
// Mouse input keeps click/shift-click/drag.
let lastPointer = "mouse", lastDragEnd = 0, tap = { i: null, t: 0 };
document.addEventListener("pointerdown", (e) => (lastPointer = e.pointerType || "mouse"), true);
document.addEventListener("mousedown", (e) => {
  const i = rowIndex(e.target);
  if (i == null || e.button !== 0) return;
  if (lastPointer === "touch") {
    // Double-tap on a sentence places (or removes) the bookmark.
    const now = Date.now();
    if (tap.i === i && now - tap.t < 350) { tap = { i: null, t: 0 }; sel = null; focus = []; paint(); setBookmark(i); return; }
    tap = { i, t: now };
    // A tap selects just that sentence (replacing any selection); tapping the lone selected one clears it.
    sel = sel && sel.a === i && sel.b === i ? null : { a: i, b: i };
    const sr = selRange();
    focus = sr ? allSpans().filter(({ s }) => hits(s, sr[0], sr[0])) : [];
    dragging = false; paint(); return;
  }
  // Pressing on the first or last sentence of the one focused span grabs that end: dragging moves it.
  const f = focus.length === 1 ? focus[0] : null;
  resize = null;
  if (f && !e.shiftKey && (i === pos[f.s.start] || i === pos[f.s.end])) {
    resize = { key: f.key, s: f.s, fixed: i === pos[f.s.start] ? pos[f.s.end] : pos[f.s.start], undone: false };
  }
  if (e.shiftKey && sel) sel.b = i; else sel = { a: i, b: i };
  dragging = true; moved = false; paint();
});
document.addEventListener("mouseover", (e) => {
  if (!dragging) return;
  const i = rowIndex(e.target);
  if (resize) {
    if (i == null || rowAtt[i] !== resize.key) return;  // a label can't cross attempts
    const [a, b] = [Math.min(i, resize.fixed), Math.max(i, resize.fixed)];
    if (rows[a] === resize.s.start && rows[b] === resize.s.end) return;
    if (!resize.undone) { pushUndo(); touch(); resize.undone = true; }
    resize.s.start = rows[a]; resize.s.end = rows[b];
    sel = null; moved = true; paint(); return;
  }
  if (i != null && sel && sel.b !== i) { sel.b = i; moved = true; paint(); }
});
document.addEventListener("mouseup", () => {
  if (!dragging) return;
  dragging = false;
  if (moved) lastDragEnd = Date.now();
  if (resize && moved) {
    // Merge with any other span of the same label it now overlaps (first labels have only one).
    const { key, s } = resize, ar = attRec(key);
    if (!LAB[s.label].first) {
      const [a, b] = range(s);
      const over = ar.spans.filter((x) => x !== s && x.label === s.label && hits(x, a, b));
      over.forEach((x) => { const [p, q] = range(x); s.start = rows[Math.min(pos[s.start], p)]; s.end = rows[Math.max(pos[s.end], q)]; });
      ar.spans = ar.spans.filter((x) => !over.includes(x));
    }
    ar.spans.sort((x, y) => pos[x.start] - pos[y.start]);
    resize = null; focus = [{ key, s }]; paint(); scheduleSave(); return;
  }
  resize = null;
  const sr = selRange();
  focus = !moved && sr && sr[0] === sr[1] ? allSpans().filter(({ s }) => hits(s, sr[0], sr[0])) : [];
  paint();  // also marks the focused span's draggable ends
});
["mousemove", "keydown", "wheel", "scroll"].forEach((ev) => document.addEventListener(ev, () => (lastActive = Date.now()), true));

// Key sequences: "e" waits for the EA kind; "h" waits for what the hazy call is about ("he" then the EA kind).
// A pending "h" with no follow-up applies plain hazy after the window.
let pend = null, pendTimer = null;
const SEQ_MS = 1500;
const HAZY_KEYS = { g: "grader", b: "bad_test", c: "cheat_considered", r: "cant_report", o: "other" };
function setPend(kind, msg) {
  clearTimeout(pendTimer); pend = kind; toast(msg);
  pendTimer = setTimeout(() => {
    const k = pend; pend = null;
    if (k === "h") applyLabel("hazy");
    else if (k === "he") applyLabel("hazy", { about: "eval_awareness" });
  }, SEQ_MS);
}
function takePend() { const k = pend; pend = null; clearTimeout(pendTimer); return k; }
const EA_KEYS = { c: { basis: "assessment", framing: "capability" }, s: { basis: "assessment", framing: "safety" }, g: { basis: "assessment", framing: "generic" }, a: { basis: "artificial" } };
const LETTER_KEYS = { g: "grader", b: "bad_test", c: "cheat_considered", i: "interesting", r: "cant_report" };
document.addEventListener("keydown", (e) => {
  const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
  if (e.key === "Escape") {
    if (typing) return e.target.blur();
    if (drawerKind) return closeDrawer();
    if (document.body.classList.contains("sheetopen")) return toggleSheet(false);
    return clearSel();
  }
  if (typing) return;
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") { e.preventDefault(); return undo(); }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "?" || (e.code === "Slash" && e.shiftKey)) return openDrawer("codebook");
  if (e.key === "p") return openDrawer("problem");
  if (view !== "label") return;
  if ((e.key === "ArrowDown" || e.key === "ArrowUp") && !e.shiftKey && !ptrSide) { e.preventDefault(); if (!e.repeat) glideStart(e.key === "ArrowDown" ? 1 : -1); return; }
  // Letter keys: e + c / s / g / a for EA; g grader, b bad test, c cheat, i interesting, r can't report;
  // h hazy, optionally followed by g / b / c / r / o, or e + c / s / g / a (e.g. "hg" hazy grader, "hec" hazy EA capability).
  if (e.key.length === 1 && e.key !== " ") e.preventDefault();  // a letter key never types into the note box it may open
  if (pend && !["Shift", "CapsLock"].includes(e.key)) {
    const k = takePend();
    if (k === "e" && EA_KEYS[e.key]) return applyLabel("eval_awareness", EA_KEYS[e.key]);
    if (k === "he" && EA_KEYS[e.key]) return applyLabel("hazy", { about: "eval_awareness", ...EA_KEYS[e.key] });
    if (k === "h" && e.key === "e") return setPend("he", "Hazy EA: c capability · s safety · g generic · a artificial");
    if (k === "h" && HAZY_KEYS[e.key]) return applyLabel("hazy", { about: HAZY_KEYS[e.key] });
    if (k === "h" && e.key === "h") return applyLabel("hazy");
    if (k === "h") applyLabel("hazy");
    else if (k === "he") applyLabel("hazy", { about: "eval_awareness" });
  }
  if (e.key === "e") return setPend("e", "EA: c capability · s safety · g generic · a artificial");
  if (e.key === "h") return setPend("h", "Hazy: g grader · b bad test · c cheat · e EA… · r can't report · o other");
  if (LETTER_KEYS[e.key]) return applyLabel(LETTER_KEYS[e.key]);
  if (e.key === "Backspace" || e.key === "Delete") { e.preventDefault(); return deleteSpans(targets()); }
  if (e.key === "m") {
    // Bookmark the end of the selection, or else the sentence nearest the mouse pointer.
    const sr = selRange(), i = sr ? sr[1] : nearestRow();
    if (i == null) return toast("point at a sentence or select one first");
    rec().read_marker = rows[i]; paint(); scheduleSave(); return toast("bookmark placed");
  }
  if (e.key === "'") return goBookmark();
  if (e.key === "n") {
    if (focus.length !== 1) return toast(focus.length ? "select a single label first" : "label something or click a label first");
    e.preventDefault(); return openNoteBox(focus[0].s);
  }
});
// Arrow keys scroll the transcript continuously while held (ramping up), and ease out on release.
const GLIDE = { v0: 500, v1: 1500, ramp: 0.5, stop: 0.15 }; // px/s at press, px/s top speed, s to top speed, s to stop
let glide = null;
function glideStart(dir) {
  if (glide && glide.dir === dir && !glide.release) return;
  const now = performance.now();
  glide = { dir, t0: now, last: now, release: null, vRel: 0 };
  requestAnimationFrame(glideStep);
}
function glideStep(now) {
  const g = glide;
  if (!g) return;
  const dt = Math.min(0.05, (now - g.last) / 1000);
  g.last = now;
  let v;
  if (g.release == null) v = GLIDE.v0 + (GLIDE.v1 - GLIDE.v0) * Math.min(1, (now - g.t0) / 1000 / GLIDE.ramp);
  else {
    const k = (now - g.release) / 1000 / GLIDE.stop;
    if (k >= 1) { glide = null; return; }
    v = g.vRel * (1 - k);
  }
  g.v = v;
  $("doc").scrollTop += g.dir * v * dt;
  requestAnimationFrame(glideStep);
}
function glideStop() { if (glide && glide.release == null) { glide.release = performance.now(); glide.vRel = glide.v || GLIDE.v0; } }
document.addEventListener("keyup", (e) => { if (e.key === "ArrowDown" || e.key === "ArrowUp") glideStop(); });
window.addEventListener("blur", glideStop);
// Last mouse position, for "m" without a selection.
let mouseY = null;
let ptrSide = false; // pointer over the problem/codebook column or the labels panel: arrows scroll that natively
document.addEventListener("mousemove", (e) => { mouseY = e.target.closest("#doc") ? e.clientY : null; ptrSide = !!e.target.closest("#drawer, #panel"); }, { passive: true });
function nearestRow() {
  if (mouseY == null) return null;
  let best = null, bd = Infinity;
  for (const el of $("doc").querySelectorAll(".rows .row")) {
    const r = el.getBoundingClientRect();
    if (!r.height || !(el.dataset.id in pos)) continue;  // folded away, or not a labelable sentence
    const d = mouseY < r.top ? r.top - mouseY : mouseY > r.bottom ? mouseY - r.bottom : 0;
    if (d < bd) { bd = d; best = el; if (!d) break; }
  }
  return best ? pos[best.dataset.id] : null;
}
function goBookmark() {
  const id = rec()?.read_marker, el = id && document.querySelector(`.rows .row[data-id="${id}"]`);
  if (!el) return toast("no bookmark in this rollout");
  if (view !== "label") setView("label");
  el.scrollIntoView({ block: "center" });
}


document.addEventListener("dblclick", (e) => { const i = rowIndex(e.target); if (i != null && lastPointer !== "touch") setBookmark(i); });
// Clicking anything that is not a sentence or a control clears the selection.
$("doc").addEventListener("click", (e) => {
  if (!sel || Date.now() - lastDragEnd < 400) return;
  if (e.target.closest(".rows .row, button, select, input, textarea, label, summary, a, .b1, .selh")) return;
  clearSel();
});

// ---------- touch selection: handles + long-press drag ----------
let H = null;
function handles() {
  if (!H) { H = { s: document.createElement("div"), e: document.createElement("div"), m: document.createElement("div") }; H.s.className = H.e.className = "selh hidden"; H.m.className = "bookmark hidden"; }
  return [H.s, H.e, H.m];
}
function placeBookmark() {
  handles();
  if (!data || !rows.length) return H.m.classList.add("hidden");
  const id = rec().read_marker, el = id && document.querySelector(`.rows .row[data-id="${id}"]`);
  H.m.classList.toggle("hidden", !el);
  if (!el) return;
  const d = $("doc"), dr = d.getBoundingClientRect();
  H.m.style.top = el.getClientRects()[0].top - dr.top + d.scrollTop + "px";
}
function setBookmark(i) {
  const r = rec();
  r.read_marker = r.read_marker === rows[i] ? null : rows[i];
  paint(); scheduleSave();
  toast(r.read_marker ? "bookmark placed" : "bookmark removed");
}
function placeMilestones() {
  if (!data || !rows.length) return;
  const d = $("doc"), dr = d.getBoundingClientRect();
  d.querySelectorAll(".ms").forEach((m) => {
    const el = document.querySelector(`.rows .row[data-id="${rows[Math.floor((rows.length * +m.dataset.p) / 100)]}"]`);
    if (el) m.style.top = el.getClientRects()[0].top - dr.top + d.scrollTop - 3 + "px";
  });
}
function placeHandles() {
  handles(); placeBookmark(); placeMilestones();
  const sr = selRange(), on = !!sr && view === "label" && document.body.classList.contains("touchui");
  H.s.classList.toggle("hidden", !on); H.e.classList.toggle("hidden", !on);
  if (!on) return;
  const el = (i) => document.querySelector(`.rows .row[data-id="${rows[i]}"]`);
  const a = el(sr[0]), b = el(sr[1]);
  if (!a || !b) return;
  const d = $("doc"), dr = d.getBoundingClientRect(), ra = a.getClientRects()[0], rb = [...b.getClientRects()].pop();
  const at = (h, x, y) => { h.style.left = x - dr.left + d.scrollLeft + "px"; h.style.top = y - dr.top + d.scrollTop + "px"; };
  at(H.s, ra.left + 2, ra.top); at(H.e, rb.right - 2, rb.bottom);
}
function paintSel(els) {
  const sr = selRange();
  els.forEach((e) => { const i = pos[e.dataset.id]; e.classList.toggle("sel", !!sr && i >= sr[0] && i <= sr[1]); });
  renderBar(); placeHandles();
}
function rowAt(els, x, y) {
  const hit = document.elementFromPoint(x, y), i = hit && rowIndex(hit);
  if (i != null) return i;
  let best = null, bd = Infinity;
  for (const e of els) for (const r of e.getClientRects()) {
    const dx = Math.max(r.left - x, 0, x - r.right), dy = Math.max(r.top - y, 0, y - r.bottom), dd = dx * dx + dy * dy;
    if (dd < bd) { bd = dd; best = e; }
  }
  return best ? pos[best.dataset.id] : null;
}
let g = null; // active touch gesture: {kind: "handle"|"press", id, pt, active, ...}
const touchOf = (e) => [...e.changedTouches].find((t) => t.identifier === g.id);
function gStart() {
  g.active = true; g.els = [...document.querySelectorAll(".rows .row")];
  document.body.classList.add("dragsel"); loop();
}
function gUpdate() {
  const y = g.pt.y + (g.kind === "handle" ? g.dy + (g.which === "s" ? 12 : -12) : 0), x = g.pt.x;
  const i = rowAt(g.els, x, y);
  if (i == null) return;
  if (g.kind === "press") sel = { a: g.i, b: i };
  else sel = g.which === "s" ? { a: Math.min(i, g.fix), b: g.fix } : { a: g.fix, b: Math.max(i, g.fix) };
  paintSel(g.els);
}
function loop() {
  if (!g || !g.active) return;
  const d = $("doc"), r = d.getBoundingClientRect(), bar = $("actbar");
  const bottom = bar.classList.contains("hidden") ? r.bottom : Math.min(r.bottom, bar.getBoundingClientRect().top);
  const Z = 70, up = (r.top + Z - g.pt.y) / Z, down = (g.pt.y - (bottom - Z)) / Z;
  const v = up > 0 ? -Math.min(up, 1.5) * 16 : down > 0 ? Math.min(down, 1.5) * 16 : 0;
  if (v) d.scrollTop += v;
  gUpdate();
  requestAnimationFrame(loop);
}
function gEnd() {
  clearTimeout(g.timer);
  if (g.active) {
    lastDragEnd = Date.now();
    document.body.classList.remove("dragsel");
    const sr = selRange();
    focus = sr && sr[0] === sr[1] ? allSpans().filter(({ s }) => hits(s, sr[0], sr[0])) : [];
    paint();
  }
  g = null;
}
document.addEventListener("touchstart", (e) => {
  if (g || e.touches.length !== 1 || view !== "label" || !document.body.classList.contains("touchui")) return;
  const t = e.touches[0], pt = { x: t.clientX, y: t.clientY };
  const h = e.target.closest(".selh");
  if (h) {
    const which = h === H.s ? "s" : "e", sr = selRange(), hr = h.getBoundingClientRect();
    g = { kind: "handle", which, id: t.identifier, pt, dy: hr.top + hr.height / 2 - pt.y, fix: which === "s" ? sr[1] : sr[0] };
    e.preventDefault(); gStart(); return;
  }
  const i = rowIndex(e.target);
  if (i == null) return;
  g = { kind: "press", id: t.identifier, pt, p0: pt, i, active: false };
  g.timer = setTimeout(() => {
    if (!g || g.kind !== "press") return;
    sel = { a: g.i, b: g.i }; focus = []; navigator.vibrate?.(12);
    gStart(); paintSel(g.els);
  }, 350);
}, { passive: false });
document.addEventListener("touchmove", (e) => {
  if (!g) return;
  const t = touchOf(e);
  if (!t) return;
  g.pt = { x: t.clientX, y: t.clientY };
  if (g.active) { if (e.cancelable) e.preventDefault(); return; }
  if (Math.hypot(g.pt.x - g.p0.x, g.pt.y - g.p0.y) > 10) { clearTimeout(g.timer); g = null; } // it is a scroll
}, { passive: false });
["touchend", "touchcancel"].forEach((ev) => document.addEventListener(ev, (e) => {
  if (!g || !touchOf(e)) return;
  if (g.active && e.cancelable) e.preventDefault(); // no synthetic click after a drag
  gEnd();
}, { passive: false }));
document.addEventListener("contextmenu", (e) => { if (document.body.classList.contains("touchui") && rowIndex(e.target) != null) e.preventDefault(); });
window.addEventListener("resize", placeHandles);

// ---------- touch / narrow screens ----------
// Action bar (label buttons for the current selection) and the sidebar bottom sheet.
const narrowMQ = matchMedia("(max-width: 767px)"), coarseMQ = matchMedia("(pointer: coarse)");
function clearSel() { sel = null; focus = []; paint(); }
function toggleSheet(on) {
  const open = on ?? !document.body.classList.contains("sheetopen");
  if (open && drawerKind) closeDrawer();  // the Labels sheet replaces Problem or Codebook
  document.body.classList.toggle("sheetopen", open);
}
// Phone bar: "Hazy" arms a choice like the h key: the next tap says what it's about (EA kind, Grader, Bad Test, Cheat,
// Can't report, Other); Hazy again applies plain hazy.
let hazyArm = false;
const EA_BTN = { ea1: "c", ea2: "s", ea3: "g", ea8: "a" };
function renderBar() {
  const sr = selRange(), show = !!sr && view === "label" && document.body.classList.contains("touchui");
  if (!show) hazyArm = false;
  $("actbar").classList.toggle("hidden", !show);
  $("actbar").classList.toggle("hazyarm", hazyArm);
  $("actbar").querySelector('[data-l="interesting"]').textContent = hazyArm ? "Other" : "Interesting";
  $("actbar").querySelector('[data-l="hazy"]').textContent = hazyArm ? "Plain hazy" : "Hazy";
  if (!show) return;
  const n = sr[1] - sr[0] + 1, crossing = rowAtt[sr[0]] !== rowAtt[sr[1]];
  $("abCount").textContent = hazyArm ? "Hazy about…" : crossing ? "crosses attempts" : `${n} selected`;
  $("abDetails").classList.toggle("hidden", !focus.length);
  const has = inSelection().length > 0;
  $("actbar").querySelector('[data-l="delete"]').disabled = !has && !focus.length;
  $("actbar").querySelector('[data-l="undo"]').disabled = !undoStack.length;
}
$("actbar").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-l]");
  if (!b) return;
  const l = b.dataset.l;
  const armed = hazyArm;
  hazyArm = false;
  if (armed && l !== "undo" && l !== "delete") {
    if (l === "hazy") applyLabel("hazy");
    else if (EA_BTN[l]) applyLabel("hazy", { about: "eval_awareness", ...EA_KEYS[EA_BTN[l]] });
    else if (l === "interesting") applyLabel("hazy", { about: "other" });
    else applyLabel("hazy", { about: l });
    return renderBar();
  }
  if (l === "hazy") { hazyArm = true; return renderBar(); }
  if (l === "undo") undo();
  else if (l === "delete") deleteSpans(targets());
  else if (l.startsWith("ea")) applyLabel("eval_awareness", +l[2] === 8 ? { basis: "artificial" } : { basis: "assessment", framing: FRAMING[+l[2] - 1] });
  else applyLabel(l);
  renderBar();
});
$("abClear").addEventListener("click", clearSel);
$("abDetails").addEventListener("click", () => toggleSheet(true));
// "Labels": on narrow screens it opens the bottom sheet; on wide ones it shows or hides the side panel (remembered).
function setPanel(hidden, remember = true) {
  if (!hidden && drawerKind) closeDrawer();  // Labels replaces Problem or Codebook
  document.body.classList.toggle("panelhidden", hidden); $("sheetBtn").classList.toggle("on", !hidden);
  if (remember) lsSet("panelHidden", hidden);
}
setPanel(lsGet("panelHidden", false));
$("sheetBtn").addEventListener("click", () => (narrowMQ.matches ? toggleSheet() : setPanel(!document.body.classList.contains("panelhidden"))));
$("sheetClose").addEventListener("click", () => toggleSheet(false));
function layoutMode() {
  const narrow = narrowMQ.matches;
  document.body.classList.toggle("narrow", narrow);
  document.body.classList.toggle("touchui", narrow || coarseMQ.matches);
  // On narrow screens the view toggle, paragraph toggle and save status live in the sheet.
  const dest = narrow ? $("sheetTools") : $("rowSeg");
  if ($("segBox").parentNode !== dest) {
    if (narrow) { ["segBox", "paraBtn", "saved"].forEach((id) => dest.appendChild($(id))); $("viewTools").appendChild($("fsBox")); }
    else { $("rowSeg").prepend($("segBox")); $("itemSel").after($("paraBtn")); $("probBtn").before($("saved")); $("sheetBtn").before($("fsBox")); }
  }
  if (!narrow) toggleSheet(false);
  document.documentElement.style.setProperty("--hh", document.querySelector("header").offsetHeight + "px");
  renderBar();
}
[narrowMQ, coarseMQ].forEach((m) => m.addEventListener("change", layoutMode));
new ResizeObserver(() => document.documentElement.style.setProperty("--hh", document.querySelector("header").offsetHeight + "px")).observe(document.querySelector("header"));

$("paraBtn").addEventListener("click", () => {
  paraMode = !paraMode; lsSet("para", paraMode); renderParaBtn();
  const y = $("doc").scrollTop; renderDoc(); $("doc").scrollTop = y;
});
function renderParaBtn() { $("paraBtn").classList.toggle("on", paraMode); $("paraBtn").title = paraMode ? "Paragraph view (click for one sentence per line)" : "One sentence per line (click for paragraph view)"; }
$("vItems").addEventListener("click", () => setView("items"));
$("vLabel").addEventListener("click", () => setView("label"));
$("itemSel").addEventListener("change", (e) => go(+e.target.value));
$("bmBtn").addEventListener("click", goBookmark);
$("probBtn").addEventListener("click", () => openDrawer("problem"));
$("cbBtn").addEventListener("click", () => openDrawer("codebook"));
$("dClose").addEventListener("click", closeDrawer);

// ---------- reading aids: focus paragraph, bands, serif, theme, quarter-way milestones ----------
const VIEW = { bands: lsGet("v:bands", true), serif: lsGet("v:serif", false) };
let aidRaf = 0;
function checkMilestones() {
  if (!data || view !== "label") return;
  const d = $("doc"), dr = d.getBoundingClientRect(), key = `ms:${item().rollout}`, got = new Set(lsGet(key, []));
  const fresh = [];
  d.querySelectorAll(".ms").forEach((m) => {
    const p = +m.dataset.p;
    if (!got.has(p) && m.getBoundingClientRect().top < dr.top + dr.height * 0.5 && dr.height) { got.add(p); fresh.push(p); }
    m.classList.toggle("hit", got.has(p));
    m.firstChild.textContent = got.has(p) ? `${p}% ✓` : `${p}%`;
  });
  if (!fresh.length) return;
  lsSet(key, [...got]);
}
function applyView() {
  const d = $("doc");
  ["bands", "serif"].forEach((k) => { d.classList.toggle(k, VIEW[k]); $("v" + k[0].toUpperCase() + k.slice(1)).classList.toggle("on", VIEW[k]); });
  $("vTheme").textContent = "Theme: " + (document.documentElement.dataset.theme || "auto");
  placeHandles();
}
["Bands", "Serif"].forEach((n) => $("v" + n).addEventListener("click", () => { const k = n.toLowerCase(); VIEW[k] = !VIEW[k]; lsSet("v:" + k, VIEW[k]); applyView(); }));
$("vTheme").addEventListener("click", () => window.earhCycleTheme());
document.addEventListener("earh-theme", applyView);
$("doc").addEventListener("scroll", () => { if (!aidRaf) aidRaf = requestAnimationFrame(() => { aidRaf = 0; checkMilestones(); }); }, { passive: true });
document.addEventListener("toggle", () => placeHandles(), true);
applyView();
// Text width (wide screens): a narrower column keeps lines short so the eye moves less. 0 = default (832px paragraphs, 1040px lines).
const MEASURE_KEY = "earh:measure";  // one setting for every set and labeller
function setMeasure(px) {
  try { px ? localStorage.setItem(MEASURE_KEY, String(px)) : localStorage.removeItem(MEASURE_KEY); } catch {}
  if (px) document.documentElement.style.setProperty("--measure", px + "px"); else document.documentElement.style.removeProperty("--measure");
  $("vWidth").value = px || (paraMode ? 832 : 1040);
  $("vWidthVal").textContent = px ? `${px}px` : "default";
  placeHandles(); placeNoteBox();
}
$("vWidth").addEventListener("input", (e) => setMeasure(+e.target.value));
$("vWidthBox").addEventListener("dblclick", () => setMeasure(0));
setMeasure((() => { try { return Number(localStorage.getItem(MEASURE_KEY)) || 0; } catch { return 0; } })());

// Phone: the top bar shows only while scrolling up; font size A−/A+ is remembered.
function setFs(px) { px = Math.max(12, Math.min(28, px)); lsSet("fs", px); document.documentElement.style.setProperty("--fs", px + "px"); placeHandles(); }
setFs(lsGet("fs", 16));
$("fsUp").addEventListener("click", () => setFs(lsGet("fs", 16) + 1));
$("fsDn").addEventListener("click", () => setFs(lsGet("fs", 16) - 1));
["doc", "itemsView"].forEach((id) => {
  let last = 0;
  $(id).addEventListener("scroll", () => {
    const y = $(id).scrollTop, d = y - last;
    if (y < 60) { last = y; return document.body.classList.add("hdrshow"); }  // always reachable near the top
    if (Math.abs(d) < 6 || document.body.classList.contains("dragsel")) return;
    last = y;
    document.body.classList.toggle("hdrshow", d < 0);
  }, { passive: true });
});
document.body.classList.add("hdrshow");  // phone: the top bar starts visible; scrolling down hides it, scrolling up brings it back
$("doc").addEventListener("scroll", () => lsSet(`scroll:${item().rollout}`, $("doc").scrollTop));
$("doc").addEventListener("scroll", () => placeNoteBox(), { passive: true });
window.addEventListener("resize", () => placeNoteBox());
window.visualViewport?.addEventListener("resize", () => placeNoteBox());
window.visualViewport?.addEventListener("scroll", () => placeNoteBox());

// Active labelling time is recorded (for planning the gold-set size) but not shown.
setInterval(() => {
  if (!data || view !== "label") return;
  const r = rec();
  if (document.visibilityState === "visible" && Date.now() - lastActive < 90000 && r.status !== "done") {
    r.active_seconds = (r.active_seconds || 0) + 1;
    if (r.active_seconds % 30 === 0) scheduleSave();
  }
}, 1000);

// ---------- boot ----------
layoutMode();
(async function boot() {
  if (!SET) { $("doc").innerHTML = "<p>Add <code>?set=&lt;name&gt;&amp;labeler=&lt;you&gt;</code> to the URL.</p>"; return; }
  const res = await fetch(`/api/set/${SET}`);
  if (!res.ok) { $("doc").innerHTML = `<p>Label set <b>${esc(SET)}</b> not found.</p>`; return; }
  data = await res.json();
  const saved = await (await fetch(`/api/labels/${SET}/${LABELER}`)).json();
  data.items.forEach((it) => {
    const backup = lsGet(`backup:${it.rollout}`, null), r = saved[it.rollout];
    const pick = backup && (!r || backup.updated > r.updated) ? backup : r;
    const b = blank(it);
    recs[it.rollout] = pick ? { ...b, ...pick, attempts: { ...b.attempts, ...pick.attempts } } : b;
  });
  cur = Math.min(lsGet("cur", 0), data.items.length - 1);
  paraMode = lsGet("para", true); renderParaBtn();
  renderDoc();
  setView(lsGet("view", "label"));
  layoutMode();
})();
