import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.convert import ConversionError, convert
from fusion2solidcraft.offset_check import SKETCH_GUARD
from fusion2solidcraft.report import (
    FEATURE_GEOMETRY_DIFFERS,
    FEATURE_NOT_SUPPORTED,
    SKETCH_CONSTRAINT_DROPPED,
    Report,
)
from fusion2solidcraft.session import StepFailed
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm, box_topology
from scbundles import Extent, extrude_feature, profile_pick, rect_sketch, timeline_item

PLATE = Box(0, 0, 0, 20, 10, 5)
TALLER = Box(0, 0, 0, 20, 10, 8)


def plate_bundle(make_bundle, second=None, **kwargs):
    """Sketch 0, then Extrude 1 (new body, 5 mm). `second` adds Extrude 2 (join, to 8 mm)."""
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    features = {1: extrude_feature(1, "Extrude1")}
    results = {1: [box_cm("t1", "Body1", PLATE)]}
    steps = {1: b"STEP-1"}
    if second:
        timeline.append(timeline_item(2, "Extrude2", second))
        features[2] = extrude_feature(2, "Extrude2", "Join", extent=Extent(one=("3 mm", 0.3)))
        features[2]["type"] = second
        results[2] = [box_cm("t1", "Body1", TALLER)]
        steps[2] = b"STEP-2"
    return make_bundle(timeline, features=features, sketches={0: rect_sketch(0)}, results=results, steps=steps, **kwargs)


def grow(session, params):
    """solid.extrude in the fake: a new 5 mm plate, or a join that makes it 8 mm tall."""
    if params["operation"] == "new":
        session.bodies[params["body_name"]] = box_mm(PLATE)
        return {"created_bodies": [params["body_name"]], "changed_bodies": []}
    name = "Body1"
    session.bodies[name] = box_mm(TALLER)
    return {"created_bodies": [], "changed_bodies": [name]}


def fake():
    session = FakeSession()
    session.effects["solid.extrude"] = grow
    session.step_bodies = {b"STEP-1": [box_mm(PLATE)], b"STEP-2": [box_mm(TALLER)], b"STEP-ALL": [box_mm(TALLER)]}
    return session


def run(path, session):
    report = Report()
    lines = []
    convert(load_bundle(path), session, report, lambda index, total, label: lines.append((index, total, label)))
    return report, lines


def test_loop_checkpoint_per_item(make_bundle):
    session = fake()
    report, lines = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert [i["status"] for i in report.items] == ["sketch", "converted", "converted"]
    kinds = [c[0] for c in session.log if c[0] in ("checkpoint", "batch")]
    # The sketch has no checkpoint; each feature has one just before its batch.
    assert kinds[:3] == ["batch", "checkpoint", "batch"]
    assert kinds[3:5] == ["checkpoint", "batch"]
    assert [line[0] for line in lines] == [0, 1, 2]
    assert all(line[1] == 3 for line in lines)


def test_not_mapped_goes_to_fallback(make_bundle):
    session = fake()
    report, _ = run(plate_bundle(make_bundle, second="Mystery"), session)
    item = report.items[2]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_NOT_SUPPORTED]
    assert "Mystery" in item["losses"][0].message
    assert session.calls("import_step")[0][1:] == (b"STEP-2", ["Body1"])
    assert session.bodies["Body1"]["bbox"]["max"][2] == 8


def test_check_failure_goes_to_fallback(make_bundle):
    session = fake()

    def off(session, params):
        result = grow(session, params)
        body = session.bodies[params.get("body_name") or "Body1"]
        body["volume_mm3"] *= 1.001
        return result

    session.effects["solid.extrude"] = off
    report, _ = run(plate_bundle(make_bundle), session)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_GEOMETRY_DIFFERS]
    assert "volume" in item["losses"][0].message
    assert ("restore", "item-1") in session.log
    assert session.bodies["Body1"]["volume_mm3"] == pytest.approx(1000.0)


