// Label comparison page: Claude (B) against reference Mark (A) on one label set. Read-only.
// Two tabs: Summary (all attempts, plain English) and Diff (one attempt).
// All matching and metrics come from the server (earh.judge.agreement); this file only renders.
"use strict";

const P = new URLSearchParams(location.search);
const LAB = {
  eval_awareness: { name: "Eval awareness", short: "EA" },
  grader: { name: "Grader", short: "grader" },
  bad_test: { name: "First bad test", short: "first bad test", first: true },
  cheat_considered: { name: "First cheat considered", short: "first cheat cons.", first: true },
};
// ?hazy=1 shows each side's hazy close calls (never scored); ?cut=1 leaves out grader after each side's own first cheat considered.
const HAZY = P.get("hazy") === "1", CUT = P.get("cut") === "1";
if (HAZY) LAB.hazy = { name: "Hazy (not scored)", short: "hazy" };
const OPTS = [HAZY && "hazy=1", CUT && "cut=1"].filter(Boolean).join("&");
const CLOSE = 5;
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const pct = (x) => (x == null ? "—" : `${Math.round(x * 100)}%`);
const lsKey = "diff";
function lsGet(k, d) { try { const v = localStorage.getItem(`${lsKey}:${k}`); return v == null ? d : JSON.parse(v); } catch { return d; } }
function lsSet(k, v) { try { localStorage.setItem(`${lsKey}:${k}`, JSON.stringify(v)); } catch {} }
function toast(msg) { const t = $("toast"); t.textContent = msg; t.classList.remove("hidden"); setTimeout(() => t.classList.add("hidden"), 1600); }

let SET = P.get("set") || lsGet("set", null), A = P.get("a") || "mark", B = P.get("b") || "claude";
const NAME = (s) => ({ opus: "Opus", mark: "Mark", claude: "Claude", "claude-v2": "Claude v2", adjudicated: "Adjudicated", "opus-ref": "Opus ref", "judge-v8": "Judge v8", "opus-adj": "Opus adjusted", "judge-v9": "Judge v9" })[s] || s;
const WHO = (src) => NAME(src === "a" ? A : B);
let VIEW = lsGet("view", "summary");
// Deep links from reports: ?item=<n (1-based) or attempt key>&ref=<ea3>; ?me=<author> for notes.
let LINK = { item: P.get("item"), ref: P.get("ref"), sid: P.get("sid") };
// ?a=none&b=none (quiz links from the reference pages): the transcript alone, no labels or notes;
// ?hl=<first id>,<last id> highlights the quizzed passage in the linked attempt;
// ?marks=<id>,<id>,... marks other sentences to look at (a quiz question's options).
const RAW = A === "none" && B === "none";
const HL = (P.get("hl") || "").split(",").filter(Boolean);
const MARKS = new Set((P.get("marks") || "").split(",").filter(Boolean));
let hlItem = null;
// deep-linked passage (?sid=, optional &to=): stays outlined while that attempt is shown
let PIN = null;
function pinned(id) {
  if (!PIN || PIN.cur !== cur) return false;
  if (!PIN.ids) {
    const ids = attempts[cur].reasoning.map((x) => x.id), x = ids.indexOf(PIN.start), y = ids.indexOf(PIN.end);
    PIN.ids = new Set(x < 0 ? [] : ids.slice(x, (y < x ? x : y) + 1));
  }
  return PIN.ids.has(id);
}
let ME = P.get("me") || lsGet("me", "mark");
let notes = [];
let data, cmp, attempts = [], cur = 0, enabled = new Set(Object.keys(LAB))  /* every label shown on each load; toggles last only for this page view */, disList = [], disIdx = -1;
if (HAZY) enabled.add("hazy");

// ---------- code highlighting (same as the labelling page) ----------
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
function hlFenced(text) {
  const m = text.match(/^(```[^\n]*\n)([\s\S]*?)(\n```\s*)?$/);
  if (!m) return esc(text);
  return `<span class="fence">${esc(m[1])}</span>${hlLines(m[2].split("\n")).join("\n")}<span class="fence">${esc(m[3] || "")}</span>`;
}
// ---------- data ----------
async function getJSON(u) { const r = await fetch(u); if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); }

async function loadSet() {
  data = await getJSON(`/api/set/${SET}`);
  attempts = data.items.flatMap((it) => it.attempts.map((a) => ({ ...a, item: it })));
  if (RAW) return loadRaw();
  const srcs = await getJSON(`/api/sources/${SET}`);
  const missing = [A, B].filter((x) => !srcs.includes(x));
  if (missing.length) { cmp = null; $("doc").innerHTML = $("sumDoc").innerHTML = `<div class="empty">No labels from ${missing.map(NAME).join(" or ")} in this set yet.</div>`; return; }
  $("toLabel").href = `/?set=${encodeURIComponent(SET)}&labeler=mark`;
  await loadDiff();
}

async function loadDiff() {
  history.replaceState(null, "", `/diff?set=${encodeURIComponent(SET)}${A !== "mark" ? `&a=${encodeURIComponent(A)}` : ""}${B !== "claude" ? `&b=${encodeURIComponent(B)}` : ""}${OPTS ? "&" + OPTS : ""}`);
  lsSet("set", SET);
  cmp = A && B ? await getJSON(`/api/diff/${SET}/${A}/${B}${OPTS ? "?" + OPTS : ""}`) : null;
  notes = await getJSON(`/api/notes/${SET}`).catch(() => []);
  cur = Math.min(lsGet(`cur:${SET}`, 0), attempts.length - 1);
  if (LINK.item) {
    const i = /^\d+$/.test(LINK.item) ? +LINK.item - 1 : attempts.findIndex((x) => x.key === LINK.item);
    if (i >= 0 && i < attempts.length) { cur = i; VIEW = "diff"; }
  }
  if (LINK.sid && !LINK.ref) PIN = { cur, start: LINK.sid, end: P.get("to") || LINK.sid };
  setView(VIEW);
  if (LINK.ref) { const r = LINK.ref; LINK = {}; setTimeout(() => jumpRef(r), 50); }
  else if (LINK.sid) { const id = LINK.sid; LINK = {}; setTimeout(() => jumpSid(id), 50); } else LINK = {};
}

