import pytest

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr
from fusion_bundle_export import export_results
from fusion_bundle_export.export import export_design
from fusion_bundle_export.export_features import export_features
from fusion_bundle_export.rollback import RollbackGuard


def three_features(marker=3):
    ents = [("Fillet%d" % i, fr.RolledFeature("FilletFeature", gates={"edgeSets": "before"}, edgeSets=fx.Coll([])))
            for i in range(3)]
    return fr.open_design(ents, marker)


def test_rollback_guard_restores_marker_on_exception():
    design = three_features(marker=3)
    with pytest.raises(RuntimeError):
        with RollbackGuard(design.timeline) as guard:
            guard.roll_before(1)
            assert design.timeline.markerPosition == 1
            raise RuntimeError("read failed")
    assert design.timeline.markerPosition == 3


def test_rollback_guard_restores_marker_on_stop():
    design = three_features(marker=2)
    writer = fx.FakeWriter()
    assert export_features(design, writer, lambda i, n, label: i < 1) is False
    assert design.timeline.markerPosition == 2


def test_guard_rolls_before_and_after_and_skips_no_op_moves():
    design = three_features(marker=1)
    with RollbackGuard(design.timeline) as guard:
        guard.roll_before(1)
        guard.roll_after(1)
    assert design.timeline.moves == [2, 1]


def test_results_stop_restores_marker(monkeypatch):
    monkeypatch.setattr(export_results, "new_step_exporter", fx.FakeStepExporter)
    design = three_features(marker=1)
    assert export_results.export_results(design, fx.FakeWriter(), lambda i, n, label: False) is False
    assert design.timeline.markerPosition == 1


def test_export_design_leaves_marker_where_the_user_had_it(monkeypatch):
    monkeypatch.setattr(export_results, "new_step_exporter", fx.FakeStepExporter)
    owner = fx.body()
    ext = fr.RolledFeature("ExtrudeFeature", gates={"profile": "before", "bodies": "after"},
                           profile=fx.face(owner), bodies=fx.Coll([owner]), hasTwoExtents=False)
    sk = fs.sketch("Sketch1")
    design = fr.open_design([("Sketch1", sk), ("Extrude1", ext), ("Fillet1", fx.Obj("FilletFeature", edgeSets=fx.Coll([])))],
                            marker=1)
    writer = fx.FakeWriter()
    assert export_design(design, writer, lambda *a: True) is True
    assert design.timeline.markerPosition == 1
    assert "designs/root/features/1.json" in writer.members
    assert "designs/root/results/1.json" in writer.members