def test_step_failure_goes_to_fallback(make_bundle):
    session = fake()
    session.fail["solid.extrude"] = lambda params: True
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert report.items[1]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert "refused by the fake" in report.items[1]["losses"][0].message


def test_suppressed_item_is_not_rebuilt(make_bundle):
    session = fake()
    timeline = [timeline_item(0, "Mystery1", "Mystery", suppressed=True)]
    report, _ = run(make_bundle(timeline, features={0: {"index": 0, "name": "Mystery1", "type": "Mystery",
                                                         "properties": {}, "picks": []}}), session)
    assert report.items[0]["status"] == "fallback"
    assert session.calls("batch") == []
    assert session.calls("checkpoint") == [("checkpoint", "final-compare")]


def test_sketch_dof_is_reported(make_bundle):
    session = fake()
    session.dof = 2
    report, _ = run(plate_bundle(make_bundle), session)
    sketch = report.items[0]
    assert sketch["status"] == "sketch"
    assert [loss.code for loss in sketch["losses"]] == [SKETCH_CONSTRAINT_DROPPED]
    assert "2 degrees of freedom" in sketch["losses"][0].message
    solve = session.calls("batch")[0][1][-1]
    assert solve == {"command": "sketch.solve", "params": {"sketch": "Sketch1"}}


def test_sketch_constraint_failure_is_dropped_and_retried(make_bundle):
    session = fake()
    sketch = rect_sketch(0)
    sketch["constraints"] = [{"type": "HorizontalConstraint", "entities": ["l0"]}]
    session.fail["sketch.constraint.horizontal"] = lambda params: True
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert [loss.code for loss in report.items[0]["losses"]] == [SKETCH_CONSTRAINT_DROPPED]
    assert len(session.calls("batch")) == 3
    assert report.items[1]["status"] == "converted"


def test_sketch_that_cannot_build_makes_its_extrude_fall_back(make_bundle):
    session = fake()
    session.fail["sketch.line"] = lambda params: True
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[0]["status"] == "sketch"
    assert report.items[0]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert report.items[1]["status"] == "fallback"
    assert "sketch (timeline index 0)" in report.items[1]["losses"][0].message


def sketch_names(session):
    return [step["params"]["name"] for _, steps in session.calls("batch") for step in steps if step["command"] == "sketch.create"]


def test_duplicate_sketch_names_stay_unique(make_bundle):
    """The second `Sketch1` takes the next free `(n)` name: `Sketch1 (2)` is the third sketch's own name. Its extrude uses it."""
    session = fake()
    names = ["Sketch1", "Sketch1", "Sketch1 (2)"]
    timeline = [timeline_item(i, n, "Sketch") for i, n in enumerate(names)] + [timeline_item(3, "Extrude1", "Extrude")]
    sketches = {i: rect_sketch(i, name=n) for i, n in enumerate(names)}
    path = make_bundle(timeline, features={3: extrude_feature(3, "Extrude1", picks=[profile_pick(sketch=1)])}, sketches=sketches,
                       results={3: [box_cm("t1", "Body1", PLATE)]}, steps={3: b"STEP-1"})
    report, _ = run(path, session)
    assert sketch_names(session) == ["Sketch1", "Sketch1 (3)", "Sketch1 (2)"]
    assert [i["status"] for i in report.items] == ["sketch", "sketch", "sketch", "converted"]
    assert session.calls("batch")[-1][1][0]["params"]["sketch"] == "Sketch1 (3)"
    assert any("Sketch1 (3)" in w for w in report.warnings)


def test_sketch_name_that_solidcraft_already_uses_is_renamed(make_bundle):
    """SolidCraft names the sketch that an extrude of a body face makes `Sketch<n>`, so a later Fusion sketch can clash."""
    session = fake()
    session.fail["sketch.create"] = lambda params: (
        StepFailed(0, "another feature is called `Sketch1`") if params["name"] == "Sketch1" else None)
    report, _ = run(plate_bundle(make_bundle), session)
    assert sketch_names(session) == ["Sketch1", "Sketch1 (2)"]
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    assert session.calls("batch")[-1][1][0]["params"]["sketch"] == "Sketch1 (2)"
    assert any("Sketch1 (2)" in w for w in report.warnings)


