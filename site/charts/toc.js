// Contents for both pages, built from the article's h2[id]s ("1 Summary" -> number + title).
// Wide screens: a static block in the left column of the article grid, beside the first section (d-contents).
// Once it scrolls out of view (or on narrow screens, where it is hidden), a floating button names the
// current section and opens the same list.

const article = document.querySelector("d-article");
const heads = [...article.querySelectorAll("h2[id]")];
const split = (hd) => {
  const m = hd.textContent.trim().match(/^(\S+)\s+(.*)$/);
  return m && /^[\dA-Z.]+$/.test(m[1]) ? { num: m[1], title: m[2] } : { num: "", title: hd.textContent.trim() };
};
const items = heads.map((hd) => ({ hd, ...split(hd) }));

// Section numbers in grey, as a separate span (headings keep their text for anchors and search).
for (const { hd, num, title } of items) {
  if (!num) continue;
  hd.innerHTML = `<span class="secnum">${num}</span>${title}`;
}

/** An <ol> of section links; `onPick` runs after a click (closes the dropdown). */
function list(onPick) {
  const ol = document.createElement("ol");
  for (const { hd, num, title } of items) {
    const a = document.createElement("a");
    a.href = `#${hd.id}`;
    a.innerHTML = `<span class="toc-num">${num}</span><span>${title}</span>`;
    if (onPick) a.addEventListener("click", onPick);
    const li = document.createElement("li");
    li.append(a);
    ol.append(li);
  }
  return ol;
}

// Inline block: before the first h2, spanning the rows up to the first figure wider than the text column.
const inline = document.createElement("d-contents");
inline.innerHTML = "<nav><h3>Contents</h3></nav>";
inline.firstChild.append(list());
heads[0].before(inline);
let span = 0;
for (let el = inline.nextElementSibling; el && span < 30; el = el.nextElementSibling, span++) {
  if ([...el.classList].some((c) => /^l-(page|screen|gutter|middle)/.test(c))) break;
}
inline.style.gridRowEnd = `span ${Math.max(span, 1)}`;

// Floating button + dropdown.
const float = document.createElement("div");
float.className = "toc-float";
float.innerHTML = '<button type="button" class="toc-float-btn"><span class="toc-icon">☰</span><span class="toc-current">Contents</span></button>';
const menu = document.createElement("div");
menu.className = "toc-float-menu";
menu.innerHTML = "<h3>Contents</h3>";
menu.append(list(() => float.classList.remove("open")));
float.append(menu);
document.body.append(float);
float.querySelector("button").addEventListener("click", () => float.classList.toggle("open"));
document.addEventListener("click", (e) => !float.contains(e.target) && float.classList.remove("open"));

const current = float.querySelector(".toc-current");
const links = [...inline.querySelectorAll("a"), ...menu.querySelectorAll("a")];

/** Show the button once the inline block is out of view; mark the section under the top third. */
function update() {
  const r = inline.getBoundingClientRect();
  const visible = r.height > 0 && r.bottom > 0;
  float.classList.toggle("shown", !visible);
  if (visible) float.classList.remove("open");
  let i = -1;
  heads.forEach((hd, j) => hd.getBoundingClientRect().top < innerHeight / 3 && (i = j));
  const id = i >= 0 ? heads[i].id : null;
  for (const a of links) a.classList.toggle("active", a.hash === `#${id}`);
  current.textContent = i >= 0 ? `${items[i].num ? `§ ${items[i].num} ` : ""}${items[i].title}` : "Contents";
}
addEventListener("scroll", update, { passive: true });
addEventListener("resize", update);
update();