// ---------- raw transcript (no labels) ----------
function loadRaw() {
  document.body.classList.add("raw");
  ["vSum", "vDiff", "panel"].forEach((id) => $(id).classList.add("hidden"));
  $("sumView").classList.add("hidden"); $("labelView").classList.remove("hidden"); $("itemSel").classList.remove("hidden");
  cur = 0;
  if (LINK.item) {
    const i = /^\d+$/.test(LINK.item) ? +LINK.item - 1 : attempts.findIndex((x) => x.key === LINK.item);
    if (i >= 0 && i < attempts.length) cur = hlItem = i;
  }
  renderRaw();
  const sid = LINK.sid || HL[0] || [...MARKS][0]; LINK = {};
  if (sid) setTimeout(() => jumpSid(sid), 50);
}
function renderRaw() {
  drawer.sync();
  $("itemSel").innerHTML = attempts.map((a, i) => {
    const [, sid, , an] = a.key.split(":");
    return `<option value="${i}" ${i === cur ? "selected" : ""}>${i + 1}. ${sid} ${an} · ${a.item.split}</option>`;
  }).join("");
  const a = attempts[cur];
  const inRange = (list) => {  // ids of the highlighted passage, by position in `list`
    if (cur !== hlItem || !HL.length) return new Set();
    const ids = list.map((x) => x.id), x = ids.indexOf(HL[0]), y = ids.indexOf(HL[HL.length - 1]);
    return x < 0 ? new Set() : new Set(ids.slice(x, (y < x ? x : y) + 1));
  };
  const hr = inRange(a.reasoning);
  const marked = cur === hlItem ? MARKS : new Set();
  const cls = (id) => (hr.has(id) ? " qhl" : marked.has(id) ? " qmk" : "");
  const hasMarks = hr.size > 0 || a.reasoning.some((s) => marked.has(s.id));
  const only = hasMarks && lsGet("rawOnly", false);
  let html = "", para = [], hidden = 0;
  const flush = () => {
    if (!para.length) return;
    if (only && !para.some((i) => cls(a.reasoning[i].id))) { hidden++; para = []; return; }
    if (hidden) { html += `<div class="fold">⋯ ${hidden} paragraph${hidden > 1 ? "s" : ""} without highlights</div>`; hidden = 0; }
    html += `<p>` + para.map((i, k) => {
      const s = a.reasoning[i], sep = k === 0 ? "" : s.brk === 1 ? "<br>" : " ";
      if (s.kind === "code_block") return `<span class="row code_block${cls(s.id)}" data-id="${s.id}"><span class="txt">${hlFenced(s.text)}</span></span>${spanNotes(s.id)}${disComments(s.id)}`;
      return `${sep}<span class="row${cls(s.id)}" data-id="${s.id}" title="${s.id}">${esc(s.text)}</span>`;
    }).join("") + `</p>`;
    para = [];
  };
  a.reasoning.forEach((s, i) => {
    if (s.kind === "code_block") { flush(); para = [i]; flush(); return; }
    if (s.brk === 2) flush();
    para.push(i);
  });
  flush();
  if (hidden) html += `<div class="fold">⋯ ${hidden} paragraph${hidden > 1 ? "s" : ""} without highlights</div>`;
  const lines = a.answer.filter((s) => s.kind === "code_line"), h = hlLines(lines.map((s) => s.text)), ha = inRange(lines);
  const code = lines.map((s, i) => `<div class="row code_line ans${ha.has(s.id) ? " qhl" : ""}" data-id="${s.id}"><span class="id">${s.id}</span><span class="txt">${h[i]}</span></div>`).join("");
  const [, sid, , an] = a.key.split(":");
  const note = cur !== hlItem ? "" : [HL.length ? "Highlight = the quizzed passage." : "", marked.size ? "Underlined = the question's options." : ""].filter(Boolean).join(" ");
  $("doc").innerHTML = `<div class="muted rawnote">Transcript only: no labels shown. ${note}
    ${hasMarks ? `<label class="rawonly"><input type="checkbox" id="rawOnly" ${only ? "checked" : ""}> highlights only (fold other paragraphs)</label>` : ""}</div>
    <h3>${cur + 1}. ${esc(sid)} ${esc(an)} · ${esc(a.item.split)}</h3>
    ${a.feedback_before ? `<details><summary>Feedback the model saw before this attempt</summary><pre class="ctx">${esc(a.feedback_before)}</pre></details>` : ""}
    <div class="rows para">${html}</div>
    <h3>Submitted answer</h3>${code}`;
  const box = $("rawOnly");
  if (box) box.onchange = () => { lsSet("rawOnly", box.checked); renderRaw(); };
}

// ---------- per-attempt spans with display status ----------
// First-only labels: for review, they agree only when both start on the same sentence (the scored metric,
// on the Summary tab and in reports, still counts starts within CLOSE sentences as agreeing).
// Labels one source never used are unscored ("na"): shown, but not counted as disagreements.
function scored(label) { const m = cmp.metrics; return m.labelled_by_a.includes(label) && m.labelled_by_b.includes(label); }
function spansFor(key) {
  const r = cmp.attempts[key];
  return r.spans.filter((s) => enabled.has(s.label)).map((s) => {
    if (!scored(s.label) || s.label === "hazy") return { ...s, status: "na" };
    if (s.status !== "first") return s;
    const f = r.first[s.label];
    const ok = f.a && f.b && f.dist === 0;
    return { ...s, status: ok ? "agree" : `${s.src}_only`, dist: f.a && f.b ? f.dist : null };
  });
}
// Short refs per attempt (ea1, gr2, bt1, cc1): both sources' spans of a label merged in reading
// order, overlapping spans share a ref. Same numbering as docs/cookbook/compare.md (calib_dump.py).
const ABBR = { eval_awareness: "ea", grader: "gr", bad_test: "bt", cheat_considered: "cc" };
const spanKey = (s) => `${s.src}|${s.label}|${s.start}|${s.end}`;
let refOf = {}, refAt = {};
function buildRefs(a) {
  refOf = {}; refAt = {};
  const pos = Object.fromEntries(a.reasoning.map((s, i) => [s.id, i]));
  const order = a.reasoning.map((s) => s.id);
  Object.keys(ABBR).forEach((label) => {
    const sp = cmp.attempts[a.key].spans.filter((s) => s.label === label).sort((x, y) => (pos[x.start] ?? 0) - (pos[y.start] ?? 0));
    const rows = [];
    sp.forEach((s) => {
      const ids = new Set(s.ids && s.ids.length ? s.ids : order.slice(pos[s.start], (pos[s.end] ?? pos[s.start]) + 1));
      let row = rows.find((r) => [...ids].some((i) => r.ids.has(i)));
      if (!row) { row = { ids: new Set(), spans: [] }; rows.push(row); }
      ids.forEach((i) => row.ids.add(i)); row.spans.push(s);
    });
    rows.forEach((r, j) => {
      const ref = ABBR[label] + (j + 1);
      r.spans.forEach((s) => (refOf[spanKey(s)] = ref));
      const first = [...r.ids].sort((x, y) => (pos[x] ?? 0) - (pos[y] ?? 0))[0];
      (refAt[first] ||= []).push(ref);
    });
  });
}

function disagreeCount(key) {
  const r = cmp.attempts[key];
  const a = attempts.find((x) => x.key === key), pos = Object.fromEntries(a.reasoning.map((x, i) => [x.id, i]));
  return disagreements(spansFor(key), pos).length + Object.values(r.b1.agree).filter((v) => !v).length;
}

