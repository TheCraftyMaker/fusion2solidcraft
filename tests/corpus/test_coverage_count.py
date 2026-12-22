"""The coverage count reads docs/coverage.md and tests/corpus/expected.json."""
import json
import subprocess
import sys
from pathlib import Path

import coverage_count as cc
import pytest

CORPUS = Path(__file__).resolve().parent
COVERAGE = CORPUS.parents[1] / "docs" / "coverage.md"
# `done` rows that no corpus item proves. Remove an id when a bundle proves its row; do not add one.
UNPROVED = {
    "sol-extrude-through-all", "sol-extrude-start-offset", "sol-extrude-face-profile", "sol-extrude-join-profiles",
    "ske-fixed-spline", "cst-fix", "dim-offset", "dim-formula", "cmp-fallback-bodies", "tl-body-visibility",
}

TABLE = """\
## Summary

| Status | Rows |
| --- | --- |
| `done` | 2 |
| `partial` | 1 |
| `no-export` | 0 |
| `no-mapper` | 0 |
| `no-sc` | 0 |
| `out` | 0 |
| Total | 3 |

## 1. Things

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| a-one | First | - | yes | yes | `x.one` | `done` |
| a-two | Second | 3 | yes | yes | `x.two` | `done` |
| a-three | Third | - | part | part | `x.three` | `partial` |
"""


def expected(**bundles):
    return {"version": 1, "bundles": bundles}


def bundle(proves, items=None):
    items = items or [{"index": 0, "name": "S", "status": "sketch"}, {"index": 1, "name": "E", "status": "converted"}]
    return {"final_check_ok": True, "items": items, "proves": proves}


def rows():
    return cc.parse_rows(TABLE)


def test_parse_rows_reads_id_item_and_status():
    assert [(r["id"], r["item"], r["status"]) for r in rows()] == [
        ("a-one", "First", "done"), ("a-two", "Second", "done"), ("a-three", "Third", "partial")]


def test_counts_per_status_include_every_status():
    assert cc.count(rows()) == {"done": 2, "partial": 1, "no-export": 0, "no-mapper": 0, "no-sc": 0, "out": 0}


def test_summary_table_is_read():
    assert cc.summary_counts(TABLE)["done"] == 2


def test_no_problem_when_every_done_row_is_proved():
    data = expected(x=bundle({"a-one": [1], "a-two": [0, 1]}))
    assert cc.problems(rows(), data, TABLE) == []


def test_done_row_without_proof_is_a_problem():
    data = expected(x=bundle({"a-one": [1]}))
    found = cc.problems(rows(), data, TABLE)
    assert len(found) == 1 and "a-two" in found[0] and "no corpus item proves" in found[0]


def test_proof_must_name_an_item_that_converted():
    items = [{"index": 0, "name": "S", "status": "sketch"}, {"index": 1, "name": "E", "status": "fallback"}]
    data = expected(x=bundle({"a-one": [1], "a-two": [0]}, items))
    found = cc.problems(rows(), data, TABLE)
    assert any("a-one" in p and "fallback" in p for p in found)
    assert not any("a-two" in p for p in found)


def test_proof_must_name_an_item_that_exists():
    data = expected(x=bundle({"a-one": [7], "a-two": [0]}))
    assert any("a-one" in p and "no item 7" in p for p in cc.problems(rows(), data, TABLE))


def test_proof_of_an_unknown_row_is_a_problem():
    data = expected(x=bundle({"a-one": [1], "a-two": [1], "nope": [1]}))
    assert any("nope" in p and "unknown row" in p for p in cc.problems(rows(), data, TABLE))


def test_suppressed_item_proves_a_row():
    items = [{"index": 0, "name": "S", "status": "suppressed"}]
    data = expected(x=bundle({"a-one": [0], "a-two": [0]}, items))
    assert cc.problems(rows(), data, TABLE) == []


def test_refused_bundle_can_prove_a_row():
    data = expected(x=bundle({"a-one": [1]}))
    data["refused"] = {"bad": {"code": "c", "proves": ["a-two"]}}
    assert cc.problems(rows(), data, TABLE) == []
    data["refused"]["bad"]["proves"] = ["zzz"]
    assert any("zzz" in p and "unknown row" in p for p in cc.problems(rows(), data, TABLE))


def test_final_proof_needs_a_passing_final_check():
    failed = bundle({"a-one": ["final"], "a-two": [1]})
    failed["final_check_ok"] = False
    assert any("a-one" in p and "final check" in p for p in cc.problems(rows(), expected(x=failed), TABLE))
    assert cc.problems(rows(), expected(x=bundle({"a-one": ["final"], "a-two": [1]})), TABLE) == []


def test_summary_that_disagrees_with_the_tables_is_a_problem():
    data = expected(x=bundle({"a-one": [1], "a-two": [1]}))
    wrong = TABLE.replace("| `done` | 2 |", "| `done` | 5 |")
    assert any("summary" in p for p in cc.problems(cc.parse_rows(wrong), data, wrong))


def test_duplicate_and_missing_ids_are_problems():
    text = TABLE.replace("| a-two |", "| a-one |")
    assert any("twice" in p for p in cc.problems(cc.parse_rows(text), expected(), text))
    with pytest.raises(ValueError, match="no id"):
        cc.parse_rows(TABLE.replace("| a-two |", "|  |"))


def test_main_prints_the_count_and_fails_on_a_problem(tmp_path, capsys):
    (tmp_path / "c.md").write_text(TABLE, encoding="utf-8")
    good = tmp_path / "good.json"
    good.write_text(json.dumps(expected(x=bundle({"a-one": [1], "a-two": [1]}))), encoding="utf-8")
    assert cc.main(["--coverage", str(tmp_path / "c.md"), "--expected", str(good)]) == 0
    assert "done" in capsys.readouterr().out
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(expected()), encoding="utf-8")
    assert cc.main(["--coverage", str(tmp_path / "c.md"), "--expected", str(bad)]) == 1
    assert "a-two" in capsys.readouterr().out


def test_script_runs_from_the_command_line():
    done = subprocess.run([sys.executable, str(CORPUS / "coverage_count.py")], capture_output=True, text=True, check=False)
    assert done.stderr == ""
    assert "total" in done.stdout
    assert done.returncode == (1 if "PROBLEM" in done.stdout else 0)


def test_real_coverage_ids_are_complete_and_the_summary_matches():
    text = COVERAGE.read_text(encoding="utf-8")
    parsed = cc.parse_rows(text)
    assert len(parsed) == 182
    assert cc.count(parsed) == {k: v for k, v in cc.summary_counts(text).items() if k != "total"}
    assert len({r["id"] for r in parsed}) == 182


def real_problems():
    data = json.loads((CORPUS / "expected.json").read_text(encoding="utf-8"))
    text = COVERAGE.read_text(encoding="utf-8")
    return cc.problems(cc.parse_rows(text), data, text)


def test_real_expected_json_proves_only_known_rows():
    assert [p for p in real_problems() if "no corpus item proves" not in p] == []


def test_no_new_done_row_lacks_a_corpus_proof():
    unproved = {p.split()[0] for p in real_problems() if "no corpus item proves" in p}
    assert unproved - UNPROVED == set()
