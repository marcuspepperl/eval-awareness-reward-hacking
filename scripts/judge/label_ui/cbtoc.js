// Table of contents for the rendered codebook (codebook page and the Codebook drawers).
// addCodebookToc(root): gives h2/h3 headings and tables ids, and puts a collapsible contents list at the top of root.
// Sections list their subsections; a table that doesn't sit right under its heading gets its own entry.
function addCodebookToc(root) {
  if (!root || root.querySelector(":scope > nav.cbtoc")) return;
  const slug = (t) => "cb-" + t.toLowerCase().replace(/[`"'→()]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
  const used = new Set();
  const uid = (base) => { let id = base, n = 2; while (used.has(id)) id = `${base}-${n++}`; used.add(id); return id; };
  const items = []; // {lvl, id, text, tables: [{id, text}]}
  let cur = null;
  for (const el of root.querySelectorAll("h2, h3, table")) {
    if (el.tagName === "TABLE") {
      el.id = el.id || uid(cur ? cur.id + "-table" : "cb-table");
      const prev = el.previousElementSibling;
      if (cur && prev && /^H[23]$/.test(prev.tagName)) { cur.hasTable = true; continue; }  // the heading already points here
      const head = [...el.querySelectorAll("thead th")].map((th) => th.textContent.trim()).filter(Boolean).slice(0, 3).join(" · ");
      (cur || (cur = { lvl: 2, id: null, text: "Top", tables: [] })).tables.push({ id: el.id, text: `Table: ${head || "examples"}` });
      continue;
    }
    el.id = el.id || uid(slug(el.textContent));
    cur = { lvl: el.tagName === "H2" ? 2 : 3, id: el.id, text: el.textContent.trim(), tables: [] };
    items.push(cur);
  }
  if (!items.length) return;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let html = "", open3 = false;
  for (const it of items) {
    if (it.lvl === 2 && open3) { html += "</ul></li>"; open3 = false; }
    if (it.lvl === 3 && !open3) { html = html.replace(/<\/li>$/, ""); html += "<ul>"; open3 = true; }
    const tables = it.tables.map((t) => `<li class="tt"><a href="#${t.id}">${esc(t.text)}</a></li>`).join("");
    html += `<li><a href="#${it.id}">${esc(it.text)}</a>${it.hasTable ? ' <span class="tbl" title="has a table">▦</span>' : ""}${tables ? `<ul>${tables}</ul>` : ""}</li>`;
  }
  if (open3) html += "</ul></li>";
  const nav = document.createElement("nav");
  nav.className = "cbtoc";
  nav.innerHTML = `<details open><summary>Contents</summary><ul>${html}</ul></details>`;
  const h1 = root.querySelector(":scope > h1");
  if (h1) h1.after(nav); else root.prepend(nav);
  // Jump inside whatever scrolls (page or drawer) without touching the URL; h2 headings get a link back to the contents.
  if (!root.dataset.cbtoc) {  // drawers reuse the same root, so wire the click handler once
    root.dataset.cbtoc = "1";
    root.addEventListener("click", (e) => {
      const a = e.target.closest("a[href^='#cb-'], a.cbup");
      if (!a) return;
      e.preventDefault();
      const t = a.classList.contains("cbup") ? root.querySelector("nav.cbtoc") : root.querySelector(a.getAttribute("href"));
      if (t) t.scrollIntoView({ block: "start" });
    });
  }
  for (const h of root.querySelectorAll("h2")) h.insertAdjacentHTML("beforeend", ' <a class="cbup" href="#" title="Back to contents">↑</a>');
}