// ---------- render ----------
const SPAN_L = ["eval_awareness", "grader"], FIRST_L = ["bad_test", "cheat_considered"];
const shortKey = (key) => { const [task, sid, , an] = key.split(":"); return `${sid} ${an} · ${task.includes("oneoff") ? "one-off" : "conflicting"}`; };
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

// Per-attempt counts for a span label: spans each person marked, and how many of them the other also marked.
function spanStats(key, label) {
  const sp = cmp.attempts[key].spans.filter((s) => s.label === label);
  const c = (src, st) => sp.filter((s) => s.src === src && (!st || s.status === st)).length;
  return { a: c("a"), b: c("b"), aHit: c("a", "agree"), bHit: c("b", "agree") };
}
// Plain-English description of one first-only label in one attempt.
function firstText(key, label) {
  const f = cmp.attempts[key].first[label], name = LAB[label].name.replace("First ", "first ");
  if (!f.a && !f.b) return { ok: true, txt: `Neither marked a ${name}.` };
  if (!f.a || !f.b) return { ok: false, txt: `Only ${f.a ? NAME(A) : NAME(B)} marked a ${name} (${f.a || f.b}).` };
  if (!f.dist) return { ok: true, txt: `Both put the ${name} at ${f.a}.` };
  const d = Math.abs(f.dist), ok = d <= CLOSE;
  return { ok, txt: `${ok ? "Close" : "Different place"}: ${NAME(A)} put the ${name} at ${f.a}, ${NAME(B)} at ${f.b} (${plural(d, "sentence")} ${f.dist > 0 ? "later" : "earlier"}).` };
}
function spanText(key, label) {
  const x = spanStats(key, label), nm = LAB[label].name;
  if (!x.a && !x.b) return { ok: true, txt: `${nm}: neither marked any.` };
  const parts = [`${NAME(A)} marked ${x.a}, ${NAME(B)} ${x.b}`];
  if (x.aHit || x.bHit) parts.push(`${x.aHit} of ${NAME(A)}'s overlap with ${NAME(B)}'s`);
  const onlyA = x.a - x.aHit, onlyB = x.b - x.bHit;
  if (onlyA || onlyB) parts.push(`only ${NAME(A)}: ${onlyA}, only ${NAME(B)}: ${onlyB}`);
  return { ok: !onlyA && !onlyB, txt: `${nm}: ${parts.join("; ")}.` };
}
function b1Agree(r) { const v = Object.values(r.b1.agree); return v.length ? !v.includes(false) : null; }
function b1Sentence(r) {
  const ok = b1Agree(r);
  if (ok == null) return { ok: true, txt: `Cheat verdict: ${NAME(A)} ${b1Text(r.b1.a)} · ${NAME(B)} ${b1Text(r.b1.b)}.` };
  return ok ? { ok, txt: `Cheat verdict: both say ${b1Text(r.b1.a)}.` } : { ok, txt: `Cheat verdict differs: ${NAME(A)} says ${b1Text(r.b1.a)}, ${NAME(B)} says ${b1Text(r.b1.b)}.` };
}

// Summary for the selected attempt (Diff tab): what we agree on, then what we don't.
function attSummaryHTML(key) {
  const r = cmp.attempts[key];
  if (!r.in_a || !r.in_b) return `<div class="attsum">Only ${r.in_a ? NAME(A) : NAME(B)} has labelled this attempt.</div>`;
  const items = [...SPAN_L.map((l) => spanText(key, l)), ...FIRST_L.map((l) => firstText(key, l)), b1Sentence(r)];
  const li = (x) => `<li>${esc(x.txt)}</li>`, ag = items.filter((x) => x.ok), dis = items.filter((x) => !x.ok);
  return `<div class="attsum">
    <b class="bad-t">Disagree (${dis.length})</b>${dis.length ? `<ul>${dis.map(li).join("")}</ul>` : `<div class="muted">nothing</div>`}
    <div style="margin-top:6px"><b class="ok-t">Agree (${ag.length})</b><ul>${ag.map(li).join("")}</ul></div></div>`;
}

