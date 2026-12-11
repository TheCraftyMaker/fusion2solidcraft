from pathlib import Path

import pytest

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr
from fusion_bundle_export.common import member
from fusion_bundle_export.export import UnhealthyDesign, check_health, export_design, export_file
from export_designs import marker_design


GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "broken_message.txt"


def test_health_gate_writes_nothing(tmp_path):
    items = [fx.timeline_item("S%d" % i, fs.sketch()) for i in range(187)]
    items.append(fx.timeline_item("Extrude42", fx.Obj("ExtrudeFeature"), state=2, message="Profile sketch is missing"))
    design = fx.FakeDesign(items)
    before = design.snapshot()
    with pytest.raises(UnhealthyDesign) as err:
        export_file(design, str(tmp_path / "x.fusion-bundle"), lambda *a: True)
    assert str(err.value) == GOLDEN.read_text(encoding="utf-8").rstrip("\n")
    assert list(tmp_path.iterdir()) == []
    assert design.snapshot() == before


def test_rolled_back_state_without_linked_features_is_unknown():
    design = fx.FakeDesign([fx.timeline_item("Extrude42", fx.Obj("ExtrudeFeature"), state=4)])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == (
        "  0  Extrude42  unknown  unknown state: Extrude42 reports health state 4 (RolledBack)")


def test_rolled_back_state_with_healthy_linked_feature_is_healthy():
    design = fr.open_design([("Extrude42", fr.linked_item("Extrude42", [fr.linked_feature()]))])
    writer = fx.FakeWriter()
    assert export_design(design, writer, lambda *a: True) is True
    item = writer.members[member("timeline.json")]["items"][0]
    assert (item["health"], item["health_message"]) == ("ok", "")
    assert item["linked_features"] == [{"name": "Extrude16", "component": "Window"}]


def test_linked_health_takes_the_worst_state_and_the_messages():
    linked = [fr.linked_feature("A", "W1", state=1, message="Rounded"), fr.linked_feature("B", "W2", state=2, message="Bad"),
              fr.linked_feature("C", "W3")]
    design = fr.open_design([("Extrude42", fr.linked_item("Extrude42", linked))])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == (
        "  0  Extrude42  error  linked feature A (W1): Rounded; linked feature B (W2): Bad")


def test_linked_warning_is_a_warning():
    design = fr.open_design([("Extrude42", fr.linked_item("Extrude42", [fr.linked_feature(state=1, message="Rounded")]))])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == "  0  Extrude42  warning  linked feature Extrude16 (Window): Rounded"


@pytest.mark.parametrize("state, health", [(1, "warning"), (2, "error")])
def test_plain_warning_and_error_states_stay(state, health):
    design = fx.FakeDesign([fx.timeline_item("Extrude1", fx.Obj("ExtrudeFeature"), state=state, message="Text")])
    with pytest.raises(UnhealthyDesign) as err:
        export_design(design, fx.FakeWriter(), lambda *a: True)
    assert str(err.value).splitlines()[-1] == "  0  Extrude1  %s  Text" % health


def test_health_gate_reads_at_end_and_restores_marker():
    items = [fr.MarkerItem("Sketch1", fs.sketch()), fr.MarkerItem("Extrude1", fx.Obj("ExtrudeFeature"))]
    design = marker_design(items, 1)
    check_health(design)
    assert design.timeline.moves == [2, 1]


def test_health_gate_reports_unknown_state_4_at_end_and_restores_marker():
    items = [fr.MarkerItem("Sketch1", fs.sketch()),
             fr.MarkerItem("Extrude42", fx.Obj("ExtrudeFeature"), state=4)]
    design = marker_design(items, 1)
    with pytest.raises(UnhealthyDesign) as err:
        check_health(design)
    assert str(err.value).splitlines()[-1] == "  1  Extrude42  unknown  unknown state: Extrude42 reports health state 4 (RolledBack)"
    assert design.timeline.moves == [2, 1]


def test_health_gate_restores_marker_when_read_raises():
    items = [fr.MarkerItem("Sketch1", fs.sketch())]
    design = marker_design(items, 0)
    del items[0].__dict__["name"]
    with pytest.raises(AttributeError):
        check_health(design)
    assert design.timeline.moves == [1, 0]
