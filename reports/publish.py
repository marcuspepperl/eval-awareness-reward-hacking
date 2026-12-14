"""Publish a report folder to the label UI's reports (served at /report/<name>, also over Tailscale).

Usage: python3 reports/publish.py <name>  (tmp/reports is a symlink to this folder)
Reads reports/<name>/template.html; if results.json sits next to it, replaces __DATA__ with its JSON.
Writes eval-logs/12-judge/reports/<name>.html, which the running label server picks up on the next page load.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = Path("/Users/mark/Documents/AI-Safety/eval-logs/12-judge/reports")
URL = "https://marks-mac-mini.tailbe55ef.ts.net/report/"

name = sys.argv[1].strip("/").split("/")[-1]
src = HERE / name
html = (src / "template.html").read_text()
data = src / "results.json"
if "__DATA__" in html:
    if not data.is_file():
        sys.exit(f"{src}/template.html has __DATA__ but no results.json")
    blob = json.dumps(json.loads(data.read_text()), default=float).replace("NaN", "null")
    html = html.replace("__DATA__", blob)
out = REPORTS / f"{name}.html"
out.write_text(html)
print(f"wrote {out}\n-> {URL}{name}")