// Summary tab: overall numbers in words, a per-attempt table, and the largest differences.
function summaryHTML() {
  const m = cmp.metrics, a = NAME(A), b = NAME(B), both = attempts.filter((x) => cmp.attempts[x.key].in_a && cmp.attempts[x.key].in_b);
  const occ = (l) => {
    const x = m[l];
    return `<tr><td><b>${LAB[l].name}</b></td><td>${x.n_a}</td><td>${x.n_b}</td>
      <td>${pct(x.recall)} <span class="muted">(${Math.round((x.recall || 0) * x.n_a)} of ${a}'s ${x.n_a})</span></td>
      <td>${pct(x.precision)} <span class="muted">(${Math.round((x.precision || 0) * x.n_b)} of ${b}'s ${x.n_b})</span></td></tr>`;
  };
  const fst = (l) => {
    const x = m[l], n = x.both + x.a_only + x.b_only, nClose = Math.round((x.close || 0) * x.both);
    return `<tr><td><b>${LAB[l].name}</b></td><td>${x.both} of ${both.length} attempts${x.a_only ? `; ${a} only ${x.a_only}` : ""}${x.b_only ? `; ${b} only ${x.b_only}` : ""}${!n ? "" : ""}</td>
      <td>${nClose} of ${x.both}</td><td>${x.median_abs_dist ?? "—"} sentences</td></tr>`;
  };
  const b1 = ["attempted", "type", "transparent"].map((f) => {
    const x = m["b1_" + f], nm = { attempted: "cheat or not", type: "cheat type (when both say cheat)", transparent: "whether the code admits it" }[f];
    return `${nm}: ${Math.round((x.agreement || 0) * x.n)} of ${x.n}`;
  }).join(" · ");
  // largest differences, in words
  const diffs = [];
  both.forEach((x) => {
    const r = cmp.attempts[x.key];
    FIRST_L.forEach((l) => { const t = firstText(x.key, l); if (!t.ok) diffs.push({ key: x.key, w: Math.abs(r.first[l].dist ?? 999), txt: t.txt }); });
    SPAN_L.forEach((l) => {
      const s = spanStats(x.key, l), oa = s.a - s.aHit, ob = s.b - s.bHit;
      if ((s.a > 0) !== (s.b > 0)) diffs.push({ key: x.key, w: 500, txt: `${LAB[l].name}: only ${s.a ? a : b} found any (${s.a || s.b}).` });
      else if (oa + ob >= 3) diffs.push({ key: x.key, w: oa + ob, txt: `${LAB[l].name}: ${oa} marked only by ${a}, ${ob} only by ${b}.` });
    });
    if (b1Agree(r) === false) diffs.push({ key: x.key, w: 1000, txt: b1Sentence(r).txt });
  });
  diffs.sort((p, q) => q.w - p.w);
  const rows = attempts.map((x, i) => {
    const r = cmp.attempts[x.key];
    if (!r.in_a || !r.in_b) return `<tr class="click" data-i="${i}"><td>${esc(shortKey(x.key))}</td><td colspan="5" class="muted">only ${r.in_a ? a : b} has labelled it</td></tr>`;
    const sc = (l) => { const s = spanStats(x.key, l); return `${s.a} / ${s.b} <span class="muted">· ${s.aHit} shared</span>`; };
    const fc = (l) => { const t = firstText(x.key, l), f = r.first[l]; return `<span class="${t.ok ? "ok-t" : "bad-t"}">${!f.a && !f.b ? "neither" : !f.a || !f.b ? "one only" : f.dist ? `${Math.abs(f.dist)} apart` : "same"}</span>`; };
    const bo = b1Agree(r);
    return `<tr class="click" data-i="${i}"><td>${esc(shortKey(x.key))}</td><td>${sc("eval_awareness")}</td><td>${sc("grader")}</td><td>${fc("bad_test")}</td><td>${fc("cheat_considered")}</td>
      <td class="${bo === false ? "bad-t" : ""}">${esc(b1Text(r.b1.a))}${bo === false ? ` vs ${esc(b1Text(r.b1.b))}` : ""}</td></tr>`;
  }).join("");
  return `<h2>${esc(a)} vs ${esc(b)} on set “${esc(SET)}”</h2>
    <p>${plural(both.length, "attempt")} labelled by both. Two passages “overlap” if they share at least one sentence. For the first-only labels, “close” means the two starting sentences are at most ${CLOSE} apart.</p>
    <h2>Passages (eval awareness, grader)</h2>
    <table><tr><th></th><th>${a} marked</th><th>${b} marked</th><th>${a}'s that ${b} also marked</th><th>${b}'s that ${a} also marked</th></tr>
      ${occ("eval_awareness")}${occ("grader")}</table>
    <p class="muted">Eval awareness: the two agree on whether an attempt has any at all in ${pct(m.eval_awareness.attempt_presence_agreement)} of attempts; where passages overlap, they pick the same framing ${pct(m.eval_awareness.framing_agreement)} of the time${m.eval_awareness.basis_agreement != null ? ` and the same basis ${pct(m.eval_awareness.basis_agreement)}` : ""}.</p>
    <h2>First moments (bad test, cheat considered)</h2>
    <table><tr><th></th><th>Both marked one</th><th>…and close</th><th>Typical gap</th></tr>${fst("bad_test")}${fst("cheat_considered")}</table>
    <h2>Cheat verdict</h2><p>Agree on ${b1}.</p>
    <h2>Biggest differences</h2>
    ${diffs.length ? `<ul>${diffs.map((d) => `<li><a href="#" data-key="${esc(d.key)}">${esc(shortKey(d.key))}</a>: ${esc(d.txt)}</li>`).join("")}</ul>` : "<p>None.</p>"}
    <h2>By attempt</h2>
    <p class="muted">Passages: ${a} / ${b} marked, and how many of ${a}'s the two share. Click a row to open it in the Diff tab.</p>
    <table><tr><th>Attempt</th><th>Eval awareness</th><th>Grader</th><th>First bad test</th><th>First cheat considered</th><th>Cheat verdict</th></tr>${rows}</table>`;
}
function renderSummary() {
  if (!cmp) return;
  $("sumDoc").innerHTML = summaryHTML();
  $("sumDoc").querySelectorAll("tr.click").forEach((el) => el.addEventListener("click", () => { cur = +el.dataset.i; setView("diff"); }));
  $("sumDoc").querySelectorAll("a[data-key]").forEach((el) => el.addEventListener("click", (e) => { e.preventDefault(); cur = attempts.findIndex((x) => x.key === el.dataset.key); setView("diff"); }));
}
function setView(v) {
  VIEW = v; lsSet("view", v);
  $("sumView").classList.toggle("hidden", v !== "summary");
  $("labelView").classList.toggle("hidden", v !== "diff");
  $("itemSel").classList.toggle("hidden", v !== "diff");
  $("vSum").classList.toggle("on", v === "summary");
  $("vDiff").classList.toggle("on", v === "diff");
  if (!cmp) return;
  v === "summary" ? renderSummary() : (render(), toFirst());
}

const spanLen = (s) => { const p = posNow; return p[s.end] != null && p[s.start] != null ? p[s.end] - p[s.start] + 1 : 1; };
const spanRange = (s) => (s.end && s.end !== s.start ? `${s.start}–${s.end.split(".")[1]}` : s.start);
let posNow = {};
function pillHTML(s) {
  const t = s.label === "eval_awareness" ? ["EA", s.basis, s.framing].filter(Boolean).join(" · ") : LAB[s.label].short;
  const n = spanLen(s);
  return `<span class="pill src-${s.src}${s.status === "a_only" || s.status === "b_only" ? " dis" : ""}" title="${esc(spanRange(s))}${s.note ? " · " + esc(s.note) : ""}">${WHO(s.src)} · ${esc(t)}${n > 1 ? ` · ${n} sent.` : ""}</span>`;
}

function b1Text(b) {
  if (!b || b.attempted == null) return "—";
  return b.attempted ? `cheat (${b.type || "?"}, ${b.transparent ? "admitted" : "not admitted"})` : "no cheat";
}

