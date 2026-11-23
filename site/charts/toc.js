// Contents nav shared by both pages: built from the article's h2[id]s. On wide screens it sits in the left
// margin beside the summary and follows the reader; on narrow screens it is a floating button with a dropdown.
// The current section is highlighted (and named on the button) as you scroll.

const nav = document.querySelector("nav.toc");
const heads = [...document.querySelectorAll("d-article h2[id]")];
const list = nav.querySelector(".toc-list");
const current = nav.querySelector(".toc-current");
const btn = nav.querySelector(".toc-btn");
const anchor = document.querySelector(nav.dataset.anchor ?? "d-article");

const links = heads.map((hd) => {
  const a = document.createElement("a");
  a.href = `#${hd.id}`;
  a.textContent = hd.textContent;
  a.addEventListener("click", () => nav.classList.remove("open"));
  const li = document.createElement("li");
  li.append(a);
  list.append(li);
  return a;
});

btn.addEventListener("click", () => nav.classList.toggle("open"));
document.addEventListener("click", (e) => !nav.contains(e.target) && nav.classList.remove("open"));

/** Highlight the last heading above the top third of the viewport; keep the wide nav level with the article top. */
function update() {
  let i = -1;
  heads.forEach((hd, j) => hd.getBoundingClientRect().top < innerHeight / 3 && (i = j));
  links.forEach((a, j) => a.classList.toggle("active", j === i));
  current.textContent = i >= 0 ? heads[i].textContent.replace(/^(\d+)\s+/, "§ $1 ") : "Contents";
  nav.style.setProperty("--toc-top", `${Math.max(24, anchor.getBoundingClientRect().top + 8)}px`);
  // collapse to the button while a figure wider than the text column passes beside the list
  if (!nav.classList.contains("compact")) full = nav.getBoundingClientRect();
  const hit = [...document.querySelectorAll("d-article figure")].some((f) => {
    const r = f.getBoundingClientRect();
    return r.left < full.right && r.top < full.bottom && r.bottom > full.top;
  });
  nav.classList.toggle("compact", hit);
}
let full = nav.getBoundingClientRect();
addEventListener("scroll", update, { passive: true });
addEventListener("resize", update);
update();