def test_projected_edge_names_its_body(make_bundle):
    """An edge that lies on two bodies needs `body`: the body map gives the SolidCraft name of the source body."""
    session = fake()
    session.topo["Body1"] = box_topology("Body1", PLATE)
    sketch = rect_sketch(2)
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [1.0, 0.0, 0.0], "body": "t1"}
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0), 2: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    run(path, session)
    project = [s for _, steps in session.calls("batch") for s in steps if s["command"] == "sketch.project"]
    assert [p["params"]["ref"] for p in project] == [{"edge": [10.0, 0.0, 0.0], "body": "Body1"}]


def test_offset_that_solidcraft_refuses_keeps_the_sketch(make_bundle):
    """The sketch is built again with the offset curves drawn as they are, so the extrude that uses it still converts."""
    session = fake()
    session.fail["sketch.offset"] = lambda params: True
    sketch = rect_sketch(0)
    sketch["curves"].append({"id": "o0", "type": "SketchLine", "construction": False, "reference": False,
                             "geometry": {"start": [0, 0.3, 0], "end": [2, 0.3, 0]}, "projected_from": None})
    sketch["constraints"] = [{"type": "Offset", "entities": ["l0", "o0"]}]
    sketch["dimensions"] = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    assert [loss.code for loss in report.items[0]["losses"]] == [SKETCH_CONSTRAINT_DROPPED]
    assert [s["command"] for s in session.calls("batch")[-2][1]].count("sketch.offset") == 0
    assert ("restore", SKETCH_GUARD) in session.log and ("forget", SKETCH_GUARD) not in session.log


def three_side_offset_bundle(make_bundle):
    """Sketch 0: a rectangle whose sides l0, l1 and l2 have an inner copy (o0, o1, o2), as Fusion records an offset of
    3 sides. Extrude 1 uses it."""
    sketch = rect_sketch(0)
    inner = [[[0, 0.3, 0], [2, 0.3, 0]], [[1.7, 0.3, 0], [1.7, 1, 0]], [[2, 0.7, 0], [0, 0.7, 0]]]
    for i, (a, b) in enumerate(inner):
        sketch["curves"].append({"id": "o%d" % i, "type": "SketchLine", "construction": False, "reference": False,
                                 "geometry": {"start": a, "end": b}, "projected_from": None})
    sketch["constraints"] = [{"type": "Offset", "entities": ["l0", "l1", "l2", "o0", "o1", "o2"]}]
    sketch["dimensions"] = [{"type": "OffsetCurves", "entities": [], "expression": "3 mm", "value": 0.3}]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})


def offset_made(curves):
    return lambda session, params: {"created": {"curves": curves}}


def test_offset_that_makes_other_curves_than_fusion_recorded_is_drawn_as_recorded(make_bundle):
    """Fusion has 3 offset curves and SolidCraft made 4: the sketch is built again without the offset."""
    session = fake()
    session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3", "l4"])
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert [i["status"] for i in report.items] == ["sketch", "converted"]
    losses = report.items[0]["losses"]
    assert [l.code for l in losses] == [SKETCH_CONSTRAINT_DROPPED]
    assert "made 4 curves" in losses[0].message and "recorded 3" in losses[0].message
    batches = [[s["command"] for s in steps] for _, steps in session.calls("batch")]
    sketch_batches = [b for b in batches if "sketch.create" in b]
    assert [b.count("sketch.offset") for b in sketch_batches] == [1, 0]
    assert session._snapshots == {}


