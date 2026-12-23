"""Draft from a fixed plane and from a parting line, uniform and non-uniform scale, split face and replace face.

Each case is its own design and bundle, face_tools_<case>. F2S_FACE_TOOLS_CASE names one case to run; without it, all run.
With F2S_TRACE set, _trace logs each step."""
import os

import adsk.core
import adsk.fusion

import _runner as r
import _support as s
import _trace as t

NAME = "face_tools"


def box(design):
    """A 20 x 10 x 10 mm body at the origin, driven by the standard parameters."""
    t.step("build: parameters")
    s.standard_parameters(design)
    t.step("build: box")
    return s.block(design, s.Rect(0, 0), anchor=True).bodies.item(0)


def offset_plane(root, base, distance):
    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByOffset(base, s.expr(distance))
    t.step("build: offset plane")
    return planes.add(plane_input)


def draft(root, faces, plane, setup=None):
    drafts = root.features.draftFeatures
    draft_input = drafts.createInput(faces, plane, False)
    draft_input.setSingleAngle(False, s.expr("5 deg"))
    if setup:
        setup(draft_input)
    t.step("build: add draft")
    return drafts.add(draft_input)


def parting_draft(design, pick_faces):
    """A draft of the faces that pick_faces returns, from a fixed parting line at the middle height."""
    body = box(design)
    middle = offset_plane(design.rootComponent, design.rootComponent.xYConstructionPlane, "d / 2")
    draft(design.rootComponent, pick_faces(body), middle, lambda i: i.setFixedPartingLineDraftFeatureType([middle], False))


def split(root, face, tool, setup=None):
    splits = root.features.splitFaceFeatures
    split_input = splits.createInput(s.collection([face]), tool, True)
    if setup:
        setup(split_input)
    t.step("build: add split face")
    return splits.add(split_input)


def draft_plane(design):
    for name in ("DraftFeatureTypes", "SplitFaceSplitTypes", "FixedPlaneAngleModes", "PartingLineTypes"):
        values = getattr(adsk.fusion, name)
        print(name, {k: v for k, v in vars(values).items() if not k.startswith("_")})
    root = design.rootComponent
    draft(root, [s.face_at(box(design), "x", "max")], root.xYConstructionPlane)


def scale_uniform(design):
    body = box(design)
    scales = design.rootComponent.features.scaleFeatures
    scale_input = scales.createInput(s.collection([body]), body.vertices.item(0), s.expr("1.5"))
    t.step("build: add scale")
    scales.add(scale_input)


def scale_xyz(design):
    body = box(design)
    scales = design.rootComponent.features.scaleFeatures
    scale_input = scales.createInput(s.collection([body]), body.vertices.item(0), s.expr("1"))
    scale_input.setToNonUniform(s.expr("1.5"), s.expr("1"), s.expr("2"))
    t.step("build: add scale")
    scales.add(scale_input)


def split_plane(design):
    root = design.rootComponent
    face = s.face_at(box(design), "z", "max")
    split(root, face, offset_plane(root, root.yZConstructionPlane, "10 mm"))


def split_line(design):
    root = design.rootComponent
    body = box(design)
    t.step("build: line sketch")
    sketch = root.sketches.add(root.xYConstructionPlane)
    line = sketch.sketchCurves.sketchLines.addByTwoPoints(s.pt(1, -0.5), s.pt(1, 1.5))
    split(root, s.face_at(body, "z", "max"), line, lambda i: i.setAlongVectorSplitType(root.zConstructionAxis))


def replace_face(design):
    root = design.rootComponent
    face = s.face_at(box(design), "z", "max")
    target = offset_plane(root, root.xYConstructionPlane, "15 mm")
    replaces = root.features.replaceFaceFeatures
    replace_input = replaces.createInput(s.collection([face]), False, target)
    t.step("build: add replace face")
    replaces.add(replace_input)
    print("replace face sources", [n for n in dir(adsk.fusion.ReplaceFaceFeature) if "nput" in n or "ource" in n])


def parting_one(design):
    parting_draft(design, lambda body: [s.face_at(body, "x", "max")])


def parting_all(design):
    parting_draft(design, lambda body: [f for f in body.faces if abs(f.geometry.normal.z) < 1e-6])


# The parting-line drafts come last.
CASES = [draft_plane, scale_uniform, scale_xyz, split_plane, split_line, replace_face, parting_one, parting_all]


def selected(case):
    """The case names to run: the given one, or all of them."""
    names = [build.__name__ for build in CASES]
    if not case:
        return names
    if case not in names:
        raise ValueError("unknown case %r. The cases are: %s" % (case, ", ".join(names)))
    return [case]


def run(_context):
    if os.environ.get("F2S_TRACE"):
        t.instrument(r)
    builds = {build.__name__: build for build in CASES}
    for case in selected(os.environ.get("F2S_FACE_TOOLS_CASE")):
        t.step("case: " + case)
        print(r.run_fixture(NAME + "_" + case, builds[case]))
        t.step("case done: " + case)
