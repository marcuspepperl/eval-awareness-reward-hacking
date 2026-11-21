"""Local server for the labelling UI: serves the page, label sets, and the codebook, and autosaves labels.

    uv run python scripts/judge/label_server.py [--port 7581]
    open http://localhost:7581/?set=uitest&labeler=mark

Routes:
  GET  /                                  labelling page when ?set= is given (label.html); else redirect to /home
  GET  /home                              site home: sets, compare, reports, codebook (home.html)
  GET  /codebook                          rendered codebook page (codebook.html)
  GET  /report/<name>                     logs/12-judge/reports/<name>.html (name or name.html), in the site shell
  GET  /prompts                           the judge prompts (prompts.html; data from /api/prompts)
  GET  /api/reports                       [{name, title, mtime}] for the HTML reports
  GET  /diff                              comparison page (scripts/judge/label_ui/diff.html)
  GET  /static/<file>                     page assets (scripts/judge/label_ui/)
  GET  /codebook.md                       docs/cookbook/cookbook-v3.md
  GET  /api/set/<set>                     logs/12-judge/labelsets/<set>/data.json
  GET  /api/labels/<set>/<labeler>        {rollout: label record} for that labeller
  PUT  /api/labels/<set>/<labeler>/<idx>  save one rollout's label record (JSON body)
  GET  /api/sets                          label set names
  GET  /api/sources/<set>                 label sources (labellers, judge exports) for a set
  GET  /api/diff/<set>/<a>/<b>            earh.judge.agreement comparison of b against reference a
  GET  /api/notes/<set>                   review notes for a set (logs/12-judge/notes/<set>.json)
  POST /api/notes/<set>                   {"op": "add"|"edit"|"delete", "note": {...}} -> all notes
One record per rollout (per-attempt spans and B1 inside), written to
logs/12-judge/labels/<set>/<labeler>/<rollout with ':' -> '__'>.json; a timestamped copy at most every 5 minutes per rollout
in logs/12-judge/label-history/<set>/<labeler>/.
Optional HTTP Basic Auth: set LABEL_UI_PASSWORD (user: LABEL_UI_USER, default: any name accepted).
Binds to 127.0.0.1 only. Names are restricted to [A-Za-z0-9_-] to keep paths inside the roots.
"""

import argparse
import base64
import hmac
import json
import os
import re
import subprocess
import threading
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from earh.judge.agreement import compare_sources, load_source
from earh.judge.extract import Attempt
from earh.judge.units import WORKED_EXAMPLES, build_units

REPO = Path(__file__).resolve().parents[2]
UI = REPO / "scripts/judge/label_ui"
SETS = REPO / "logs/12-judge/labelsets"
LABELS = REPO / "logs/12-judge/labels"
CODEBOOK = REPO / "docs/cookbook/cookbook-v3.md"
NOTES = REPO / "logs/12-judge/notes"
REPORTS = REPO / "logs/12-judge/reports"
PROMPTS = REPO / "src/earh/judge/prompts"
# Prompts page: each pass as the judge receives it, filled in for one real calib attempt.
PROMPT_PASSES = [
    ("pass_a", "A", "Pass A: eval awareness and grader"),
    ("pass_b2", "B2", "Pass B2: first bad test, first cheat considered"),
    ("pass_b1", "B1", "Pass B1: does the submitted code cheat"),
]
PROMPT_SAMPLE = REPO / "logs/12-judge/v9/calib/attempts.jsonl"
_prompt_cache: tuple[float, dict] | None = None
# Home page: the references in use now, in reading order (name -> one-line note).
CURRENT_REFERENCES = {
    "ea-reference": "calib + batches 1-5, whole attempts",
    "grader-precheat-reference": "calib + batches 1-5, before the first cheat considered",
    "bad-test-reference": "first bad test, calib + batches 1-5",
    "cheat-considered-reference": "first cheat considered, calib + batches 1-5",
    "b1-reference": "does the submitted code cheat, calib + batches 1-5",
    "grader-addendum": "constructed grader edge cases",
}
SUPERSEDED = {
    "grader-reference": "whole-attempt grader; replaced by the pre-cheat reference",
    "b2-ea-reference": "batch 2 EA; now in the EA reference",
    "b2-grader-reference": "batch 2 grader; now in the pre-cheat grader reference",
    "triage-v8": "judge v8",
    "triage-v9": "judge v9",
}
NOTES_LOCK = threading.Lock()
NAME = re.compile(r"^[A-Za-z0-9_-]+$")


