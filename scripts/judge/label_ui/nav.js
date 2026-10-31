// Shared site nav: a left sidebar (Home · Label · Compare · Codebook · Judge prompts, plus the theme); on phones it is hidden behind a ☰ button.
// "Label" and "Compare" point at the last set/labeller used on this browser (label.js records it).
"use strict";
(function () {
  if (document.getElementById("sidenav")) return; // a generated report may already load this script itself
  const here = location.pathname;
  let last = {};
  try { last = JSON.parse(localStorage.getItem("earh:last") || "{}"); } catch {}
  const q = (o) => new URLSearchParams(o).toString();
  const label = last.set ? `/?${q({ set: last.set, labeler: last.labeler || "mark" })}` : "/home#sets";
  const diff = last.set ? `/diff?${q({ set: last.set })}` : "/home#sets";
  const cur = here === "/home" || here.startsWith("/report/") ? "Home" : here === "/" ? "Label" : here.startsWith("/diff") ? "Compare" : here === "/codebook" ? "Codebook" : here === "/prompts" ? "Judge prompts" : "";
  const items = [["Home", "/home"], ["Label", label], ["Compare", diff], ["Codebook", "/codebook"], ["Judge prompts", "/prompts"]];
  const old = document.getElementById("topnav");
  if (old) old.remove();
  // theme: one choice for the whole site
  const THEMES = ["auto", "light", "sepia", "dark"];
  let theme = "auto";
  try { theme = localStorage.getItem("earh:theme") || "auto"; } catch {}
  document.documentElement.dataset.theme = theme;
  window.earhCycleTheme = () => {
    theme = THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length];
    try { localStorage.setItem("earh:theme", theme); } catch {}
    document.documentElement.dataset.theme = theme;
    themeBtn.textContent = "Theme: " + theme;
    document.dispatchEvent(new Event("earh-theme"));
  };
  const side = document.createElement("aside");
  side.id = "sidenav";
  side.innerHTML = '<div class="brand">Eval awareness</div>' +
    items.map(([n, h]) => `<a href="${h}"${n === cur ? ' class="cur" aria-current="page"' : ""}>${n}</a>`).join("");
  const themeBtn = document.createElement("button");
  themeBtn.id = "themeBtn";
  themeBtn.type = "button";
  themeBtn.textContent = "Theme: " + theme;
  themeBtn.onclick = window.earhCycleTheme;
  side.append(themeBtn);
  const btn = document.createElement("button");
  btn.id = "navtoggle";
  btn.type = "button";
  btn.setAttribute("aria-label", "Menu");
  btn.textContent = "☰";
  const shade = document.createElement("div");
  shade.id = "navshade";
  const set = (open) => document.body.classList.toggle("navopen", open);
  btn.onclick = () => set(!document.body.classList.contains("navopen"));
  shade.onclick = () => set(false);
  side.addEventListener("click", (e) => { if (e.target.closest("a")) set(false); });
  document.body.classList.add("hasnav");
  document.body.append(side, shade);
  // reports have no top bar of their own: give them the same one, carrying their title
  const h1 = !document.querySelector("body > header") && document.querySelector(".wrap h1, .wrap > header h1");
  if (h1) {
    const bar = document.createElement("header");
    bar.append(h1);
    document.body.prepend(bar);
  }
  const header = document.querySelector("body > header");
  if (header) header.prepend(btn); else { btn.classList.add("float"); document.body.append(btn); }
})();
