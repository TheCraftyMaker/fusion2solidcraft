import pytest

from fusion2solidcraft.convert import ConversionError
from fusion2solidcraft.report import (
    FEATURE_GEOMETRY_DIFFERS,
)
from scbundles import timeline_item
from scshapes import box_cm, box_mm
from convert_support import PLATE, TALLER, _failing, fake, plate_bundle, run


def counts_only(session, gap, edges=14):
    """SolidCraft builds the plate with `edges` edges where Fusion has 12, and inspect.compare finds `gap` mm."""

    def build(s, params):
        s.bodies[params["body_name"]] = dict(box_mm(PLATE, edges=edges), shape="sc")
        return {"created_bodies": [params["body_name"]], "changed_bodies": []}

    session.effects["solid.extrude"] = build
    session.step_bodies[b"STEP-1"] = [dict(box_mm(PLATE), shape="fusion")]
    session.deviations[("sc", "fusion")] = gap
    return session


def test_feature_check_counts_only_uses_compare(make_bundle):
    session = counts_only(fake(), 0.001)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "converted"
    assert report.items[1]["losses"] == []
    assert [w for w in report.warnings if "edges 14, Fusion 12" in w] == [
        "timeline item 1 (Extrude1): Body1: edges 14, Fusion 12"]
    (_, mine, theirs, tolerance), = session.calls("compare")[:1]
    assert (mine, tolerance) == ("Body1", 0.01) and theirs.startswith("step:")
    assert session.calls("import_step") == []


def geometry_loss_of_item_1(make_bundle, session):
    """Convert the plate. Item 1 falls back with one loss for a difference in geometry that names the edge counts.
    Returns the message of that loss."""
    report, _ = run(plate_bundle(make_bundle), session)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_GEOMETRY_DIFFERS]
    assert "edges 14, Fusion 12" in item["losses"][0].message
    return item["losses"][0].message


def test_feature_check_counts_only_fails_over_tolerance(make_bundle):
    session = counts_only(fake(), 0.5)
    message = geometry_loss_of_item_1(make_bundle, session)
    assert "deviate by up to 0.5 mm" in message
    assert session.bodies["Body1"]["shape"] == "fusion"


def test_feature_check_undecided_compare_falls_back(make_bundle):
    session = counts_only(fake(), 0.0)
    session.effects["inspect.compare"] = lambda s, params: {"identical": True}
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "could not compare" in report.items[1]["losses"][0].message


def scaled_volume(session, factor, area=1.0):
    """The plate that SolidCraft builds has its volume and area scaled by `factor` and `area`."""
    build = session.effects["solid.extrude"]

    def off(s, params):
        result = build(s, params)
        s.bodies[params["body_name"]]["volume_mm3"] *= factor
        s.bodies[params["body_name"]]["area_mm2"] *= area
        return result

    session.effects["solid.extrude"] = off
    return session


def test_small_volume_difference_passes_when_the_shape_proof_holds(make_bundle):
    session = scaled_volume(counts_only(fake(), 0.001, edges=12), 1.001)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "converted"
    assert report.items[1]["losses"] == []
    notes = [w for w in report.warnings if "volume" in w]
    assert len(notes) == 1 and notes[0].startswith("timeline item 1 (Extrude1): Body1: volume 1001 mm3, Fusion 1000 mm3")
    assert len(session.calls("compare")) == 1
    assert ("restore", "shape") in session.log


def test_small_area_difference_passes_when_the_shape_proof_holds(make_bundle):
    session = scaled_volume(counts_only(fake(), 0.001, edges=12), 1.0, area=1.005)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "converted"
    assert any("area" in w for w in report.warnings)


def test_volume_difference_fails_when_the_deviation_is_over_the_limit(make_bundle):
    session = scaled_volume(counts_only(fake(), 0.5, edges=12), 1.001)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    message = report.items[1]["losses"][0].message
    assert "volume" in message and "deviate by up to 0.5 mm" in message
    assert session.bodies["Body1"]["shape"] == "fusion"


def test_volume_difference_over_the_pairing_limit_is_not_compared(make_bundle):
    session = scaled_volume(counts_only(fake(), 0.0, edges=12), 1.05)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "volume" in report.items[1]["losses"][0].message
    assert session.calls("compare") == []


def test_volume_difference_with_another_bounding_box_is_not_compared(make_bundle):
    session = counts_only(fake(), 0.0, edges=12)
    build = session.effects["solid.extrude"]

    def moved(s, params):
        result = build(s, params)
        body = s.bodies[params["body_name"]]
        body["volume_mm3"] *= 1.001
        body["bbox"] = {"min": body["bbox"]["min"], "max": [v + 0.5 for v in body["bbox"]["max"]]}
        return result

    session.effects["solid.extrude"] = moved
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "bounding box" in report.items[1]["losses"][0].message
    assert session.calls("compare") == []


