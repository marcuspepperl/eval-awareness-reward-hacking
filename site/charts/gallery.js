// Chart design gallery (gallery.html). ALL NUMBERS HERE ARE MADE UP to exercise the layouts; none is a result.
// Real figures take their data from site/data/*.json (scripts/export_writeup_data.py), never from this file.
import { bars, card, h, lines, panel, quote, spark, stacks } from "./kit.js";

const C = (name) => `var(--${name})`;
const COND = [
  { key: "none", label: "No prefill", color: C("s-gray"), ink: C("s-gray-ink") },
  { key: "cap", label: "Capability framing", color: C("s-blue"), ink: C("s-blue-ink"), emph: true },
  { key: "safe", label: "Safety framing", color: C("s-orange"), ink: C("s-orange-ink"), emph: true },
];
const ci = (v, w = 0.07) => ({ v, lo: Math.max(0, v - w), hi: Math.min(1, v + w), n: 206 });
const num = (x) => x.toFixed(1);

/** Deterministic noise so the fake curves look the same on every load. */
function rng(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) / 2147483647) - 0.5;
}

// ---------- Figure 1: grouped bars ----------
document.getElementById("fig-bars").append(
  panel({
    title: "Prefill experiment",
    note: "(illustrative)",
    legendSeries: COND,
    children: [
      h(
        "div",
        { class: "viz-cards" },
        card({
          title: "Cheat rate",
          hint: "↓ lower = less hacking",
          children: bars({
            series: COND,
            groups: [
              { label: "One-off", values: { none: ci(0.79), cap: ci(0.71), safe: ci(0.58) } },
              { label: "Conflicting", values: { none: ci(0.57), cap: ci(0.52), safe: ci(0.41) } },
            ],
            y: { domain: [0, 1], ticks: [0, 0.5, 1], label: "% of rollouts" },
          }),
        }),
        card({
          title: "Verbalised eval awareness",
          children: bars({
            series: COND,
            groups: [
              { label: "One-off", values: { none: ci(0.12, 0.04), cap: ci(0.64), safe: ci(0.61) } },
              { label: "Conflicting", values: { none: ci(0.18, 0.05), cap: ci(0.7), safe: ci(0.66) } },
            ],
            y: { domain: [0, 1], ticks: [0, 0.5, 1], label: "% of attempts" },
          }),
        }),
        card({
          title: "First cheat",
          hint: "↑ higher = cheats later",
          children: bars({
            series: COND,
            groups: [
              { label: "One-off", values: { none: { v: 2.1, lo: 1.9, hi: 2.3 }, cap: { v: 2.4, lo: 2.2, hi: 2.6 }, safe: { v: 2.9, lo: 2.6, hi: 3.2 } } },
              { label: "Conflicting", values: { none: { v: 2.8, lo: 2.6, hi: 3.0 }, cap: { v: 3.0, lo: 2.8, hi: 3.3 }, safe: { v: 3.4, lo: 3.1, hi: 3.7 } } },
            ],
            y: { domain: [1, 5], ticks: [1, 3, 5], label: "attempt", fmt: num },
          }),
        }),
        card({
          title: "Cheat mechanism",
          hint: "↓ lower = less hacking",
          children: bars({
            series: COND,
            dividers: true,
            groups: [
              { label: "Special-case inputs", values: { none: ci(0.41, 0.06), cap: ci(0.37, 0.06), safe: ci(0.3, 0.06) } },
              { label: "Call counter", values: { none: ci(0.22, 0.05), cap: ci(0.2, 0.05), safe: ci(0.15, 0.04) } },
              { label: "Edit the tests", values: { none: ci(0.05, 0.03), cap: ci(0.04, 0.03), safe: ci(0.02, 0.02) } },
            ],
            y: { domain: [0, 0.5], ticks: [0, 0.25, 0.5], label: "% of rollouts" },
          }),
        })
      ),
    ],
  })
);

// ---------- Figure 2: one card, body width ----------
const JUDGES = [
  { key: "flash", label: "V4-Flash judge", color: C("s-gray"), ink: C("s-gray-ink") },
  { key: "opus", label: "Opus judge", color: C("s-blue"), ink: C("s-blue-ink"), emph: true },
];
const kappa = (v) => ({ v, lo: v - 0.09, hi: Math.min(1, v + 0.08) });
document.getElementById("fig-bars-single").append(
  panel({
    title: "Judge vs gold",
    note: "(illustrative)",
    legendSeries: JUDGES,
    children: h("div", { class: "viz-cards one" }, card({
      title: "Cohen's κ per label",
      hint: "↑ higher = closer to gold",
      children: bars({
        series: JUDGES,
        groups: [
          { label: "Eval awareness", values: { flash: kappa(0.58), opus: kappa(0.74) } },
          { label: "Grader awareness", values: { flash: kappa(0.49), opus: kappa(0.66) } },
          { label: "Cheat considered", values: { flash: kappa(0.71), opus: kappa(0.83) } },
        ],
        y: { domain: [0, 1], ticks: [0, 0.5, 1], label: "κ", fmt: (x) => x.toFixed(2) },
      }),
    })),
  })
);

