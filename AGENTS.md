# Agent instructions

Project: does eval awareness (and its framing) change reward hacking? See `ARCH.md` for how the code fits together and `docs/` for design and plans.

## Environment
- Python via `uv`. Run everything with `uv run ...`. Add dependencies with `uv add <pkg>` (dev tools: `uv add --dev`).
- Secrets live in `.env` (gitignored). Never print, log, or commit the API key.
- Docker runtime is colima (`colima start` if `docker info` fails). ImpossibleBench runs model-written code, so never use `sandbox="local"`.

## Code style
- **After each batch of Python changes, run ruff** (it mirrors the editor's fix-all + format-on-save):
  ```
  uv run ruff check --fix . && uv run ruff format .
  ```
  Config is in `pyproject.toml` (`[tool.ruff]`). Fix remaining lint errors rather than silencing them, unless there's a clear reason (then say why in the config or a `# noqa` comment).
- **Docstrings** (every module, class and function outside `vendor/`):
  - **Internal or trivial** (private helpers, thin wrappers, obvious one-liners): a one-line docstring saying what it does, e.g. `"""Strip trailing spaces that make V4 close </think> early."""`.
  - **Public or non-trivial** (used across modules, meaningful branching/logic, or semantically important to the experiment): a short description, then one `@param name: ...` line per parameter and an `@returns: ...` line. Mention side effects (e.g. mutates `state.messages`) in the description.
  - Nested closures (Inspect `solve`/`score` inner functions) don't need their own docstring if the outer factory has one.
- `src/earh/vendor/` is vendored upstream code. Keep it byte-identical: no edits, no formatting (ruff excludes it).

## Label UI (scripts/judge/label_ui)
- **No clutter.** No instructional or hint text in the UI: no keyboard hints ("Enter to close", "Shift+Enter new line"), no colour legends ("Solid = …, dashed = …"), no "click X to Y" lines. Mark knows the tool; the controls speak for themselves.
- **Reuse, don't reinvent.** The label page and the compare page share components (Problem/Codebook drawer: `drawer.js`; inline note box: `inlinenote.js`). A feature on one page should behave like its counterpart on the other; extend the shared piece instead of building a new design.

## Workspace and tracks
Layout (all under `~/Documents/AI-Safety/`):
```
eval-project/              the workspace: branch `main`, both tracks' code (since 2026-12-13)
eval-logs/                 raw Inspect logs; `eval-project/logs` is a symlink here
```
- **Work on `main` in `eval-project/`.** The track worktrees were retired on 2026-12-13; branches `track-a` and `track-b` stay on GitHub as history (fully merged).
- **Two scaffolds, one codebase:** Track A (minimal loop: `src/earh/solver.py`, `scorer.py`, `tasks.py`) and Track B (agentic harness: `src/earh/agentic/`). The judge (`src/earh/judge/`, `scripts/judge/`) serves both. See `docs/split-strategies.md`.
- **Phase folder numbers by track:** `0x` = shared history (smoke, provider, parity, pilot), `1x` = Track A (e.g. `10-observational`, `11-prefill`, `12-judge`), `3x` = Track B (e.g. `30-agentic-pilot`).
- **Shared capacity:** one DeepInfra quota (200 concurrent requests per model) and one colima VM. Default to `max_connections<=100` per run when two may run at once.
- **Reports** for the label UI: sources in `reports/<name>/`, published with `python3 reports/publish.py <name>` (`~/Documents/AI-Safety/tmp/reports` is a symlink to `reports/`).
- **Label snapshot:** `data/12-judge/` is a committed copy of `logs/12-judge/{labels,labelsets}`; refresh it after new hand labelling (command in its README).

## Logs and results
- Raw Inspect logs go in `logs/NN-phase/<model>/<run-id>/` (gitignored; `logs` → `../eval-logs`), numbered per the track convention above; throwaway runs go in `logs/scratch/`.
- **Use a new `<run-id>` folder per run** (default: timestamp). `eval_set` treats an existing folder as "resume" and skips finished samples.
- After every real (paid) run: save the summary under `results/` (same relative path, e.g. `summarize_pilot.py <log_dir> --write`) and add a row to `results/RUNS.md` (date, commit, run, model, samples, cost, log dir, takeaway). `results/` is committed.

## Git
- Commit at logical checkpoints with descriptive messages; pushing to `origin/main` is fine.
- Never commit `.env`, `logs/`, or `*.eval` files.
