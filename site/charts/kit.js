// Chart kit for the writeup: panel figures built from plain HTML + SVG (tinted panel, white cards,
// no gridlines, a solid baseline, direct labels). Every chart takes its numbers as arguments; it holds no data.

/** Create an element: h("div", {class: "x", style: "..."}, child, "text", ...). Null children are skipped. */
export function h(tag, attrs = {}, ...kids) {
  const ns = ["svg", "polyline", "polygon", "line", "path", "circle"].includes(tag);
  const el = ns ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v);
  }
  for (const k of kids.flat()) if (k != null && k !== false) el.append(k);
  return el;
}

const pct = (x, lo, hi) => `${(100 * (x - lo)) / (hi - lo)}%`;
export const fmtPct = (x) => `${Math.round(100 * x)}%`;

// One shared tooltip, positioned at the pointer and kept inside the viewport.
let tipEl;
function tip(evt, html) {
  tipEl ??= document.body.appendChild(h("div", { class: "viz-tip", role: "tooltip" }));
  tipEl.innerHTML = html;
  tipEl.hidden = false;
  const r = tipEl.getBoundingClientRect();
  let x = evt.clientX + 14;
  let y = evt.clientY + 14;
  if (x + r.width > innerWidth - 8) x = evt.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = evt.clientY - r.height - 14;
  tipEl.style.left = `${x}px`;
  tipEl.style.top = `${y}px`;
}
const untip = () => tipEl && (tipEl.hidden = true);

/** Legend row: a rounded square swatch per series. */
export function legend(series, cls = "") {
  return h(
    "div",
    { class: `viz-legend ${cls}` },
    series.map((s) =>
      h(
        "span",
        { class: "viz-key" },
        h("i", { class: "viz-swatch", style: `background:${s.color}` }),
        h("span", { style: s.emph ? `color:${s.ink};font-weight:600` : null }, s.label)
      )
    )
  );
}

/**
 * The tinted figure panel: serif title (optional grey note), legend top-right or below the title, then content.
 * @param title, note: heading text; legendSeries: series for the legend; legendBelow: put it under the title.
 */
export function panel({ title, note, legendSeries, legendBelow = false, children }) {
  return h(
    "div",
    { class: "viz-panel" },
    h(
      "div",
      { class: `viz-head${legendBelow ? " below" : ""}` },
      h("div", { class: "viz-title" }, title, note ? h("span", { class: "viz-note" }, ` ${note}`) : null),
      legendSeries ? legend(legendSeries) : null
    ),
    children
  );
}

/** A white card inside a panel: bold title, optional direction hint and headline value on the right. */
export function card({ title, hint, value, valueInk, cls = "", children }) {
  return h(
    "div",
    { class: `viz-card ${cls}` },
    h(
      "div",
      { class: "viz-card-head" },
      h("div", { class: "viz-card-title" }, title),
      hint ? h("div", { class: "viz-hint" }, hint) : null,
      value != null ? h("div", { class: "viz-card-value", style: `color:${valueInk}` }, value) : null
    ),
    children
  );
}

/** Y axis: rotated label and tick values positioned on the same scale as the plot. */
function yAxis(label, ticks, [lo, hi], fmt, height) {
  return [
    label ? h("div", { class: "viz-ylabel", style: `height:${height}px` }, label) : null,
    h(
      "div",
      { class: "viz-yticks", style: `height:${height}px` },
      ticks.map((t) => h("span", { style: `bottom:${pct(t, lo, hi)}` }, fmt(t)))
    ),
  ];
}

/**
 * Grouped vertical bars with optional 95% CI whiskers and a value label above each bar.
 * @param series: [{key, label, color, ink}] in legend order.
 * @param groups: [{label, values: {seriesKey: {v, lo?, hi?, n?}}}].
 * @param y: {domain: [lo, hi], ticks, label, fmt}.
 * @param dividers: thin rule between groups. height: plot height in px.
 */