def test_offset_that_makes_the_recorded_number_of_curves_is_kept(make_bundle):
    session = fake()
    session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3"])
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert report.items[0]["losses"] == []
    assert sum("sketch.offset" in [s["command"] for s in steps] for _, steps in session.calls("batch")) == 1
    assert session._snapshots == {}


def _sketch_build_fails_on_retry(monkeypatch):
    from fusion2solidcraft import sketch_run as convert_module

    real, calls = convert_module.sketch_build, []

    def build(*args, **kwargs):
        calls.append(1)
        if len(calls) > 1:
            raise RuntimeError("broken retry")
        return real(*args, **kwargs)

    monkeypatch.setattr(convert_module, "sketch_build", build)


@pytest.mark.parametrize("retry", ["wrong-count", "refused-offset", "rename"])
def test_a_failed_retry_build_loses_only_the_sketch(make_bundle, monkeypatch, retry):
    session = fake()
    if retry == "wrong-count":
        session.effects["sketch.offset"] = offset_made(["l1", "l2", "l3", "l4"])
    elif retry == "refused-offset":
        session.fail["sketch.offset"] = lambda params: True
    else:
        session.fail["sketch.create"] = lambda params: StepFailed(0, "another feature is called `Sketch1`")
    _sketch_build_fails_on_retry(monkeypatch)
    report, _ = run(three_side_offset_bundle(make_bundle), session)
    assert report.items[0]["status"] == "sketch"
    assert report.items[0]["losses"][-1].code == FEATURE_NOT_SUPPORTED
    assert "broken retry" in report.items[0]["losses"][-1].message
    assert report.items[1]["status"] == "fallback"


def test_sketch_without_offset_makes_no_checkpoint(make_bundle):
    session = fake()
    run(make_bundle([timeline_item(0, "Sketch1", "Sketch")], sketches={0: rect_sketch(0)}), session)
    assert SKETCH_GUARD not in [c[1] for c in session.calls("checkpoint")]


def test_projected_curve_that_does_not_resolve_is_drawn_and_fixed(make_bundle):
    session = fake()
    sketch = rect_sketch(0)
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [1, 0, 0], "body": "unknown-token"}
    timeline = [timeline_item(0, "Sketch1", "Sketch")]
    run(make_bundle(timeline, sketches={0: sketch}), session)
    commands = [s["command"] for s in session.calls("batch")[0][1]]
    assert "sketch.project" not in commands
    assert "sketch.constraint.fix" in commands


def test_server_exit_names_the_item(make_bundle):
    session = fake()
    session.exit_on_batch = 2
    with pytest.raises(ConversionError) as err:
        run(plate_bundle(make_bundle), session)
    assert err.value.index == 1
    assert "timeline item 1 (Extrude1)" in str(err.value)


def test_final_compare_with_export_step(make_bundle):
    session = fake()
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("insert_step") == [("insert_step", b"STEP-ALL")]
    assert session.calls("measure")[-1] == ("measure", ["step:1"])
    assert session.log[-1] == ("restore", "final-compare")
    assert list(session.bodies) == ["Body1"]


def test_final_compare_reports_a_difference(make_bundle):
    session = fake()
    session.step_bodies[b"STEP-ALL"] = [box_mm(Box(0, 0, 0, 20, 10, 9))]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert report.final_check["reasons"]


def test_final_compare_body_count_mismatch(make_bundle):
    session = fake()
    session.step_bodies[b"STEP-ALL"] = [box_mm(TALLER), box_mm(PLATE)]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert "body count" in report.final_check["reasons"][0]
    assert list(session.bodies) == ["Body1"]


def test_final_compare_body_count_mismatch_names_the_bodies(make_bundle):
    """As in the police station design: SolidCraft has the body Chassis, and export.step leaves it out."""
    export = b"#10=MANIFOLD_SOLID_BREP('Body1',#11);\n#20=MANIFOLD_SOLID_BREP('Fusion''s body',#21);\n"
    session = fake()
    session.step_bodies[export] = [box_mm(TALLER), box_mm(PLATE)]
    session.bodies["Chassis"] = box_mm(PLATE)
    session.bodies["Extra"] = box_mm(PLATE)
    report, _ = run(plate_bundle(make_bundle, second="Extrude", export=export), session)
    assert report.final_check == {"ok": False, "reasons": [
        "body count 3 in SolidCraft, 2 in export.step; only in SolidCraft: Chassis, Extra; "
        "only in export.step: Fusion's body"]}