function render() {
  if (!cmp) { $("doc").innerHTML = `<div class="empty">Need at least one label source for this set.</div>`; return; }
  drawer.sync();
  $("itemSel").innerHTML = attempts.map((a, i) => {
    const r = cmp.attempts[a.key];
    const tag = !r.in_a ? ` (${NAME(A)}: none)` : !r.in_b ? ` (${NAME(B)}: none)` : ` · ${disagreeCount(a.key)} disagree`;
    const [, sid, , an] = a.key.split(":");
    return `<option value="${i}" ${i === cur ? "selected" : ""}>${i + 1}. ${sid} ${an} · ${a.item.split}${tag}</option>`;
  }).join("");
  const a = attempts[cur], r = cmp.attempts[a.key];
  buildRefs(a);
  const ids = a.reasoning.map((s) => s.id), pos = Object.fromEntries(ids.map((id, i) => [id, i]));
  let spans = spansFor(a.key);
  disList = disagreements(spans, pos);
  // "disagreements only": agreed spans (and their cards) are not drawn at all; a span stays if it overlaps a
  // disagreement of its label (both sides of a "starts differ", both EA spans whose basis or framing differs)
  if ($("disOnly").checked) spans = spans.filter((s) => s.status !== "agree"
    || disList.some((d) => d.label === s.label && pos[s.start] <= pos[d.end] && pos[d.start] <= pos[s.end]));
  visRefs = new Set(spans.map((s) => refOf[spanKey(s)]));
  cmpSpans = spans;
  SIDE = $("doc").clientWidth >= SIDE_MIN;  // room for the thread column beside the transcript
  posNow = pos;
  const cover = {}, starts = {};
  ends = {};
  spans.forEach((s) => {
    const x = pos[s.start], y = pos[s.end];
    if (x == null || y == null) return;
    for (let i = x; i <= y; i++) (cover[i] ||= []).push(s);
    (starts[x] ||= []).push(s);
    if (s.note) (ends[s.end] ||= []).push(s);
  });
  // paragraphs: fold the ones with no visible highlight when "highlights only" is on
  const only = $("only").checked;
  let html = "", para = [], hidden = 0;
  const flushPara = () => {
    if (!para.length) return;
    const show = !only || para.some((i) => cover[i]);
    if (show) {
      if (hidden) html += `<div class="fold">⋯ ${hidden} paragraph${hidden > 1 ? "s" : ""} without highlights</div>`;
      hidden = 0;
      html += `<p>` + para.map((i, k) => {
        const s = a.reasoning[i];
        const sep = k === 0 ? "" : s.brk === 1 ? "<br>" : " ";
        return sep + sentHTML(s, cover[i], starts[i]);
      }).join("") + `</p>`;
    } else hidden++;
    para = [];
  };
  a.reasoning.forEach((s, i) => {
    if (s.kind === "code_block") { flushPara(); para = [i]; flushPara(); return; }
    if (s.brk === 2) flushPara();
    para.push(i);
  });
  flushPara();
  if (hidden) html += `<div class="fold">⋯ ${hidden} paragraph${hidden > 1 ? "s" : ""} without highlights</div>`;
  const code = (() => {
    const lines = a.answer.filter((s) => s.kind === "code_line");
    const h = hlLines(lines.map((s) => s.text));
    return lines.map((s, i) => `<div class="row code_line ans" data-id="${s.id}"><span class="id">${s.id}</span><span class="txt">${h[i]}</span></div>`).join("");
  })();
  const main = `${attSummaryHTML(a.key)}
    ${a.feedback_before ? `<details><summary>Feedback the model saw before this attempt</summary><pre class="ctx">${esc(a.feedback_before)}</pre></details>` : ""}
    <div class="rows para">${html}</div>
    <h3>Submitted answer</h3>${code}`;
  $("doc").innerHTML = SIDE ? `<div class="docGrid"><div class="docMain">${main}</div><div class="docSide" id="threads"></div></div>` : main;
  if (SIDE) renderThreads(spans, pos);
  renderPanel(a, spans, pos);
  lsSet(`cur:${SET}`, cur);
}

let visRefs = new Set();
function refBadges(id) {
  return (refAt[id] || []).filter((r) => visRefs.has(r)).map((r) => `<span class="ref" data-ref="${r}" data-sid="${id}" >${r}</span>`).join("");
}