export function bars({ series, groups, y, dividers = false, height = 180 }) {
  const fmt = y.fmt ?? fmtPct;
  const [lo, hi] = y.domain;
  const plot = h(
    "div",
    { class: `viz-plot${dividers ? " dividers" : ""}`, style: `height:${height}px` },
    groups.map((g) =>
      h(
        "div",
        { class: "viz-group" },
        series
          .filter((s) => g.values[s.key])
          .map((s) => {
            const d = g.values[s.key];
            const top = d.hi ?? d.v;
            const ci = d.lo != null ? ` <span class="muted">(95% CI ${fmt(d.lo)}–${fmt(d.hi)})</span>` : "";
            const n = d.n != null ? `<br><span class="muted">n = ${d.n}</span>` : "";
            return h(
              "div",
              {
                class: "viz-slot",
                onmousemove: (e) => tip(e, `<b>${s.label}</b><br>${g.label}: ${fmt(d.v)}${ci}${n}`),
                onmouseleave: untip,
              },
              h("div", { class: "viz-bar", style: `height:${pct(d.v, lo, hi)};background:${s.color}` }),
              d.lo != null
                ? h("div", {
                    class: "viz-err",
                    style: `bottom:${pct(d.lo, lo, hi)};height:${pct(d.hi - d.lo + lo, lo, hi)}`,
                  })
                : null,
              h("div", { class: "viz-val", style: `bottom:calc(${pct(top, lo, hi)} + 5px);color:${s.ink}` }, fmt(d.v))
            );
          })
      )
    )
  );
  return h(
    "div",
    { class: "viz-bars" },
    yAxis(y.label, y.ticks, y.domain, fmt, height),
    h(
      "div",
      { class: "viz-main" },
      plot,
      h("div", { class: "viz-xcats" }, groups.map((g) => h("div", {}, g.label)))
    )
  );
}

/** Place end-of-line labels at their series' last value, pushed apart to at least `gap` px. */
function spread(items, height, gap = 17) {
  items.sort((a, b) => a.top - b.top);
  for (let i = 1; i < items.length; i++) items[i].top = Math.max(items[i].top, items[i - 1].top + gap);
  const over = items.at(-1).top - (height - 6);
  if (over > 0) for (const it of items) it.top -= over;
  for (let i = items.length - 2; i >= 0; i--) items[i].top = Math.min(items[i].top, items[i + 1].top - gap);
  return items;
}

/**
 * Multi-line chart: lines labelled at their right end (no legend box on wide screens), one faint midline,
 * optional CI bands and point markers, and a crosshair tooltip on hover.
 * @param series: [{key, label, color, ink, points: [[x, y], ...], band?: [[x, lo, hi], ...]}]. Shared x values.
 * @param x, y: {domain, ticks, label, fmt}. dots: draw markers at each point. height: plot height in px.
 */
export function lines({ series, x, y, dots = false, height = 260, labelWidth = 170 }) {
  const fy = y.fmt ?? fmtPct;
  const fx = x.fmt ?? String;
  const W = 1000;
  const sx = (v) => (W * (v - x.domain[0])) / (x.domain[1] - x.domain[0]);
  const sy = (v) => height - (height * (v - y.domain[0])) / (y.domain[1] - y.domain[0]);
  const svg = h(
    "svg",
    { viewBox: `0 0 ${W} ${height}`, preserveAspectRatio: "none", width: "100%", height },
    h("line", { x1: 0, x2: W, y1: height / 2, y2: height / 2, class: "viz-midline" }),
    series.map((s) =>
      s.band
        ? h("polygon", {
            points: [...s.band.map((b) => `${sx(b[0])},${sy(b[2])}`), ...s.band.slice().reverse().map((b) => `${sx(b[0])},${sy(b[1])}`)].join(" "),
            fill: s.color,
            "fill-opacity": 0.12,
          })
        : null
    ),
    series.map((s) =>
      h("polyline", {
        points: s.points.map(([a, b]) => `${sx(a)},${sy(b)}`).join(" "),
        stroke: s.color,
        class: "viz-line",
        "data-key": s.key,
      })
    )
  );
  const markers = dots
    ? series.flatMap((s) =>
        s.points.map(([a, b]) =>
          h("i", { class: "viz-dot", style: `left:${(100 * sx(a)) / W}%;top:${sy(b)}px;background:${s.color}` })
        )
      )
    : [];
  const cross = h("div", { class: "viz-cross", hidden: true });
  const xs = series[0].points.map((p) => p[0]);
  const plot = h(
    "div",
    {
      class: "viz-lplot",
      style: `height:${height}px`,
      onmousemove: (e) => {
        const r = e.currentTarget.getBoundingClientRect();
        const fx01 = (e.clientX - r.left) / r.width;
        const xv = x.domain[0] + fx01 * (x.domain[1] - x.domain[0]);
        const i = xs.reduce((bi, v, j) => (Math.abs(v - xv) < Math.abs(xs[bi] - xv) ? j : bi), 0);
        cross.hidden = false;
        cross.style.left = `${(100 * sx(xs[i])) / W}%`;
        const rows = series
          .map((s) => ({ s, v: s.points[i][1], b: s.band?.[i] }))
          .sort((a, b) => b.v - a.v)
          .map(
            ({ s, v, b }) =>
              `<div class="tip-row"><i style="background:${s.color}"></i>${s.label}<b>${fy(v)}</b>${b ? `<span class="muted"> ${fy(b[1])}–${fy(b[2])}</span>` : ""}</div>`
          );
        tip(e, `<div class="muted">${x.label} ${fx(xs[i])}</div>${rows.join("")}`);
      },
      onmouseleave: () => {
        cross.hidden = true;
        untip();
      },
    },
    svg,
    markers,
    cross
  );
  const ends = spread(
    series.map((s) => ({ s, top: sy(s.points.at(-1)[1]) - 7 })),
    height
  );
  return h(
    "div",
    { class: "viz-lines" },
    legend(series, "viz-legend-narrow"),
    h(
      "div",
      { class: "viz-lines-row" },
      yAxis(y.label, y.ticks, y.domain, fy, height),
      h(
        "div",
        { class: "viz-main" },
        plot,
        h(
          "div",
          { class: "viz-xticks" },
          x.ticks.map((t) => h("span", { style: `left:${(100 * sx(t)) / W}%` }, fx(t)))
        ),
        x.label ? h("div", { class: "viz-xlabel" }, x.label) : null
      ),
      h(
        "div",
        { class: "viz-endlabels", style: `height:${height}px;flex-basis:${labelWidth}px` },
        ends.map(({ s, top }) => h("span", { style: `top:${top}px;color:${s.ink}` }, s.label))
      )
    )
  );
}