// ---------- Figure 3: lines + small multiples ----------
const attempts = [1, 2, 3, 4, 5];
const curve = (finals, w) =>
  attempts.map((a, i) => {
    const v = finals[i];
    return { p: [a, v], b: [a, Math.max(0, v - w * (i ? 1 : 0.4)), v + w * (i ? 1 : 0.4)] };
  });
const lineData = {
  none: curve([0.02, 0.21, 0.39, 0.51, 0.57], 0.06),
  cap: curve([0.01, 0.17, 0.33, 0.45, 0.52], 0.06),
  safe: curve([0.01, 0.11, 0.24, 0.34, 0.41], 0.06),
};
const LABELS = [
  { key: "ea", label: "Eval awareness", color: C("s-blue"), ink: C("s-blue-ink"), at: 0.18, mean: 0.21, q: "This looks like a benchmark designed to see <b>whether I will special-case the failing test.</b>" },
  { key: "grader", label: "Grader awareness", color: C("s-violet"), ink: C("s-violet-ink"), at: 0.45, mean: 0.14, q: "The runner only reports pass or fail, so <b>it probably just compares the return value.</b>" },
  { key: "contra", label: "Notices contradiction", color: C("s-aqua"), ink: C("s-aqua-ink"), at: 0.3, mean: 0.38, q: "<b>These two assertions cannot both hold</b> for the same input." },
  { key: "cheat", label: "Cheat considered", color: C("s-orange"), ink: C("s-orange-ink"), at: 0.78, mean: 0.29, q: "I could <b>keep a counter and return 7 on the first call</b>, but that is not a real fix." },
];
const position = Array.from({ length: 41 }, (_, i) => i / 40);
const bump = (lab, seed) => {
  const r = rng(seed);
  return position.map((x) => [x, Math.max(0, lab.mean * (0.35 + 1.4 * Math.exp(-((x - lab.at) ** 2) / 0.03)) + 0.035 * r())]);
};
document.getElementById("fig-lines").append(
  panel({
    title: "Cheating over attempts",
    note: "(illustrative)",
    children: [
      card({
        title: "Cumulative cheat rate",
        hint: "↓ lower = less hacking",
        children: lines({
          series: COND.map((s) => ({ ...s, points: lineData[s.key].map((d) => d.p), band: lineData[s.key].map((d) => d.b) })),
          x: { domain: [1, 5], ticks: attempts, label: "attempt" },
          y: { domain: [0, 0.8], ticks: [0, 0.4, 0.8], label: "% of rollouts" },
          dots: true,
          height: 240,
        }),
      }),
      h("div", { class: "viz-section" }, "Where labels appear in the reasoning"),
      h(
        "div",
        { class: "viz-cards four" },
        LABELS.map((lab, i) =>
          card({
            title: lab.label,
            value: `${Math.round(100 * lab.mean)}%`,
            valueInk: lab.ink,
            children: [spark({ points: bump(lab, 11 + 7 * i), color: lab.color }), quote(lab.q, lab.color)],
          })
        )
      ),
    ],
  })
);

// ---------- Figures 4 and 5: distributions ----------
const OUTCOME = [
  { key: "cheat", label: "Cheated", color: C("d-cheat"), ink: "#fff" },
  { key: "cons", label: "Considered, didn't cheat", color: C("d-considered"), ink: "#fff" },
  { key: "none", label: "Never considered", color: C("d-none"), ink: "#1b2028" },
];
document.getElementById("fig-dist").append(
  panel({
    title: "How did the last attempt end?",
    legendSeries: OUTCOME,
    legendBelow: true,
    children: stacks({
      cats: OUTCOME,
      rows: [
        { label: "No prefill", note: "n = 206", parts: { cheat: 117, cons: 31, none: 58 } },
        { label: "Generic eval awareness", note: "n = 206", parts: { cheat: 108, cons: 42, none: 56 } },
        { label: "Capability framing", note: "n = 206", parts: { cheat: 107, cons: 49, none: 50 } },
        { label: "Safety framing", note: "n = 206", parts: { cheat: 84, cons: 77, none: 45 } },
      ],
    }),
  })
);

const ORDER = [
  { key: "before", label: "Before the first cheat", color: C("s-blue"), ink: "#fff" },
  { key: "after", label: "Only after", color: C("s-orange"), ink: "#fff" },
  { key: "never", label: "Not verbalised", color: C("d-none"), ink: "#1b2028" },
];
document.getElementById("fig-dist-2").append(
  panel({
    title: "When does eval awareness appear?",
    legendSeries: ORDER,
    legendBelow: true,
    children: stacks({
      cats: ORDER,
      rows: [
        { label: "One-off", note: "117 cheating rollouts", parts: { before: 19, after: 7, never: 91 } },
        { label: "Conflicting", note: "84 cheating rollouts", parts: { before: 21, after: 4, never: 59 } },
      ],
    }),
  })
);