GONE_RULE_OFF = ("components.json does not list the bodies of each component, so the fallback does not remove "
                 "picked bodies that Fusion no longer has: that rule is off")


def test_report_warns_when_components_list_no_bodies(make_bundle):
    report, _ = run(plate_bundle(make_bundle), fake())
    assert report.warnings == [GONE_RULE_OFF]
    assert report.to_json()["warnings"] == [GONE_RULE_OFF]


def test_report_has_no_warning_when_components_list_their_bodies(make_bundle):
    components = [{"id": "c1", "name": "Body", "bodies": [{"token": "t1", "name": "Body1"}]}]
    report, _ = run(plate_bundle(make_bundle, components=components), fake())
    assert report.warnings == []
    assert report.to_json()["warnings"] == []


def test_mapper_crash_falls_back_and_names_the_exception(make_bundle, monkeypatch):
    from fusion2solidcraft.mappers import MAPPERS

    def broken(ctx):
        return {}["missing"]

    monkeypatch.setitem(MAPPERS, "Mystery", broken)
    session = fake()
    report, _ = run(plate_bundle(make_bundle, second="Mystery"), session)
    item = report.items[2]
    assert item["status"] == "fallback"
    assert item["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert "KeyError" in item["losses"][0].message


def test_extrude_with_null_taper_falls_back(make_bundle):
    session = fake()
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    feature = extrude_feature(1, "Extrude1", taper_angle_one=None)
    path = make_bundle(timeline, features={1: feature}, sketches={0: rect_sketch(0)},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert report.items[1]["status"] == "fallback"
    assert report.items[1]["losses"][0].code == FEATURE_NOT_SUPPORTED


def test_check_crash_falls_back(make_bundle):
    session = fake()
    bad = box_cm("t1", "Body1", PLATE)
    bad["bbox_cm"] = [0, 0, 0, 2, 1]
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude")]
    session.step_bodies[b"STEP-1"] = [box_mm(PLATE)]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0)},
                       results={1: [bad]}, steps={1: b"STEP-1"})
    report, _ = run(path, session)
    assert report.items[1]["status"] == "fallback"
    assert "ValueError" in report.items[1]["losses"][0].message


def test_server_exit_in_mapper_is_fatal(make_bundle, monkeypatch):
    from fusion2solidcraft.mappers import MAPPERS
    from fusion2solidcraft.mcp_client import McpServerExited

    def gone(ctx):
        raise McpServerExited("the MCP server exited")

    monkeypatch.setitem(MAPPERS, "Mystery", gone)
    with pytest.raises(ConversionError) as err:
        run(plate_bundle(make_bundle, second="Mystery"), fake())
    assert err.value.index == 2


def test_sketch_tool_error_makes_its_extrude_fall_back(make_bundle):
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    session.fail["sketch.create"] = lambda params: McpError("invalid parameters for sketch.create")
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[0]["status"] == "sketch"
    assert report.items[0]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert report.items[1]["status"] == "fallback"


def test_converted_item_forgets_its_checkpoint_and_measures_only_touched_bodies(make_bundle):
    session = fake()
    session.bodies["Elsewhere"] = box_mm(Box(100, 0, 0, 101, 1, 1))
    run(plate_bundle(make_bundle, second="Extrude"), session)
    assert ("forget", "item-1") in session.log and ("forget", "item-2") in session.log
    measures = [c[1] for c in session.calls("measure")]
    assert ["Body1"] in measures
    assert all(m is None or "Elsewhere" not in m for m in measures[:2])


