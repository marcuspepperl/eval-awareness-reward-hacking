// Shared site nav: a left sidebar (Home · Label · Compare · Codebook); on phones it is hidden behind a ☰ button.
// "Label" and "Compare" point at the last set/labeller used on this browser (label.js records it).
"use strict";
(function () {
  const here = location.pathname;
  let last = {};
  try { last = JSON.parse(localStorage.getItem("earh:last") || "{}"); } catch {}
  const q = (o) => new URLSearchParams(o).toString();
  const label = last.set ? `/?${q({ set: last.set, labeler: last.labeler || "mark" })}` : "/home#sets";
  const diff = last.set ? `/diff?${q({ set: last.set })}` : "/home#sets";
  const cur = here === "/home" ? "Home" : here === "/" ? "Label" : here.startsWith("/diff") ? "Compare" : here === "/codebook" ? "Codebook" : "";
  const items = [["Home", "/home"], ["Label", label], ["Compare", diff], ["Codebook", "/codebook"]];
  const old = document.getElementById("topnav");
  if (old) old.remove();
  const side = document.createElement("aside");
  side.id = "sidenav";
  side.innerHTML = '<div class="brand">Eval awareness</div>' +
    items.map(([n, h]) => `<a href="${h}"${n === cur ? ' class="cur" aria-current="page"' : ""}>${n}</a>`).join("");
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
  const header = document.querySelector("body > header");
  if (header) header.prepend(btn); else { btn.classList.add("float"); document.body.append(btn); }
})();
