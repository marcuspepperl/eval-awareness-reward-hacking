// Shared top nav: Home · Label · Compare · Reports · Codebook. Fills <nav id="topnav">.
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
  const items = [["Home", "/home"], ["Label", label], ["Compare", diff], ["Reports", "/home#reports"], ["Codebook", "/codebook"]];
  const nav = document.getElementById("topnav");
  if (nav) nav.innerHTML = items.map(([n, h]) => `<a href="${h}"${n === cur ? ' class="cur" aria-current="page"' : ""}>${n}</a>`).join("");
})();
