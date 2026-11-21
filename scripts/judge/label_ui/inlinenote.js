// Inline note box, shared by the label page (a label's note) and the compare page (a comment on a disagreement).
// It sits just under a sentence of the transcript and follows it as the transcript scrolls. Typing saves as you go
// (onInput); Enter, Esc or clicking elsewhere closes it (Shift+Enter for a new line). On touch screens it is docked
// to the bottom of the visible area (above the keyboard) with a Done button.
//
//   InlineNote.open({ anchor, color, title, text, placeholder, hint, toggle, onInput, onClose })
//     anchor: sentence id the box sits under; color: CSS colour of the swatch; title: header text;
//     toggle: optional {options: [..], value, onChange} shown as a small switch under the text box (e.g. confident / hazy).
//   InlineNote.close(silent)  closes it (silent: without calling onClose, e.g. when the transcript is rebuilt)
//   InlineNote.place()        re-positions it (call on scroll / resize)
"use strict";
window.InlineNote = (function () {
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let cur = null;

  function fit(el) {
    const cs = getComputedStyle(el), line = parseFloat(cs.lineHeight) || 16;
    const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom) + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth);
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight + parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth), line * 3 + pad) + "px";
  }

  function open({ anchor, color, title, text = "", placeholder = "note (optional)", hint = "note · Enter to close · Shift+Enter new line", toggle, onInput, onClose }) {
    close();
    const touch = document.body.classList.contains("touchui");
    const box = document.createElement("div");
    box.id = "inlineNote";
    box.classList.toggle("dock", touch);
    const sw = toggle ? `<span class="inTog">${toggle.options.map((o) => `<button type="button" data-v="${esc(o)}" class="${o === toggle.value ? "on" : ""}">${esc(o)}</button>`).join("")}</span>` : "";
    box.innerHTML = `<div class="inHd"><i class="sw" style="background:${color}"></i><b>${esc(title)}</b>${touch
      ? `<button class="inDone">Done</button>` : `<span class="muted">${esc(hint)}</span>`}</div>
      <textarea class="note" rows="1" placeholder="${esc(placeholder)}">${esc(text)}</textarea>${sw ? `<div class="inTogRow">${sw}</div>` : ""}`;
    document.body.appendChild(box);
    const ta = box.querySelector("textarea");
    cur = { box, anchor, onClose };
    fit(ta); place();
    ta.focus({ preventScroll: true }); ta.setSelectionRange(ta.value.length, ta.value.length);
    ta.addEventListener("input", () => { fit(ta); if (onInput) onInput(ta.value); place(); });
    ta.addEventListener("keydown", (e) => { if ((e.key === "Enter" && !e.shiftKey) || e.key === "Escape") { e.preventDefault(); ta.blur(); } });
    // close when focus leaves the box (the header switch keeps focus in the textarea)
    ta.addEventListener("blur", () => setTimeout(() => { if (cur && cur.box === box) close(); }, 0));
    box.querySelectorAll(".inTog button").forEach((b) => {
      b.addEventListener("mousedown", (e) => e.preventDefault());
      b.addEventListener("click", () => {
        box.querySelectorAll(".inTog button").forEach((x) => x.classList.toggle("on", x === b));
        toggle.onChange(b.dataset.v);
      });
    });
    // Done: cancel the tap's synthetic mouse events so focus (and the box) stays until we blur it ourselves.
    const done = box.querySelector(".inDone");
    done?.addEventListener("touchend", (e) => { e.preventDefault(); ta.blur(); });
    done?.addEventListener("click", () => ta.blur());
  }

  function close(silent = false) {
    if (!cur) return;
    const { box, onClose } = cur;
    box.remove(); cur = null;
    if (!silent && onClose) onClose();
  }

  // Desktop: pinned under the anchor sentence; hidden when that sentence is off screen. Touch: docked to the bottom
  // of the visual viewport, so it sits just above the on-screen keyboard.
  function place() {
    if (!cur) return;
    const b = cur.box;
    if (b.classList.contains("dock")) {
      const vv = window.visualViewport, bottom = vv ? vv.offsetTop + vv.height : innerHeight;
      return Object.assign(b.style, { visibility: "visible", left: "8px", right: "8px", top: `${bottom - b.offsetHeight - 8}px` });
    }
    const row = document.querySelector(`.rows .row[data-id="${cur.anchor}"]`), doc = document.getElementById("doc").getBoundingClientRect();
    const r = row && [...row.getClientRects()].pop();
    if (!r || r.bottom < doc.top || r.bottom > doc.bottom - 40) return (b.style.visibility = "hidden");
    const w = Math.min(440, doc.width - 24);
    Object.assign(b.style, { visibility: "visible", top: `${r.bottom + 6}px`, width: `${w}px`,
      left: `${Math.max(doc.left + 12, Math.min(r.left, doc.right - w - 12))}px` });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("doc")?.addEventListener("scroll", place, { passive: true });
  });
  window.addEventListener("resize", place);
  window.visualViewport?.addEventListener("resize", place);
  window.visualViewport?.addEventListener("scroll", place);
  return { open, close, place, get isOpen() { return !!cur; } };
})();
