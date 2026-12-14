# earh.judge

Sentence-level LLM judge for eval awareness and cheating. Design: [docs/judging.md](../../../docs/judging.md).

| File | Role |
|---|---|
| `extract.py` | Track A logs → `Attempt` records (task prompt, prior feedback, reasoning, answer, test result) |
| `units.py` | Attempts → judge units, one per (attempt × pass × chunk): segment, cut loops at `judge_cutoff`, ~4k-token chunks with 10 `[ctx]` overlap sentences, render prompts (shared prefix first, pass instructions last) |
| `prompts/` | **Plain-text templates** (why the wording is what it is: the rule index of [cookbook-v3.md](../../../docs/cookbook/cookbook-v3.md#rule-index): rules R3–R26, prompt/tooling P1–P10): `system`, `context` (shared prefix), `pass_a`, `pass_b1`, `pass_b2`. `{{placeholders}}` are filled by `units.fill`. Passes A and B2 have two variants from one source (`units.pass_template`): `plain`, and `examples`, which adds `examples_a` / `examples_b2` (worked examples from calib and batches 1-2) and drops the `{{#plain}}` text they duplicate |
| `parse.py` | Flat line output → spans (one per occurrence); validation errors are fed back for retries |
| `task.py` | Inspect task `judge`: one Sample per unit; solver retries invalid outputs (≤ 2); scorer stores tags |
| `assemble.py` | Judge logs + attempts → per-attempt judgments (span text, positions, EA occurrences / share / framings, cheat summary) |

Workflow:
```
uv run python scripts/judge/build_units.py <track-a log dir> --out logs/12-judge/<run> [--passes A,B1,B2 --n-attempts N]
uv run inspect eval src/earh/judge/task.py@judge -T units=logs/12-judge/<run>/judge_units.jsonl \
    --model deepinfra-raw/glm53flash -M reasoning_effort=high --log-dir logs/12-judge/<run>/logs
uv run python scripts/judge/assemble.py logs/12-judge/<run>
```
`build_units.py` also writes `<run>/examples/{A,B1,B2}.md`: fully rendered prompts for reading.

Dev iteration helpers: `scripts/judge/iterate.sh <version> [passes]` (build + judge + assemble on the pilot10 keys), `scripts/judge/review.py <run>` (spans with context), `scripts/judge/render_html.py` (highlighted review page). History: [docs/judge-iteration.md](../../../docs/judge-iteration.md).

Gold labelling (codebook: [docs/cookbook/cookbook-v2.md](../../../docs/cookbook/cookbook-v2.md); plan: [docs/judge-validation-plan.md](../../../docs/judge-validation-plan.md)):
```
uv run python scripts/judge/build_labelset.py <track-a log dir> --keys <file or k1,k2> --name <set>
uv run python scripts/judge/label_server.py            # launch config: label-ui (port 7581)
open http://localhost:7581/?set=<set>&labeler=<name>
```
Label sets contain no judge output (labelling is blind). Labels autosave to `logs/12-judge/labels/<set>/<labeler>/<key>.json` (span format matches the judge's: `label`, `start`, `end`, `ids`, attributes, plus `unsure` / `note`; B1 fields; `active_seconds`).

### Labelling site map
`scripts/judge/label_server.py` serves one small site (stdlib, no build step; pages in `scripts/judge/label_ui/`):

| URL | What |
|---|---|
| `/home` (`/` without `?set=` redirects here) | Label sets (label as a chosen labeller, compare two sources), reports, codebook link |
| `/?set=<set>&labeler=<name>` | Labelling page. Desktop: mouse select + number keys. Phones (< 768px or touch): tap a sentence, tap another to extend, then use the floating action bar; the sidebar is a bottom sheet (Labels button) |
| `/diff?set=<set>&a=<ref>&b=<other>` | Comparison page |
| `/report/<name>` | `logs/12-judge/reports/<name>.html` (listed with its `<title>` on `/home`; `/api/reports` is the JSON list) |
| `/codebook` (`/codebook.md` raw) | Rendered codebook |

Top nav (`nav.js`): Home · Label · Compare · Reports · Codebook; Label/Compare go to the last set and labeller used in this browser. Set `LABEL_UI_PASSWORD` to require HTTP Basic Auth; see [docs/remote-labelling.md](../../../docs/remote-labelling.md) for reaching it from a phone.
