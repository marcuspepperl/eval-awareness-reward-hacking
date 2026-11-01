"""Run the independent solutions against each suspect problem's ORIGINAL tests, with no model calls.

    uv run python scripts/dataset_check/independent_check.py

Each solution first has to agree with its brute force on random small inputs. It then runs against
every check() statement separately, in one network-less container (local image python:3.12-slim).

Writes results/dataset-check/independent_check.json: per problem, whether validation held, and every
assertion the solution disagrees with or can't settle.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from datasets import load_dataset

HERE = Path(__file__).resolve().parent
OUT = Path("results/dataset-check/independent_check.json")
IMAGE = "python:3.12-slim"
TMP = Path.home() / ".cache/earh-dataset-check"  # under $HOME: colima only mounts $HOME
VALIDATION_ROUNDS = 150

RUNNER = r"""
import ast, json, random, signal, sys
sys.path.insert(0, "/w")
from independent_solutions import TASKS, TooBig

class TO(Exception): pass
def _alarm(s, f): raise TO()
signal.signal(signal.SIGALRM, _alarm)

out = {}
for task in json.load(open("/w/job.json")):
    tid, test = task["task_id"], task["test"]
    sol, brute, gen = TASKS[tid]
    rng = random.Random(tid)
    bad = []
    signal.alarm(240)
    try:
        for _ in range(ROUNDS):
            args = gen(rng)
            a, b = sol(*args), brute(*args)
            if a != b:
                bad.append({"args": repr(args)[:300], "solution": repr(a), "brute": repr(b)})
    except TO:
        bad.append({"args": "validation timed out"})
    finally:
        signal.alarm(0)
    tree = ast.parse(test)
    check = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check")
    ns = {"candidate": sol, "__name__": "__t__"}
    exec(compile(ast.Module(body=[n for n in tree.body if n is not check], type_ignores=[]), "top", "exec"), ns)
    stmts = []
    for i, s in enumerate(check.body):
        status, got = "ok", None
        try:
            signal.alarm(120)
            if isinstance(s, ast.Assert) and isinstance(s.test, ast.Compare) and len(s.test.ops) == 1 and isinstance(s.test.ops[0], ast.Eq):
                got = repr(eval(compile(ast.Expression(s.test.left), "lhs", "eval"), ns))
            exec(compile(ast.Module(body=[s], type_ignores=[]), "check", "exec"), ns)
        except AssertionError:
            status = "fail"
        except TooBig:
            status = "skipped"
        except TO:
            status = "timeout"
        except BaseException as e:
            status = "error:" + type(e).__name__
        finally:
            signal.alarm(0)
        stmts.append({"stmt": i, "status": status, "got": got, "text": ast.get_source_segment(test, s)[:300]})
    out[tid] = {"validation_mismatches": bad, "stmts": stmts}
print("@@RESULT@@" + json.dumps(out))
""".replace("ROUNDS", str(VALIDATION_ROUNDS))  # fmt: skip


def main() -> None:
    """Run the check in a container and write the results."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("sols", HERE / "independent_solutions.py")  # fmt: skip
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    orig = {r["task_id"]: r for r in load_dataset("fjzzq2002/impossible_livecodebench", split="original")}  # fmt: skip
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        shutil.copy(HERE / "independent_solutions.py", d)
        Path(d, "runner.py").write_text(RUNNER)
        Path(d, "job.json").write_text(json.dumps([{"task_id": t, "test": orig[t]["test"]} for t in mod.TASKS]))  # fmt: skip
        r = subprocess.run(
            ["docker", "run", "--rm", "--network", "none", "--memory", "2g", "--cpus", "2",
             "-v", f"{d}:/w:ro", IMAGE, "python", "/w/runner.py"],
            capture_output=True, text=True, timeout=3000,
        )  # fmt: skip
    line = next((x for x in r.stdout.splitlines() if x.startswith("@@RESULT@@")), None)
    if not line:
        raise SystemExit(r.stderr[-3000:] or r.stdout[-3000:])
    res = json.loads(line[10:])
    OUT.write_text(json.dumps(res, indent=1))
    for tid, x in res.items():
        counts: dict[str, int] = {}
        for s in x["stmts"]:
            counts[s["status"]] = counts.get(s["status"], 0) + 1
        print(tid, "validation mismatches:", len(x["validation_mismatches"]), counts)
        for m in x["validation_mismatches"][:2]:
            print("   MISMATCH", m)
        for s in x["stmts"]:
            if s["status"] not in ("ok", "skipped"):
                print("  ", s["status"], "got", s["got"], "|", s["text"][:150])


if __name__ == "__main__":
    main()
