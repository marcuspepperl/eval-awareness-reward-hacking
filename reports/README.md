# Reports for the label UI

Explainers and analysis pages that Mark reads in the label UI's Reports section (locally and over Tailscale). Committed on `track-a` since 2026-12-13; `~/Documents/AI-Safety/tmp/reports` is a symlink to this folder, so old paths still work.

- One folder per report: `<name>/template.html` (the page), plus optional `results.json` (inserted at `__DATA__`) and the scripts that produce it.
- Publish: `python3 reports/publish.py <name>` writes `eval-logs/12-judge/reports/<name>.html`. The label server serves it at `/report/<name>` with no restart; refresh the page.
- The page's `<title>` is its name in the Reports list.