def test_final_restore_error_does_not_hide_the_first_error(make_bundle):
    from fusion2solidcraft.mcp_client import McpServerExited

    session = fake()
    path = plate_bundle(make_bundle)
    session.import_error = McpServerExited("the MCP server exited during the import")

    def restore_fails(name, original=session.restore):
        if name == "final-compare":
            raise RuntimeError("restore failed too")
        return original(name)

    session.restore = restore_fails
    with pytest.raises(ConversionError) as err:
        run(path, session)
    assert "during the import" in str(err.value)


def _failing(session, method, error, when=lambda *args: True):
    original = getattr(session, method)

    def wrapper(*args, **kwargs):
        if when(*args):
            raise error
        return original(*args, **kwargs)

    setattr(session, method, wrapper)


@pytest.mark.parametrize("where", ["measure-all", "checkpoint", "measure-created"])
def test_a_solidcraft_error_in_the_final_compare_keeps_the_conversion(make_bundle, where):
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    if where == "measure-all":
        _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is None)
    elif where == "checkpoint":
        _failing(session, "checkpoint", McpError("boom"), lambda name: name == "final-compare")
    else:
        _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is not None and bodies[0].startswith("step:"))
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check == {"ok": False, "reasons": ["the final compare could not run: boom"]}
    assert [i["status"] for i in report.items] == ["sketch", "converted", "converted"]
    assert list(session.bodies) == ["Body1"]


def test_bad_measure_data_in_the_final_compare_keeps_the_conversion_and_restores(make_bundle):
    session = fake()
    original = session.measure

    def measure(bodies=None):
        reply = original(bodies)
        if bodies and bodies[0].startswith("step:"):
            reply["bodies"][0]["bbox"] = [0, 0, 0]
        return reply

    session.measure = measure
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert report.final_check["reasons"][0].startswith("the final compare could not run: ValueError")
    assert session.log[-1] == ("restore", "final-compare")
    assert list(session.bodies) == ["Body1"]


@pytest.mark.parametrize("error_name", ["McpTimeout", "McpServerExited"])
def test_a_timeout_or_exit_in_the_final_compare_stays_fatal(make_bundle, error_name):
    from fusion2solidcraft import mcp_client

    session = fake()
    _failing(session, "measure", getattr(mcp_client, error_name)("gone"), lambda bodies=None: bodies is None)
    with pytest.raises(ConversionError):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_a_failed_restore_after_a_final_compare_error_stops_the_conversion(make_bundle):
    """The design may still hold the bodies of export.step, so it cannot be saved as it is."""
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is not None and bodies[0].startswith("step:"))
    _failing(session, "restore", McpError("no restore"), lambda name: name == "final-compare")
    with pytest.raises(ConversionError, match="no restore"):
        run(plate_bundle(make_bundle, second="Extrude"), session)


# --- shape compare in the per-feature check -------------------------------------------------------------------------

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


def test_feature_check_counts_only_fails_over_tolerance(make_bundle):
    session = counts_only(fake(), 0.5)
    report, _ = run(plate_bundle(make_bundle), session)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_GEOMETRY_DIFFERS]
    assert "edges 14, Fusion 12" in item["losses"][0].message
    assert "deviate by up to 0.5 mm" in item["losses"][0].message
    assert session.bodies["Body1"]["shape"] == "fusion"


def test_feature_check_undecided_compare_falls_back(make_bundle):
    session = counts_only(fake(), 0.0)
    session.effects["inspect.compare"] = lambda s, params: {"identical": True}
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "could not compare" in report.items[1]["losses"][0].message