def test_feature_compare_leaves_no_bodies(make_bundle, monkeypatch):
    from fusion2solidcraft import convert as convert_module

    session = counts_only(fake(), 0.001)
    real, seen = convert_module._check, []

    def spy(ctx, before, results, expected):
        names = sorted(ctx.session.body_names())
        outcome = real(ctx, before, results, expected)
        seen.append((names, sorted(ctx.session.body_names()), outcome.ok))
        return outcome

    monkeypatch.setattr(convert_module, "_check", spy)
    run(plate_bundle(make_bundle), session)
    assert seen == [(["Body1"], ["Body1"], True)]
    assert len(session.calls("compare")) == 1
    assert ("restore", "shape") in session.log


@pytest.mark.parametrize("error_name", ["McpTimeout", "McpServerExited"])
def test_a_dead_or_hung_server_in_the_shape_compare_skips_the_restore(make_bundle, error_name):
    from fusion2solidcraft import mcp_client

    session = counts_only(fake(), 0.001)
    _failing(session, "insert_step", getattr(mcp_client, error_name)("gone"))
    with pytest.raises(ConversionError):
        run(plate_bundle(make_bundle), session)
    assert ("restore", "shape") not in session.log


def test_a_refused_shape_import_keeps_the_geometry_loss(make_bundle):
    from fusion2solidcraft.mcp_client import McpError

    session = counts_only(fake(), 0.001)
    _failing(session, "insert_step", McpError("the STEP file is refused"), lambda data, component=0: data == b"STEP-1")
    message = geometry_loss_of_item_1(make_bundle, session)
    assert "the STEP file is refused" in message
    assert ("restore", "shape") in session.log


@pytest.mark.parametrize("kind", ["RectangularPattern", "CircularPattern", "PathPattern", "Mirror"])
def test_a_copy_with_the_right_numbers_and_another_shape_falls_back(make_bundle, monkeypatch, kind):
    """A copy on the wrong side can have the volume, the area and the counts of Fusion's result."""
    from fusion2solidcraft.mappers import MAPPERS

    step = {"command": "solid.extrude", "params": {"body_name": "Body1"}}
    monkeypatch.setitem(MAPPERS, kind, lambda ctx: [step])
    copy = {"index": 0, "name": "Copy1", "type": kind, "properties": {}, "picks": []}
    bundle = make_bundle([timeline_item(0, "Copy1", kind)], features={0: copy}, results={0: [box_cm("t1", "Body1", PLATE)]},
                         steps={0: b"STEP-1"})
    report, _ = run(bundle, counts_only(fake(), 0.5, edges=12))
    assert report.items[0]["status"] == "fallback"
    assert "deviate by up to 0.5 mm" in report.items[0]["losses"][0].message


def test_an_extrude_with_the_right_numbers_and_another_shape_falls_back(make_bundle):
    """A mirrored or swapped result has the counts, volume, area and box of Fusion's result."""
    session = counts_only(fake(), 0.5, edges=12)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "deviate by up to 0.5 mm" in report.items[1]["losses"][0].message
    assert session.bodies["Body1"]["shape"] == "fusion"


def test_any_other_type_with_the_right_numbers_and_another_shape_falls_back(make_bundle, monkeypatch):
    from fusion2solidcraft.mappers import MAPPERS

    join = {"command": "solid.extrude", "params": {"body_name": "Body1", "operation": "join"}}
    monkeypatch.setitem(MAPPERS, "Mystery", lambda ctx: [join])
    session = counts_only(fake(), 0.0, edges=12)
    build = session.effects["solid.extrude"]

    def grow_with_shape(s, params):
        result = build(s, params)
        if params.get("operation") == "join":
            s.bodies["Body1"] = dict(box_mm(TALLER), shape="sc")
        return result

    session.effects["solid.extrude"] = grow_with_shape
    session.step_bodies[b"STEP-2"] = [dict(box_mm(TALLER), shape="fusion")]
    session.deviations[("sc", "fusion")] = 0.5
    report, _ = run(plate_bundle(make_bundle, second="Mystery"), session)
    assert report.items[2]["status"] == "fallback"
    assert "deviate by up to 0.5 mm" in report.items[2]["losses"][0].message


def test_an_extrude_with_the_right_numbers_and_shape_converts_after_one_compare(make_bundle):
    session = counts_only(fake(), 0.001, edges=12)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "converted"
    assert report.items[1]["losses"] == []
    assert len(session.calls("compare")) == 1
    assert ("restore", "shape") in session.log


def _mapper_that_proves_the_shape(ctx):
    ctx.shape_proven = True
    return [{"command": "solid.extrude", "params": {"body_name": "Body1"}}]


def test_a_feature_whose_mapper_proved_the_shape_is_not_compared_again(make_bundle, monkeypatch):
    from fusion2solidcraft.mappers import MAPPERS

    monkeypatch.setitem(MAPPERS, "Extrude", _mapper_that_proves_the_shape)
    session = counts_only(fake(), 0.5, edges=12)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "converted"
    assert session.calls("compare") == []


def test_a_proven_shape_does_not_skip_the_compare_when_the_counts_differ(make_bundle, monkeypatch):
    from fusion2solidcraft.mappers import MAPPERS

    monkeypatch.setitem(MAPPERS, "Extrude", _mapper_that_proves_the_shape)
    session = counts_only(fake(), 0.5, edges=14)
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert len(session.calls("compare")) == 1
