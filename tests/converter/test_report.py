import json

import pytest

from fusion2solidcraft.report import FEATURE_GEOMETRY_DIFFERS, SKETCH_CONSTRAINT_DROPPED, Loss, Report


def test_report_counts_and_efficiency(tmp_path):
    report = Report()
    report.item(0, "Sketch1", "sketch", [Loss(SKETCH_CONSTRAINT_DROPPED, 0, "dropped", None)])
    report.item(1, "Extrude1", "converted", [])
    report.item(2, "Extrude2", "converted", [])
    report.item(3, "Fillet1", "fallback", [Loss(FEATURE_GEOMETRY_DIFFERS, 3, "volume", "solid.fillet")])
    report.final_check = {"ok": True, "reasons": []}
    assert report.counts() == {"converted": 2, "fallback": 1, "sketch": 1, "suppressed": 0}
    assert report.efficiency() == pytest.approx(2 / 4)
    path = tmp_path / "r.json"
    report.write(str(path))
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["counts"] == {"converted": 2, "fallback": 1, "sketch": 1, "suppressed": 0}
    assert data["efficiency"] == pytest.approx(0.5)
    assert data["solid_efficiency"] == pytest.approx(2 / 3)
    assert data["items"][3] == {"index": 3, "name": "Fillet1", "status": "fallback", "losses": [
        {"code": FEATURE_GEOMETRY_DIFFERS, "index": 3, "message": "volume", "suggestion": "solid.fillet"}]}
    assert data["final_check"] == {"ok": True, "reasons": []}


def test_report_refuses_unknown_status():
    with pytest.raises(ValueError):
        Report().item(0, "X", "maybe", [])


def test_empty_report_efficiency_is_zero():
    assert Report().efficiency() == 0.0
