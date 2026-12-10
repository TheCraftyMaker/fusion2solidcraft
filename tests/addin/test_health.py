from pathlib import Path

from fusion_bundle_export.health import BrokenItem, broken_items, broken_message

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"


def test_broken_items_lists_error_and_warning():
    items = [
        {"index": 0, "name": "Sketch1", "health": "ok", "health_message": ""},
        {"index": 1, "name": "Fillet1", "health": "warning", "health_message": "Rounded to fit"},
        {"index": 2, "name": "Extrude1", "health": "error", "health_message": "Profile sketch is missing"},
    ]
    broken = broken_items(items)
    assert [(b.index, b.name, b.health) for b in broken] == [(1, "Fillet1", "warning"), (2, "Extrude1", "error")]
    assert broken[1].message == "Profile sketch is missing"


def test_broken_items_empty_when_all_ok():
    assert broken_items([{"index": 0, "name": "S", "health": "ok", "health_message": ""}]) == []


def test_broken_message_matches_golden():
    message = broken_message([BrokenItem(187, "Extrude42", "error", "Profile sketch is missing")])
    assert message == GOLDEN.read_text(encoding="utf-8").rstrip("\n")


def test_broken_message_marks_empty_fusion_text():
    message = broken_message([BrokenItem(187, "Extrude42", "error", "")])
    assert message.splitlines()[-1] == "  187  Extrude42  error  (no message from Fusion)"