def _safe(*names: str) -> bool:
    """True if every path component is a plain name (no traversal)."""
    return all(NAME.match(n) for n in names)


# ---------- optional basic auth (enabled by env LABEL_UI_PASSWORD) ----------
def _auth_ok(header: str | None) -> bool:
    """True if auth is disabled, or the Authorization header carries the right password.

    @param header: value of the Authorization request header (or None).
    @returns: whether the request may proceed. The password is read from the environment and never logged.
    """
    pw = os.environ.get("LABEL_UI_PASSWORD")
    if not pw:
        return True
    if not header or not header.startswith("Basic "):
        return False
    try:
        user, _, given = base64.b64decode(header[6:]).decode().partition(":")
    except ValueError:
        return False
    want_user = os.environ.get("LABEL_UI_USER")
    user_ok = not want_user or hmac.compare_digest(user, want_user)
    return hmac.compare_digest(given.encode(), pw.encode()) and user_ok


# ---------- reports (HTML files written by other tools) ----------
def _report_title(path: Path) -> str:
    """Title of an HTML report: its <title> text, or the file stem."""
    m = re.search(
        r"<title[^>]*>(.*?)</title>",
        path.read_text(errors="replace")[:20000],
        re.S | re.I,
    )
    return " ".join(m.group(1).split()) if m and m.group(1).strip() else path.stem


def _list_reports() -> list[dict]:
    """Reports under REPORTS: current references in reading order, then the rest newest first."""
    if not REPORTS.is_dir():
        return []
    out = []
    for p in REPORTS.glob("*.html"):
        if _safe(p.stem):
            note = CURRENT_REFERENCES.get(p.stem)
            old = SUPERSEDED.get(p.stem)
            out.append(
                {
                    "name": p.stem,
                    "title": _report_title(p),
                    "mtime": p.stat().st_mtime,
                    "group": "reference" if note is not None else "report",
                    "note": note if note is not None else old or "",
                    "tag": "superseded" if old else "",
                }
            )
    order = list(CURRENT_REFERENCES)
    return sorted(
        out,
        key=lambda r: (
            (order.index(r["name"]), 0)
            if r["group"] == "reference"
            else (len(order), -r["mtime"])
        ),
    )


def _wrap_report(path: Path) -> bytes:
    """A generated report inside the site shell: shared styles and sidebar, its own top links removed.

    Done here rather than in the generators so that every report gets it, including those
    whose one-off generators are gone.
    """
    text = re.sub(r"<nav\b.*?</nav>", "", path.read_text(), count=1, flags=re.S)
    head = "".join(
        f'<link rel="stylesheet" href="/static/{c}">' for c in ("site.css", "nav.css")
    )
    text = text.replace("</head>", head + "</head>", 1)
    tail = '<script src="/static/nav.js"></script>'
    return (
        text.replace("</body>", tail + "</body>", 1)
        if "</body>" in text
        else text + tail
    ).encode()


def _prompts() -> dict:
    """Each pass's full prompt (system + user) for a sample attempt, plain and with examples, plus its last commit.

    Rebuilt only when a prompt file changes (the first build loads the altered-test dataset).
    """
    global _prompt_cache

    def git(*args: str) -> str:
        """Output of a git command limited to the prompts folder."""
        cmd = ["git", *args, "--", str(PROMPTS)]
        return subprocess.run(
            cmd, cwd=REPO, capture_output=True, text=True
        ).stdout.strip()

    stamp = max(f.stat().st_mtime for f in PROMPTS.glob("*.md"))
    if _prompt_cache is None or _prompt_cache[0] != stamp:
        with PROMPT_SAMPLE.open() as f:
            attempt = Attempt(**json.loads(f.readline()))

        def full(pass_: str, variant: str) -> dict:
            """The first unit of a pass for the sample attempt."""
            u = next(
                x for x in build_units([attempt], [pass_], variant) if x.pass_ == pass_
            )
            return {
                "system": u.system,
                "user": u.user,
                "part": f"part {u.chunk} of {u.n_chunks}",
            }

        passes = []
        for name, pass_, title in PROMPT_PASSES:
            item = {"name": name, "title": title, "plain": full(pass_, "plain")}
            if name in WORKED_EXAMPLES:
                item["examples"] = full(pass_, "examples")
            passes.append(item)
        _prompt_cache = (stamp, {"sample": attempt.key, "passes": passes})
    return {
        **_prompt_cache[1],
        "commit": git("log", "-1", "--format=%h %cs"),
        "dirty": bool(git("status", "--porcelain")),
    }


