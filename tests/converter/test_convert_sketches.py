from fusion2solidcraft.report import (
    FEATURE_NOT_SUPPORTED,
    SKETCH_CONSTRAINT_DROPPED,
)
from fusion2solidcraft.session import StepFailed
from scshapes import box_cm, box_topology
from scbundles import extrude_feature, profile_pick, rect_sketch, timeline_item
from convert_support import PLATE, fake, plate_bundle, run, sketch_names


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


def test_projected_edge_with_other_ends_is_drawn_and_fixed(make_bundle):
    """The edge of Body1 at the point runs 0 to 20 mm. The Fusion curve runs 0 to 10 mm, so the projection is not Fusion's
    curve."""
    session = fake()
    session.topo["Body1"] = box_topology("Body1", PLATE)
    sketch = rect_sketch(2, w=1.0)
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [0.5, 0.0, 0.0], "body": "t1"}
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0), 2: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    run(path, session)
    last = session.calls("batch")[-1][1]
    assert "sketch.project" not in [s["command"] for s in last]
    assert {"command": "sketch.constraint.fix", "params": {"entities": ["f_l0"], "fixed": True}} in last


def test_projected_edge_with_the_same_ends_on_a_turned_plane_is_projected(make_bundle):
    """The sketch lies on the XZ plane. Its curve runs along the top front edge of Body1, from (0, 0, 5) to (20, 0, 5) mm."""
    session = fake()
    session.topo["Body1"] = box_topology("Body1", PLATE)
    sketch = rect_sketch(2)
    sketch["transform"] = [1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1]
    sketch["curves"][0]["geometry"] = {"start": [0, 0.5, 0], "end": [2, 0.5, 0]}
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [1.0, 0.0, 0.5], "body": "t1"}
    timeline = [timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, "Extrude1", "Extrude"),
                timeline_item(2, "Sketch2", "Sketch")]
    path = make_bundle(timeline, features={1: extrude_feature(1, "Extrude1")}, sketches={0: rect_sketch(0), 2: sketch},
                       results={1: [box_cm("t1", "Body1", PLATE)]}, steps={1: b"STEP-1"})
    run(path, session)
    assert "sketch.project" in [s["command"] for s in session.calls("batch")[-1][1]]


def test_projected_curve_that_does_not_resolve_is_drawn_and_fixed(make_bundle):
    session = fake()
    sketch = rect_sketch(0)
    sketch["curves"][0]["projected_from"] = {"kind": "edge", "point": [1, 0, 0], "body": "unknown-token"}
    timeline = [timeline_item(0, "Sketch1", "Sketch")]
    run(make_bundle(timeline, sketches={0: sketch}), session)
    commands = [s["command"] for s in session.calls("batch")[0][1]]
    assert "sketch.project" not in commands
    assert "sketch.constraint.fix" in commands


def test_sketch_tool_error_makes_its_extrude_fall_back(make_bundle):
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    session.fail["sketch.create"] = lambda params: McpError("invalid parameters for sketch.create")
    report, _ = run(plate_bundle(make_bundle), session)
    assert report.items[0]["status"] == "sketch"
    assert report.items[0]["losses"][0].code == FEATURE_NOT_SUPPORTED
    assert report.items[1]["status"] == "fallback"
