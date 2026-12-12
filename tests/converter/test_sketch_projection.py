from fusion2solidcraft.sketches import sketch_build, sketch_steps
from sketch_records import PMAP, commands, curve, sketch


def test_projected_curve_uses_sketch_project():
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True,
                    projected_from={"kind": "edge", "point": [0.5, 0, 0.1], "body": "tok", "token": "t"})]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert steps[1] == {"command": "sketch.project", "params": {"ref": {"edge": [5.0, 0.0, 1.0]}}}
    assert "sketch.constraint.fix" not in commands(steps)


def test_projected_curve_fixed_when_source_unresolved():
    curves = [
        curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True, projected_from=None),
        curve("q", "SketchCircle", {"center": [1, 1, 0], "radius": 0.5}, projected_from={"kind": "face", "point": [1], "body": None}),
    ]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps)[1:] == [
        "sketch.line",
        "sketch.constraint.fix",
        "sketch.circle.center",
        "sketch.constraint.fix",
        "sketch.finish",
    ]
    assert steps[2]["params"] == {"entities": ["f_p"], "fixed": True}
    assert steps[4]["params"] == {"entities": ["c1"], "fixed": True}


def test_curve_map_leaves_out_projected_curves():
    source = {"kind": "edge", "point": [0.5, 0, 0], "body": None}
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True, projected_from=source),
              curve("q", "SketchLine", {"start": [0, 1, 0], "end": [1, 1, 0]})]
    steps, _, ids = sketch_build(2, sketch(curves), PMAP)
    assert "sketch.project" in commands(steps) and ids == {"q": "f_q"}


def test_only_edge_sources_are_projected_once():
    def line(cid, source, y=0):
        return curve(cid, "SketchLine", {"start": [0, y, 0], "end": [1, y, 0]}, reference=True, projected_from=source)

    edge = {"kind": "edge", "point": [0.5, 0, 0], "body": None}
    curves = [
        line("a", edge),
        line("b", dict(edge)),
        line("c", {"kind": "face", "point": [0.5, 1, 0], "body": None}, y=1),
        line("d", {"kind": "vertex", "point": [0, 2, 0], "body": None}, y=2),
    ]
    steps, losses = sketch_steps(2, sketch(curves), PMAP)
    assert losses == []
    assert commands(steps)[1:] == [
        "sketch.project",
        "sketch.line", "sketch.constraint.fix",
        "sketch.line", "sketch.constraint.fix",
        "sketch.line", "sketch.constraint.fix",
        "sketch.finish",
    ]


def test_projected_curve_names_its_body_from_the_body_map():
    curves = [curve("p", "SketchLine", {"start": [0, 0, 0], "end": [1, 0, 0]}, reference=True,
                    projected_from={"kind": "edge", "point": [0.5, 0, 0.1], "body": "tok"})]
    steps, losses = sketch_steps(2, sketch(curves), PMAP, {"tok": "Window"}.get)
    assert losses == []
    assert steps[1]["params"] == {"ref": {"edge": [5.0, 0.0, 1.0], "body": "Window"}}