HISTORY = Path("logs/12-judge/label-history")
_last_snap: dict[tuple, float] = {}


def _snapshot(set_name: str, labeler: str, key: str, rec: dict) -> None:
    """Keep a timestamped copy of a saved record, at most one per rollout every 5 minutes, outside the label sources."""
    k = (set_name, labeler, key)
    if time.time() - _last_snap.get(k, 0) < 300:
        return
    _last_snap[k] = time.time()
    d = HISTORY / set_name / labeler
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{key.replace(':', '__')}__{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
        json.dumps(rec)
    )


class Handler(SimpleHTTPRequestHandler):
    """Static files + a small JSON API for label sets and label records."""

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        """Write a complete response with no caching."""
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        """Send a JSON response."""
        self._send(code, json.dumps(obj).encode(), "application/json")

    def _file(self, path: Path, ctype: str) -> None:
        """Send a file, or 404."""
        if path.is_file():
            self._send(200, path.read_bytes(), ctype)
        else:
            self._json({"error": "not found"}, 404)

    def _authorized(self) -> bool:
        """Check Basic Auth (when enabled); send a 401 challenge and return False if it fails."""
        if _auth_ok(self.headers.get("Authorization")):
            return True
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="label-ui"')
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_GET(self) -> None:  # noqa: N802 (http.server naming)
        """Route GET requests."""
        if not self._authorized():
            return
        path, _, query = self.path.partition("?")
        parts = [p for p in path.split("/") if p]
        if not parts:
            if "set=" in query:
                return self._file(UI / "label.html", "text/html; charset=utf-8")
            self.send_response(302)
            self.send_header("Location", "/home")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if parts == ["home"]:
            return self._file(UI / "home.html", "text/html; charset=utf-8")
        if parts == ["codebook"]:
            return self._file(UI / "codebook.html", "text/html; charset=utf-8")
        if parts == ["api", "reports"]:
            return self._json(_list_reports())
        if parts[0] == "report" and len(parts) == 2:
            name = parts[1].removesuffix(".html")
            path = REPORTS / f"{name}.html"
            if _safe(name) and path.is_file():
                return self._send(200, _wrap_report(path), "text/html; charset=utf-8")
        if parts == ["prompts"]:
            return self._file(UI / "prompts.html", "text/html; charset=utf-8")
        if parts == ["api", "prompts"]:
            return self._json(_prompts())
        if parts == ["diff"]:
            return self._file(UI / "diff.html", "text/html; charset=utf-8")
        if parts == ["api", "sets"]:
            return self._json(sorted(p.parent.name for p in SETS.glob("*/data.json")))
        if parts[:2] == ["api", "sources"] and len(parts) == 3 and _safe(parts[2]):
            d = LABELS / parts[2]
            srcs = (
                sorted(p.name for p in d.iterdir() if p.is_dir()) if d.is_dir() else []
            )
            return self._json(srcs)
        if parts[:2] == ["api", "diff"] and len(parts) == 5 and _safe(*parts[2:]):
            data = json.loads((SETS / parts[2] / "data.json").read_text())
            q = parse_qs(query)
            hazy, cut = (
                q.get("hazy") == ["1"],
                q.get("cut") == ["1"],
            )  # ?hazy=1 shows close calls; ?cut=1 drops post-cheat grader
            keep = ("hazy",) if hazy else ()
            a = load_source(LABELS / parts[2] / parts[3], keep)
            b = load_source(LABELS / parts[2] / parts[4], keep)
            return self._json(compare_sources(data, a, b, hazy=hazy, cut=cut))
        if (
            parts[0] == "static"
            and len(parts) == 2
            and re.match(r"^[\w.-]+$", parts[1])
        ):
            ctype = {"js": "text/javascript", "css": "text/css"}.get(
                parts[1].rsplit(".", 1)[-1], "application/octet-stream"
            )
            return self._file(UI / parts[1], ctype + "; charset=utf-8")
        if parts == ["codebook.md"]:
            return self._file(CODEBOOK, "text/markdown; charset=utf-8")
        if parts[:2] == ["api", "set"] and len(parts) == 3 and _safe(parts[2]):
            return self._file(SETS / parts[2] / "data.json", "application/json")
        if parts[:2] == ["api", "labels"] and len(parts) == 4 and _safe(*parts[2:]):
            d = LABELS / parts[2] / parts[3]
            recs = {}
            for f in sorted(d.glob("*.json")) if d.is_dir() else []:
                rec = json.loads(f.read_text())
                recs[rec["rollout"]] = rec
            return self._json(recs)
        # --- review notes and reports ---
        if parts[:2] == ["api", "notes"] and len(parts) == 3 and _safe(parts[2]):
            return self._json(_read_notes(parts[2]))
        self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        """Add, edit or delete one review note: body {"op", "note"}; returns all notes for the set."""
        parts = [p for p in self.path.split("?", 1)[0].split("/") if p]
        if not (parts[:2] == ["api", "notes"] and len(parts) == 3 and _safe(parts[2])):
            return self._json({"error": "bad path"}, 400)
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        op, note = body.get("op"), body.get("note") or {}
        with NOTES_LOCK:
            notes = _read_notes(parts[2])
            if op == "add":
                note = {
                    k: note.get(k)
                    for k in (
                        "key",
                        "ref",
                        "sentence",
                        "label",
                        "author",
                        "text",
                        "a",
                        "b",
                        "src",
                        "start",
                        "end",
                        "confidence",
                        "verdict",
                    )
                }
                note.update(
                    id=uuid.uuid4().hex[:10], created=time.strftime("%Y-%m-%dT%H:%M:%S")
                )
                notes.append(note)
            elif op in ("edit", "delete"):
                hit = next((n for n in notes if n["id"] == note.get("id")), None)
                if hit is None:
                    return self._json({"error": "no such note"}, 404)
                if op == "delete":
                    notes.remove(hit)
                else:
                    hit.update(
                        {
                            k: note[k]
                            for k in ("text", "resolved", "confidence", "verdict")
                            if k in note
                        }
                    )
                    hit["edited"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            else:
                return self._json({"error": "bad op"}, 400)
            NOTES.mkdir(parents=True, exist_ok=True)
            tmp = NOTES / f"{parts[2]}.json.tmp"
            tmp.write_text(json.dumps(notes, indent=1))
            tmp.replace(NOTES / f"{parts[2]}.json")
        self._json(notes)

    def do_PUT(self) -> None:  # noqa: N802
        """Save one rollout's label record."""
        if not self._authorized():
            return
        parts = [p for p in self.path.split("?", 1)[0].split("/") if p]
        if not (
            parts[:2] == ["api", "labels"] and len(parts) == 5 and _safe(*parts[2:4])
        ):
            return self._json({"error": "bad path"}, 400)
        rec = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        key = rec.get("rollout", "")
        if not re.match(r"^[\w:.-]+$", key):
            return self._json({"error": "bad key"}, 400)
        d = LABELS / parts[2] / parts[3]
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / (key.replace(":", "__") + ".json.tmp")
        tmp.write_text(json.dumps(rec, indent=1))
        tmp.replace(d / (key.replace(":", "__") + ".json"))
        _snapshot(parts[2], parts[3], key, rec)
        self._json({"ok": True})

    def log_message(self, fmt: str, *args) -> None:
        """Log only non-GET requests (saves) to keep the console readable."""
        if self.command != "GET":
            super().log_message(fmt, *args)


def _read_notes(set_name: str) -> list[dict]:
    """All review notes for a set (empty if none)."""
    f = NOTES / f"{set_name}.json"
    return json.loads(f.read_text()) if f.exists() else []


def main() -> None:
    """Start the server on localhost."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=7581)
    args = ap.parse_args()
    print(f"labelling UI: http://localhost:{args.port}/home")
    if os.environ.get("LABEL_UI_PASSWORD"):
        print("basic auth: enabled (LABEL_UI_PASSWORD)")
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
