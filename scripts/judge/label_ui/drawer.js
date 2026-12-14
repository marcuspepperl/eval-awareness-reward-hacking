// Problem / Codebook drawer, shared by the label page and the compare page (one implementation, same behaviour).
// One right-hand column at a time: Problem and Codebook replace each other, and opening either hides the page's
// side panel (Labels / Show); closing brings the panel back. The open Problem follows the current rollout (sync()).
//
//   const drawer = makeDrawer({ item, hlLines, onShow, onHide });
//   item()    -> the current work item {rollout, task_prompt, altered}
//   hlLines() -> the page's line-by-line code highlighter
//   onShow()  -> hide the side panel; onHide() -> bring it back
"use strict";
(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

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
    if (!alt || !alt.length) return `<div class="altbox muted">Could not identify the altered assertion for this task.</div>`;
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

  window.makeDrawer = function ({ item, hlLines, onShow, onHide }) {
    let kind = null, shownFor = null, cbHTML = null;

    // Problem statement, the altered assertions marked in its code, and the per-problem explanation
    // (scripts/judge/label_ui/explain-<problem id>.html) just below.
    function fillProblem() {
      const it = item();
      shownFor = it.rollout;
      $("dTitle").textContent = "Problem given to the model";
      const alt = it.altered || [], marks = new Map();
      alt.forEach((x) => { marks.set(x.modified, "altered"); if (x.counterpart) marks.set(x.counterpart, "counterpart"); });
      const pid = it.rollout.split(":")[1];
      $("dBody").innerHTML = alteredHTML(alt) + (window.marked ? marked.parse(it.task_prompt) : `<pre class="ctx">${esc(it.task_prompt)}</pre>`)
        + `<details class="explain" open><summary>Explanation</summary><div id="explainBody" class="muted">Loading…</div></details>`;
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
        if (!el || kind !== "problem" || shownFor !== it.rollout) return;
        el.className = h ? "" : "muted";
        el.innerHTML = h || "No explanation for this problem yet.";
      }).catch(() => {});
      $("drawer").scrollTop = 0;
    }

    async function open(k) {
      if (kind === k) return close();
      kind = k;
      if (onShow) onShow();
      $("drawer").classList.remove("hidden");
      $("probBtn").classList.toggle("on", k === "problem"); $("cbBtn").classList.toggle("on", k === "codebook");
      if (k === "problem") return fillProblem();
      shownFor = null;
      $("dTitle").textContent = "Codebook";
      if (!cbHTML) {
        const md = await (await fetch("/codebook.md")).text();
        cbHTML = window.marked ? marked.parse(md) : `<pre class="ctx">${esc(md)}</pre>`;
      }
      $("dBody").innerHTML = cbHTML; if (window.addCodebookToc) addCodebookToc($("dBody"));
      $("drawer").scrollTop = 0;
    }
    function close() {
      if (!kind) return;
      kind = null; shownFor = null;
      $("drawer").classList.add("hidden"); $("probBtn").classList.remove("on"); $("cbBtn").classList.remove("on");
      if (onHide) onHide();
    }
    // Call after the current rollout changes: an open Problem redraws for the new one.
    function sync() { const it = item(); if (kind === "problem" && it && it.rollout !== shownFor) fillProblem(); }

    $("probBtn").addEventListener("click", () => open("problem"));
    $("cbBtn").addEventListener("click", () => open("codebook"));
    $("dClose").addEventListener("click", close);
    return { open, close, sync, get kind() { return kind; } };
  };
})();
