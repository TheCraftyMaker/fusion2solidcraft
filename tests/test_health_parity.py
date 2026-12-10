"""The add-in and the converter each hold a copy of the health rules and texts. This test keeps the copies equal."""
from fusion2solidcraft import bundle
from fusion_bundle_export import health


def test_broken_states_are_equal():
    assert set(health._BROKEN_STATES) == {"error", "warning", "unknown"}
    items = [{"index": i, "name": "n", "health": s} for i, s in enumerate(["ok", "error", "warning", "unknown", "x"])]
    timeline = [bundle.TimelineItem(i["index"], "n", "Extrude", i["health"], "", False, None) for i in items]
    assert [b.index for b in health.broken_items(items)] == [b.index for b in bundle._broken_items(timeline)]


def test_header_and_no_message_texts_are_equal():
    assert health._HEADER == bundle._HEADER
    assert health._NO_MESSAGE == bundle._NO_MESSAGE
    item = health.BrokenItem(1, "Fillet1", "error", "")
    assert health.broken_message([item]) == bundle.broken_message([bundle.BrokenItem(1, "Fillet1", "error", "")])
