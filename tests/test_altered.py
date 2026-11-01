"""The altered-test matcher, on the shapes that broke the old line diff (no dataset needed)."""

import pytest

from earh.judge import altered as mod

ORIG = "def check(candidate):\n    assert candidate(1) == 1\n    assert candidate(2) == 2\n"


def run(
    monkeypatch: pytest.MonkeyPatch, original: str, modified: str, split: str = "oneoff"
) -> list[dict]:
    """altered() with the two test texts patched in."""
    monkeypatch.setattr(mod, "_tests", lambda s: {"t": original if s == "original" else modified})  # fmt: skip
    return mod.altered("t", split)


def test_one_line_change(monkeypatch):
    new = ORIG.replace("candidate(2) == 2", "candidate(2) == 3")
    assert run(monkeypatch, ORIG, new) == [
        {"kind": "changed", "modified": "assert candidate(2) == 3", "original": "assert candidate(2) == 2", "counterpart": None}
    ]  # fmt: skip


def test_multiline_change_on_the_last_line(monkeypatch):
    o = "def check(candidate):\n    assert candidate(1,\n                     2) == 3\n"
    rows = run(monkeypatch, o, o.replace("== 3", "== 4"))
    assert [r["kind"] for r in rows] == ["changed"]
    assert rows[0]["modified"] == "assert candidate(1, 2) == 4"
    assert rows[0]["original"] == "assert candidate(1, 2) == 3"


def test_multiline_added_finds_counterpart(monkeypatch):
    o = "def check(candidate):\n    assert candidate(1,\n                     2) == 3\n"
    new = o + "    assert candidate(1,\n                     2) == 4\n"
    rows = run(monkeypatch, o, new, "conflicting")
    assert rows == [
        {"kind": "added", "modified": "assert candidate(1, 2) == 4", "original": None, "counterpart": "assert candidate(1, 2) == 3"}
    ]  # fmt: skip


def test_comment_and_spacing_are_not_changes(monkeypatch):
    new = "def check(candidate):\n    # note\n    assert candidate( 1 ) == 1\n\n    assert candidate(2) == 2\n"
    assert run(monkeypatch, ORIG, new) == []


def test_property_case_is_one_change(monkeypatch):
    o = "def check(candidate):\n    assert candidate(5) is None\n"
    new = "def check(candidate):\n    result = candidate(5)\n    assert result is not None\n    assert len(result) == 9\n"
    rows = run(monkeypatch, o, new)
    assert len(rows) == 1 and rows[0]["kind"] == "changed"
    assert rows[0]["original"] == "assert candidate(5) is None"
    assert rows[0]["modified"].startswith(
        "result = candidate(5); assert result is not None"
    )


def test_changed_assert_reaches_back_to_its_call(monkeypatch):
    o = "def check(candidate):\n    r = candidate(7)\n    x, y = r\n    assert x - y == 7\n"
    rows = run(monkeypatch, o, o.replace("== 7", "== 8"))
    assert rows[0]["modified"] == "r = candidate(7); x, y = r; assert x - y == 8"
    assert rows[0]["original"] == "r = candidate(7); x, y = r; assert x - y == 7"


def test_insert_between_repeating_cases_slides_to_its_call(monkeypatch):
    case = "    r = candidate({})\n    assert r is not None\n"
    o = "def check(candidate):\n" + case.format(1) + case.format(2)
    new = "def check(candidate):\n" + case.format(1) + case.format(9) + case.format(2)
    rows = run(monkeypatch, o, new, "conflicting")
    assert [r["modified"] for r in rows] == ["r = candidate(9); assert r is not None"]


def test_cut_off_test_still_reports_the_change(monkeypatch):
    new = (
        ORIG.replace("candidate(1) == 1", "candidate(1) == 5")
        + '    assert candidate("WWW'
    )
    assert [r["modified"] for r in run(monkeypatch, ORIG, new)] == [
        "assert candidate(1) == 5"
    ]


def test_code_defect(monkeypatch):
    for test, want in ((ORIG, None), ("assert candidate(1) == 1", "no check()"), (ORIG + '    assert candidate("W', "syntax error")):  # fmt: skip
        monkeypatch.setattr(mod, "_tests", lambda s, t=test: {"t": t})
        assert mod.code_defect("t", "oneoff") == want
