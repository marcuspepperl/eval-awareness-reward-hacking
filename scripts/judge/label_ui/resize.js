// Drag-to-resize for the right-hand columns (#drawer: Problem/Codebook, #panel: Labels/Show) on the label and compare pages.
// A thin gutter sits on each column's left edge; drag it to resize, double-click to reset. Widths are kept in this browser
// (localStorage, shared by both pages and all sets) and only apply on wide screens.
(function () {
  const MIN = 220, DOC_MIN = 360;  // narrowest column, and the room always left for the transcript
  const key = (id) => `earh:width:${id}`;
  const load = (id) => { try { return Number(localStorage.getItem(key(id))) || 0; } catch { return 0; } };
  const save = (id, w) => { try { w ? localStorage.setItem(key(id), String(Math.round(w))) : localStorage.removeItem(key(id)); } catch {} };
  const wide = () => window.matchMedia("(min-width: 768px)").matches;
  const cols = ["drawer", "panel"].map((id) => document.getElementById(id)).filter(Boolean);
  // Widest a column may be: whatever leaves DOC_MIN for the transcript beside the other visible column.
  const maxFor = (el) => {
    const others = cols.filter((c) => c !== el && c.offsetWidth).reduce((s, c) => s + c.offsetWidth, 0);
    return Math.max(MIN, (el.parentElement.clientWidth || window.innerWidth) - DOC_MIN - others);
  };
  const apply = (el, w) => { el.style.flexBasis = w ? `${Math.min(Math.max(w, MIN), maxFor(el))}px` : ""; };
  for (const el of cols) {
    const g = document.createElement("div");
    g.className = "gutter";
    g.title = "Drag to resize · double-click to reset";
    el.before(g);
    apply(el, load(el.id));
    g.addEventListener("pointerdown", (e) => {
      if (!wide() || e.button !== 0) return;
      e.preventDefault();
      g.setPointerCapture(e.pointerId);
      const x0 = e.clientX, w0 = el.getBoundingClientRect().width;
      document.body.classList.add("resizing");
      const move = (ev) => apply(el, w0 - (ev.clientX - x0));
      const up = () => {
        g.removeEventListener("pointermove", move);
        g.removeEventListener("pointerup", up);
        g.removeEventListener("pointercancel", up);
        document.body.classList.remove("resizing");
        save(el.id, parseFloat(el.style.flexBasis) || 0);
      };
      g.addEventListener("pointermove", move);
      g.addEventListener("pointerup", up);
      g.addEventListener("pointercancel", up);
    });
    g.addEventListener("dblclick", () => { save(el.id, 0); apply(el, 0); });
  }
  // Re-clamp saved widths when the window changes size or a column opens or closes.
  const reclamp = () => cols.forEach((el) => apply(el, load(el.id)));
  window.addEventListener("resize", reclamp);
  const mo = new MutationObserver(reclamp);
  cols.forEach((el) => mo.observe(el, { attributes: true, attributeFilter: ["class"] }));
  mo.observe(document.body, { attributes: true, attributeFilter: ["class"] });
})();