/** Sparkline for a small-multiple card: one line on a baseline, no axes. */
export function spark({ points, color, height = 64, domain }) {
  const ys = points.map((p) => p[1]);
  const [lo, hi] = domain ?? [0, Math.max(...ys) * 1.1];
  const x0 = points[0][0];
  const x1 = points.at(-1)[0];
  const pts = points.map(([a, b]) => `${(300 * (a - x0)) / (x1 - x0)},${height - 2 - ((height - 4) * (b - lo)) / (hi - lo)}`);
  return h(
    "svg",
    { viewBox: `0 0 300 ${height}`, preserveAspectRatio: "none", width: "100%", height, class: "viz-spark" },
    h("polyline", { points: pts.join(" "), stroke: color, class: "viz-line" }),
    h("line", { x1: 0, x2: 300, y1: height - 0.5, y2: height - 0.5, class: "viz-baseline" })
  );
}

/** A quoted reasoning excerpt under a sparkline, tinted with the series colour. */
export function quote(html, color) {
  const el = h("blockquote", { class: "viz-quote", style: `--q:${color}` });
  el.innerHTML = html;
  return el;
}

/**
 * 100% stacked horizontal bars (a distribution per row), percentages printed inside wide-enough segments.
 * @param cats: [{key, label, color, ink}] in stacking order. rows: [{label, note?, parts: {catKey: count}}].
 */
export function stacks({ cats, rows, minLabel = 0.06 }) {
  return h(
    "div",
    { class: "viz-stacks" },
    rows.map((r) => {
      const total = cats.reduce((a, c) => a + (r.parts[c.key] ?? 0), 0);
      return h(
        "div",
        { class: "viz-srow" },
        h("div", { class: "viz-slabel" }, r.label, r.note ? h("span", { class: "viz-snote" }, r.note) : null),
        h(
          "div",
          { class: "viz-sbar" },
          cats
            .filter((c) => r.parts[c.key])
            .map((c) => {
              const share = r.parts[c.key] / total;
              return h(
                "div",
                {
                  class: "viz-seg",
                  style: `flex:${r.parts[c.key]};background:${c.color};color:${c.ink}`,
                  onmousemove: (e) => tip(e, `<b>${c.label}</b><br>${r.label}: ${fmtPct(share)} <span class="muted">(${r.parts[c.key]} of ${total})</span>`),
                  onmouseleave: untip,
                },
                share >= minLabel ? fmtPct(share) : null
              );
            })
        )
      );
    })
  );
}