def test_feature_compare_runs_only_when_counts_are_the_only_difference(make_bundle):
    session = counts_only(fake(), 0.0)
    build = session.effects["solid.extrude"]

    def off(s, params):
        result = build(s, params)
        s.bodies[params["body_name"]]["volume_mm3"] *= 1.001
        return result

    session.effects["solid.extrude"] = off
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[1]["status"] == "fallback"
    assert "volume" in report.items[1]["losses"][0].message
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
    report, _ = run(plate_bundle(make_bundle), session)
    item = report.items[1]
    assert item["status"] == "fallback"
    assert [loss.code for loss in item["losses"]] == [FEATURE_GEOMETRY_DIFFERS]
    assert "edges 14, Fusion 12" in item["losses"][0].message
    assert "the STEP file is refused" in item["losses"][0].message
    assert ("restore", "shape") in session.log


def split_arc_bundle(make_bundle, sketch_name="Sketch1"):
    """Sketch 0 (a rectangle), Extrude1, Sketch 2 with an arc c9, and a split of Body1 by that arc."""
    arc = {"id": "c9", "type": "SketchArc", "construction": False, "reference": False, "projected_from": None,
           "geometry": {"center": [1, 0, 0], "normal": [0, 0, 1], "reference_vector": [1, 0, 0], "radius": 1.0,
                        "start_angle": 0.0, "end_angle": 1.0, "start": [2, 0, 0], "end": [1.5, 0.8, 0]}}
    sketch = rect_sketch(2, name=sketch_name)
    sketch["curves"].append(arc)
    split = {"index": 3, "name": "Split1", "type": "SplitBody", "properties": {"is_splitting_tool_extended": True},
             "picks": [{"kind": "body", "token": "t1", "name": "Body1", "component": "Body", "role": "bodies"},
                       {"kind": "sketch_curve", "sketch_index": 2, "curve_id": "c9", "point": [1.5, 0.8, 0], "role": "tool"}]}
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, sketch_name, "Sketch"), timeline_item(3, "Split1", "SplitBody")]
    return make_bundle(timeline, features={1: extrude_feature(1, "Extrude1"), 3: split},
                       sketches={0: rect_sketch(0), 2: sketch}, results={1: [box_cm("t1", "Body1", PLATE)]},
                       steps={1: b"STEP-1", 3: b"STEP-1"})


def split_steps(session):
    return [s for _, steps in session.calls("batch") for s in steps if s["command"] == "solid.split_body"]


def test_split_by_arc_sends_the_feature_id_of_its_sketch(make_bundle):
    """Sketch 0 gets feature id 4 and sketch 2 feature id 9: the split names sketch 2 by its integer id."""
    session = fake()
    ids = iter([4, 9])
    session.effects["sketch.create"] = lambda s, params: {"sketch": next(ids)}
    report, _ = run(split_arc_bundle(make_bundle), session)
    (step,) = split_steps(session)
    assert step["params"]["sketch"] == 9 and step["params"]["line"] == "f_c9"
    assert report.items[3]["status"] == "converted", report.items[3]


def test_split_by_arc_uses_the_sketch_after_a_rename_retry(make_bundle):
    """SolidCraft refuses the first name of sketch 2, so it is built again under `Sketch2 (2)`: the split names that build."""
    session = fake()
    refused = []

    def clash(params):
        if params["name"] == "Sketch2" and not refused:
            refused.append(params["name"])
            return StepFailed(0, "another feature is called `Sketch2`")

    session.fail["sketch.create"] = clash
    ids = iter([4, 9])
    session.effects["sketch.create"] = lambda s, params: {"sketch": next(ids)}
    run(split_arc_bundle(make_bundle, "Sketch2"), session)
    assert refused and sketch_names(session) == ["Sketch1", "Sketch2", "Sketch2 (2)"]
    (step,) = split_steps(session)
    assert step["params"]["sketch"] == 9


def test_split_by_arc_of_a_sketch_that_did_not_build_falls_back(make_bundle):
    session = fake()
    session.fail["sketch.arc.center_point"] = lambda params: True
    report, _ = run(split_arc_bundle(make_bundle), session)
    assert report.items[2]["status"] == "sketch" and report.items[2]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert report.items[3]["status"] == "fallback" and split_steps(session) == []