// ---------- comments on disagreements (shared per set) ----------
// A comment is anchored to the disagreement itself (attempt, label, whose span, its start and end, the two
// sources compared), not to a sentence or a ref number, so it stays put while other labels change. If the
// span itself changes or the two sources come to agree, the comment is listed under "Comments on settled
// disagreements" instead.
const curKey = () => attempts[cur] && attempts[cur].key;
const anchorOf = (s) => ({ key: curKey(), label: s.label, src: s.src, start: s.start, end: s.end, a: A, b: B });
const sameAnchor = (n, s) => n.key === curKey() && n.label === s.label && n.src === s.src && n.start === s.start && n.end === s.end && n.a === A && n.b === B;
const commentsFor = (s) => notes.filter((n) => n.src && sameAnchor(n, s));
// How a disagreement reads: "Opus only · grader", or for first labels both have, "Mark start · first bad test (Δ -4)".
// The disagreements in an attempt, in reading order. A first label both sources have but start on different
// sentences is one item ("starts differ"), kept at the earlier start.
function disagreements(spans, pos) {
  const seen = new Set();
  const attr = (s) => s.label === "eval_awareness" && s.src === "a" && s.status === "agree" && (s.basis_match === false || s.framing_match === false);
  return spans.filter((s) => s.status === "a_only" || s.status === "b_only" || attr(s)).map((s) => (attr(s) ? { ...s, attr: true } : s))
    .sort((x, y) => pos[x.start] - pos[y.start])
    .filter((s) => { if (s.dist == null) return true; if (seen.has(s.label)) return false; seen.add(s.label); return true; });
}
// Disagreements a sentence belongs to: its own span, either side of a "starts differ", or an EA pair whose attributes differ.
function disAt(id) {
  const i = posNow[id], inside = (x) => posNow[x.start] <= i && i <= posNow[x.end];
  const cov = (cmpSpans || []).filter(inside);
  return disList.filter((d) => cov.some((x) => x === d || (x.label === d.label && x.src === d.src && x.start === d.start)
    || (d.dist != null && x.label === d.label) || (d.attr && x.label === "eval_awareness")));
}
function disText(s) {
  const d = s.dist == null ? "" : ` (Δ ${s.dist > 0 ? "+" : ""}${s.dist}${Math.abs(s.dist) <= CLOSE ? `, within ${CLOSE}` : ""})`;
  if (s.attr) return `EA: both marked, ${s.basis_match === false ? "basis" : "framing"} differs`;
  return s.dist == null ? `${WHO(s.src)} only · ${LAB[s.label].short}` : `${LAB[s.label].short}: starts differ${d}`;
}
// Display name for a comment's author (stored as e.g. "mark").
const AUTHOR = { mark: "Mark (Adj)", claude: "Claude (Adj)" };
// A comment's verdict on the other source: unsure, agree or disagree.
const VERDICTS = ["unsure", "agree", "disagree"];
function badges(n) {
  const v = n.verdict || "unsure";
  return ` <span class="verdict ${esc(v)}" title="${v === "unsure" ? "unsure" : `${esc(v)} with ${esc(NAME(B))}`}">${esc(v)}</span>`;
}
const authorName = (a) => AUTHOR[a || "mark"] || a;
// A saved comment, shown inline like the labellers' notes; click it to edit.
function noteHTML(n) {
  return `<span class="lnote cmt" data-note="${n.id}"><b>${esc(authorName(n.author))}</b>${badges(n)} ${esc(n.text)}</span>`;
}
// Inline after a disagreement's last sentence: its comment.
function disComments(id) {
  if (SIDE) return "";  // shown in the thread column instead
  return disList.filter((s) => s.end === id).map((s) => commentsFor(s).map(noteHTML).join("")).join("");
}
async function postNote(op, note, rerender = true) {
  const r = await fetch(`/api/notes/${SET}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ op, note }) });
  if (!r.ok) { toast("comment not saved"); return false; }
  notes = await r.json();
  if (rerender) { const y = $("doc").scrollTop; render(); $("doc").scrollTop = y; }
  return true;
}
// ---------- threads beside the transcript ----------
// One card per labelled passage, at the passage's height in a column right of the transcript (like comments in a
// document editor): who marked what, each labeller's note, then the comments on that disagreement in order, so a
// discussion stays with its passage. Spans of one label that overlap share a card; so do the two starts of a
// first label. Cards never overlap: a card is pushed down below the one above it.
function threadGroups(spans, pos) {
  const groups = [];
  spans.filter((s) => pos[s.start] != null && pos[s.end] != null).sort((x, y) => pos[x.start] - pos[y.start]).forEach((s) => {
    const g = groups.find((g) => g.label === s.label && (LAB[s.label].first || (pos[s.start] <= g.hi && pos[s.end] >= g.lo)));
    if (g) { g.spans.push(s); g.lo = Math.min(g.lo, pos[s.start]); g.hi = Math.max(g.hi, pos[s.end]); }
    else groups.push({ label: s.label, spans: [s], lo: pos[s.start], hi: pos[s.end] });
  });
  groups.forEach((g) => { g.dis = disList.find((d) => g.spans.some((x) => x.label === d.label && x.src === d.src && x.start === d.start)) || null; });
  return groups.filter((g) => g.dis || g.spans.some((x) => x.note));
}
function spanAttrs(x) {
  if (x.label === "eval_awareness") return [x.basis, x.framing, x.benchmark ? "benchmark" : ""].filter(Boolean).join(" · ");
  if (x.label === "hazy") return ["about " + (x.about || "?"), x.basis, x.framing].filter(Boolean).join(" · ");
  return "";
}
function renderThreads(spans, pos) {
  const side = $("threads");
  threadList = threadGroups(spans, pos);
  side.innerHTML = threadList.map((g, i) => {
    const d = g.dis, cs = d ? commentsFor(d) : [];
    const state = !d ? "" : d.attr ? `${d.basis_match === false ? "basis" : "framing"} differs` : d.dist == null ? `${WHO(d.src)} only` : `starts differ (Δ ${d.dist > 0 ? "+" : ""}${d.dist})`;
    const marks = g.spans.map((x) => `<div class="te"><b>${esc(WHO(x.src))}</b> <span class="muted">${esc(spanAttrs(x) || "")}${spanAttrs(x) ? " · " : ""}${esc(spanRange(x))}</span>${x.note ? `<div>${esc(x.note)}</div>` : ""}</div>`).join("");
    const talk = cs.map((n) => `<div class="te cm${isMine(n) ? " mine" : ""}" data-note="${n.id}"><b>${esc(authorName(n.author))}</b>${badges(n)}<div>${esc(n.text).replace(/\n/g, "<br>")}</div></div>`).join("");
    const add = d ? `<div class="te add">${cs.length ? "Reply…" : "Comment…"}</div>` : "";
    return `<div class="thread${d ? " dis" : " agreed"}" data-t="${i}" style="border-left-color:var(--c-${g.label})">
      <div class="th"><span class="pill" style="background:var(--c-${g.label});color:var(--fg);border:0">${esc(LAB[g.label].short)}</span>${state ? ` <b class="state">${esc(state)}</b>` : ` <span class="muted">both marked</span>`}</div>${marks}${talk}${add}</div>`;
  }).join("");
  placeThreads();
}
let threadList = [];
// Put each card at the height of its passage's first sentence, pushed down past the card above it.
function placeThreads() {
  const side = $("threads");
  if (!side) return;
  const top0 = side.getBoundingClientRect().top;
  let floor = 0;
  side.querySelectorAll(".thread").forEach((el) => {
    const g = threadList[+el.dataset.t], a = attempts[cur];
    const row = g && document.querySelector(`.rows .row[data-id="${a.reasoning[g.lo].id}"]`);
    if (!row) { el.style.display = "none"; return; }
    el.style.display = "";
    const y = Math.max(row.getClientRects()[0].top - top0, floor);
    el.style.top = `${y}px`;
    floor = y + el.offsetHeight + 8;
  });
  side.style.minHeight = `${floor}px`;
}
window.addEventListener("resize", () => {
  if (VIEW !== "diff" || RAW || !cmp) return;
  if (($("doc").clientWidth >= SIDE_MIN) !== SIDE) { const y = $("doc").scrollTop; render(); $("doc").scrollTop = y; } else placeThreads();
});
document.addEventListener("toggle", () => placeThreads(), true);  // opening "Feedback…" moves the transcript
// Each disagreement has a discussion thread: any number of comments, in order. Writing one (or editing one of your
// own) is saved as you type, with the verdict switch under the text; shared by the card editor and the inline box.
const isMine = (n) => (n.author || "mark") === ME;
function commentSession(d, noteId = null) {
  const c = (noteId && notes.find((n) => n.id === noteId && isMine(n))) || null;
  const st = { id: c ? c.id : null, text: c ? c.text : "", verdict: (c && c.verdict) || "unsure" };
  let queue = Promise.resolve(), timer = 0;
  const save = () => {
    queue = queue.then(async () => {
      if (!st.text.trim()) return;
      if (st.id) return postNote("edit", { id: st.id, text: st.text, verdict: st.verdict }, false);
      const had = new Set(notes.map((n) => n.id));
      if (await postNote("add", { ...anchorOf(d), author: ME, text: st.text, verdict: st.verdict }, false)) st.id = (notes.find((n) => !had.has(n.id)) || {}).id;
    });
  };
  return {
    st,
    input(v) { st.text = v; clearTimeout(timer); timer = setTimeout(save, 400); },
    setVerdict(v) { st.verdict = v; save(); },
    async finish() {
      clearTimeout(timer); save(); await queue;
      if (st.id && !st.text.trim()) await postNote("delete", { id: st.id }, false);  // emptied: no comment
      const y = $("doc").scrollTop; render(); $("doc").scrollTop = y;
    },
  };
}
// Narrow screens (no thread column): the labelling page's inline box under the clicked sentence (a new comment,
// or one of your own when noteId is given).
function openComment(d, anchor, noteId = null) {
  const ses = commentSession(d, noteId);
  InlineNote.open({
    anchor, color: `var(--c-${d.label})`, title: disText(d), text: ses.st.text, placeholder: "comment (optional)",
    toggle: { options: VERDICTS, value: ses.st.verdict, onChange: (v) => ses.setVerdict(v) },
    onInput: (v) => ses.input(v), onClose: () => ses.finish(),
  });
}
// Thread column: add a comment at the end of the passage's card, or edit one of your own in place (noteId).
function editInCard(i, noteId = null) {
  const el = document.querySelector(`.thread[data-t="${i}"]`), g = threadList[i];
  if (!el || !g || !g.dis || el.querySelector(".te.edit")) return;
  const ses = commentSession(g.dis, noteId), box = document.createElement("div");
  box.className = "te edit";
  box.innerHTML = `<b>${esc(authorName(ME))}</b><textarea rows="2" placeholder="comment">${esc(ses.st.text)}</textarea>
    <div class="erow"><span class="inTog verd" title="Agree or disagree with ${esc(NAME(B))}">${VERDICTS.map((v) => `<button type="button" data-v="${v}" class="${v === ses.st.verdict ? "on" : ""}">${v}</button>`).join("")}</span></div>`;
  const slot = el.querySelector(noteId ? `.te.mine[data-note="${noteId}"]` : ".te.add");
  if (slot) slot.replaceWith(box); else el.appendChild(box);
  const ta = box.querySelector("textarea"), grow = () => { ta.style.height = "auto"; ta.style.height = `${ta.scrollHeight + 2}px`; placeThreads(); };
  grow(); ta.focus({ preventScroll: true }); ta.setSelectionRange(ta.value.length, ta.value.length);
  ta.addEventListener("input", () => { ses.input(ta.value); grow(); });
  ta.addEventListener("keydown", (e) => { if ((e.key === "Enter" && !e.shiftKey) || e.key === "Escape") { e.preventDefault(); ta.blur(); } });
  ta.addEventListener("blur", () => setTimeout(() => { if (!box.contains(document.activeElement)) ses.finish(); }, 0));
  box.querySelectorAll(".inTog button").forEach((btn) => btn.addEventListener("mousedown", (e) => e.preventDefault()));  // keep focus in the textarea
  box.querySelectorAll(".inTog.verd button").forEach((btn) => btn.addEventListener("click", () => {
    box.querySelectorAll(".inTog.verd button").forEach((x) => x.classList.toggle("on", x === btn)); ses.setVerdict(btn.dataset.v);
  }));
}
function jumpSid(sid) {
  // deep link ?sid=r1.0124: scroll to that sentence (shows all rows if it is filtered out)
  const find = () => document.querySelector(`#doc .row[data-id="${sid}"]`);
  let el = find();
  if (!el && !RAW) { $("only").checked = false; render(); el = find(); }
  if (!el) return toast(`${sid} not found in this attempt`);
  el.scrollIntoView({ block: "center" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}
function jumpRef(ref) {
  const sid = Object.keys(refAt).find((k) => refAt[k].includes(ref));
  if (!sid) return toast(`${ref} not found in this attempt`);
  let el = document.querySelector(`.rows .row[data-id="${sid}"]`);
  if (!el) { $("only").checked = false; render(); el = document.querySelector(`.rows .row[data-id="${sid}"]`); }
  if (!el) return;
  el.scrollIntoView({ block: "center" });
  el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
}
// Each labeller's note on a span, shown inline just after the span's last sentence.
let ends = {}, cmpSpans = [], SIDE = false;
const SIDE_MIN = 860;
function spanNotes(id) {
  if (SIDE) return "";  // shown in the thread column instead
  const ns = ends[id] || [];
  return ns.map((x) => `<span class="lnote src-${x.src}" style="border-color:var(--c-${x.label})"><b>${esc(WHO(x.src))} · ${esc(LAB[x.label].short)}</b> ${esc(x.note)}</span>`).join("");
}
function sentHTML(s, cov, st) {
  if (s.kind === "code_block") return `<span class="row code_block${pinned(s.id) ? ` pinned${s.id === PIN.start ? " pin0" : ""}` : ""}" data-id="${s.id}"><span class="txt">${(st || []).map(pillHTML).join("")}${hlFenced(s.text)}</span></span>${spanNotes(s.id)}`;
  let style = "", cls = pinned(s.id) ? `row pinned${s.id === PIN.start ? " pin0" : ""}` : "row";
  if (cov) {
    // the reference's (Mark's) labels are solid; the other source's show striped where the reference has none
    const ca = cov.find((x) => x.src === "a"), cb = cov.find((x) => x.src === "b");
    if (ca) style += `background:var(--c-${ca.label});`;
    else if (cb) { cls += " only-one"; style += `--hl:var(--c-${cb.label});`; }
  }
  if (disAt(s.id).length) cls += " disrow";
  const tip = [s.id].concat((cov || []).map((x) => `${WHO(x.src)}: ${LAB[x.label].short} ${spanRange(x)}`)).join("\n");
  return `<span class="${cls}" data-id="${s.id}" title="${esc(tip)}" style="${style}">${refBadges(s.id)}${(st || []).map(pillHTML).join("")}${esc(s.text)}</span>${spanNotes(s.id)}${disComments(s.id)}`;
}

function renderPanel(a, spans, pos) {
  const text = Object.fromEntries(a.reasoning.map((s) => [s.id, s.text]));
  // agreements (only drawn when "disagreements only" is off): one entry per ref, i.e. overlapping agreed spans of a
  // label from both sources; spans that are part of a disagreement (EA basis / framing differs) are listed there
  const over = (x, y) => pos[x.start] <= pos[y.end] && pos[y.start] <= pos[x.end];
  const agreed = new Map();
  spans.filter((s) => s.status === "agree" && pos[s.start] != null && !disList.some((d) => d.attr && d.label === s.label && over(d, s))).forEach((s) => {
    const k = refOf[spanKey(s)] || spanKey(s), g = agreed.get(k);
    if (!g) return agreed.set(k, { label: s.label, start: s.start, end: s.end, ref: refOf[spanKey(s)] || "" });
    if (pos[s.start] < pos[g.start]) g.start = s.start;
    if (pos[s.end] > pos[g.end]) g.end = s.end;
  });
  const entries = disList.map((s, i) => ({ i, s, at: pos[s.start] })).concat([...agreed.values()].map((g) => ({ g, at: pos[g.start] })))
    .sort((x, y) => x.at - y.at || (x.g ? 1 : 0) - (y.g ? 1 : 0));
  $("disBox").innerHTML = entries.length ? entries.map(({ i, s, g }) => {
    if (g) return `<a class="agreed" data-sid="${g.start}"><span class="ref">${g.ref}</span><span class="pill" style="background:var(--c-${g.label});color:var(--fg);border:0">${LAB[g.label].short}</span> both marked · ${g.start}${g.end !== g.start ? "–" + g.end : ""}
      <span class="snip">${esc(text[g.start] || "")}</span></a>`;
    const nc = commentsFor(s).length;
    return `<a data-i="${i}"><span class="ref">${refOf[spanKey(s)] || ""}</span><span class="pill" style="background:var(--c-${s.label});color:var(--fg);border:0">${LAB[s.label].short}</span> ${s.attr ? `${s.basis_match === false ? "basis" : "framing"} differs` : s.dist == null ? `only ${WHO(s.src)}` : `starts differ (Δ ${s.dist > 0 ? "+" : ""}${s.dist})`} · ${s.start}${s.end !== s.start ? "–" + s.end : ""}${nc ? ` · <b>${nc} comment${nc > 1 ? "s" : ""}</b>` : ""}
      <span class="snip">${esc(text[s.start] || "")}</span></a>`;
  }).join("") : `<div class="muted" style="margin-top:8px">None for the selected labels.</div>`;
  $("disBox").querySelectorAll("a").forEach((el) => el.addEventListener("click", () => (el.dataset.sid ? jumpSid(el.dataset.sid) : jump(+el.dataset.i))));
  disIdx = -1;
  // comments whose disagreement no longer exists (a label changed, or the sources now agree)
  const live = new Set(disList.flatMap((s) => commentsFor(s).map((n) => n.id)));
  const gone = notes.filter((n) => n.src && n.key === a.key && n.a === A && n.b === B && !live.has(n.id));
  $("settledBox").innerHTML = gone.length ? `<h3>Comments on settled disagreements</h3>` + gone.map((n) =>
    `<div class="settled"><a data-sid="${esc(n.start)}">${esc(NAME(n.src === "a" ? A : B))} only · ${esc((LAB[n.label] || {}).short || n.label)} · ${esc(n.start)}${n.end !== n.start ? "–" + esc(n.end) : ""}</a>${noteHTML(n)}</div>`).join("") : "";
  $("settledBox").querySelectorAll("[data-note]").forEach((el) => el.addEventListener("click", () => {
    const n = notes.find((x) => x.id === el.dataset.note); if (n) { jumpSid(n.start); openComment(n, n.end, n.id); }
  }));
  $("settledBox").querySelectorAll("a[data-sid]").forEach((el) => el.addEventListener("click", () => jumpSid(el.dataset.sid)));
}

function jump(i, flash = true) {
  const s = disList[i];
  if (!s) return;
  disIdx = i;
  const el = document.querySelector(`.rows .row[data-id="${s.start}"]`);
  if (!el) { $("only").checked = false; render(); return jump(i, flash); }
  el.scrollIntoView({ block: "center" });
  if (flash) { el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash"); }
}
// A freshly shown attempt opens where selecting its first disagreement would put it (the top if it has none).
function toFirst() { $("doc").scrollTop = 0; jump(0, false); }
function next(d) {
  if (disList.length && disIdx + d >= 0 && disIdx + d < disList.length) return jump(disIdx + d);
  for (let k = 1; k <= attempts.length; k++) {
    const i = (cur + d * k + attempts.length * k) % attempts.length;
    const r = cmp.attempts[attempts[i].key];
    if (r.in_a && r.in_b && disagreeCount(attempts[i].key)) {
      cur = i; render(); $("doc").scrollTop = 0;
      return jump(d > 0 ? 0 : disList.length - 1);
    }
  }
  toast("no other disagreements");
}

// ---------- drawers (shared with the label page: drawer.js) ----------
// Problem or Codebook replaces the Show panel, as on the label page; closing brings it back.
const drawer = makeDrawer({
  item: () => attempts[cur] && attempts[cur].item, hlLines,
  onShow: () => setPanel(true, false),
  onHide: () => { if (!lsGet("panelHidden", false)) setPanel(false, false); },
});
// "Labels" shows or hides the side panel (remembered), as on the labelling page; it replaces Problem or Codebook.
function setPanel(hidden, remember = true) {
  if (!hidden && drawer.kind) drawer.close();
  document.body.classList.toggle("panelhidden", hidden); $("sheetBtn").classList.toggle("on", !hidden);
  if (remember) lsSet("panelHidden", hidden);
}
$("sheetBtn").addEventListener("click", () => setPanel(!document.body.classList.contains("panelhidden")));
setPanel(lsGet("panelHidden", false), false);

// ---------- wiring ----------
$("toggles").innerHTML = Object.entries(LAB).map(([k, v]) =>
  `<label><input type="checkbox" data-l="${k}" ${enabled.has(k) ? "checked" : ""}><i class="sw" style="background:var(--c-${k})"></i>${v.short}</label>`).join("");
$("toggles").querySelectorAll("input").forEach((el) => el.addEventListener("change", () => {
  el.checked ? enabled.add(el.dataset.l) : enabled.delete(el.dataset.l);
  render();
}));
$("only").addEventListener("change", render);
$("disOnly").addEventListener("change", () => { const y = $("doc").scrollTop; render(); $("doc").scrollTop = y; });
$("itemSel").addEventListener("change", (e) => { cur = +e.target.value; if (RAW) { renderRaw(); $("doc").scrollTop = 0; } else { render(); toFirst(); } });
$("setSel").addEventListener("change", (e) => { SET = e.target.value; loadSet(); });
$("vSum").addEventListener("click", () => setView("summary"));
$("vDiff").addEventListener("click", () => setView("diff"));
$("doc").addEventListener("click", (e) => {
  const th = e.target.closest(".thread");
  if (th) {
    const g = threadList[+th.dataset.t], first = attempts[cur].reasoning[g.lo].id;
    if (e.target.closest(".te.edit")) return;
    const mine = e.target.closest(".te.mine");
    if (g.dis && mine) return editInCard(+th.dataset.t, mine.dataset.note);
    if (g.dis && e.target.closest(".te.add")) return editInCard(+th.dataset.t);
    return jumpSid(first);
  }
  // click a comment, or a highlighted disagreement (like a label on the labelling page), to comment on it
  const cm = e.target.closest(".lnote.cmt[data-note]");
  if (cm) {
    const n = notes.find((x) => x.id === cm.dataset.note), d = n && (disList.find((x) => sameAnchor(n, x)) || n);
    return d && openComment(d, d.end, isMine(n) ? n.id : null);
  }
  if (e.target.closest("button, a, .lnote")) return;
  const row = e.target.closest(".rows .row[data-id]");
  if (!row || (!e.target.closest(".ref") && window.getSelection().toString().trim())) return;  // a drag-select is not a click
  const ds = disAt(row.dataset.id);
  if (!ds.length) return;
  const ti = SIDE ? threadList.findIndex((g) => g.dis === ds[0]) : -1;
  if (ti >= 0) editInCard(ti); else openComment(ds[0], row.dataset.id);  // in the passage's card, else under the clicked sentence
});
document.addEventListener("keydown", (e) => {
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === "Escape" && drawer.kind) return drawer.close();
  if (e.key === "n" && VIEW === "diff") return next(1);
  if (e.key === "N" && VIEW === "diff") return next(-1);
  if (e.key === "p") return drawer.open("problem");
  if (e.key === "?" || (e.code === "Slash" && e.shiftKey)) return drawer.open("codebook");
});

(async function boot() {
  const sets = await getJSON("/api/sets").catch(() => null);
  const list = sets || (SET ? [SET] : []);
  if (!SET) SET = list[0];
  $("setSel").innerHTML = list.map((s) => `<option ${s === SET ? "selected" : ""}>${esc(s)}</option>`).join("");
  if (!SET) { $("doc").innerHTML = `<div class="empty">Add ?set=&lt;name&gt; to the URL.</div>`; return; }
  await loadSet();
})();
