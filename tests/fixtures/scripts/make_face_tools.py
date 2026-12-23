"""Draft from a fixed plane and from a parting line, uniform and non-uniform scale, split face and replace face."""
import adsk.core
import adsk.fusion

import _runner as r
import _support as s

NAME = "face_tools"


def box(design, x, anchor=False):
    """A 20 x 10 x 10 mm body at x cm."""
    return s.block(design, s.Rect(x, 0), anchor=anchor).bodies.item(0)


def offset_plane(root, base, distance):
    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByOffset(base, s.expr(distance))
    return planes.add(plane_input)


def draft(root, faces, plane, setup=None):
    drafts = root.features.draftFeatures
    draft_input = drafts.createInput(faces, plane, False)
    draft_input.setSingleAngle(False, s.expr("5 deg"))
    if setup:
        setup(draft_input)
    return drafts.add(draft_input)


def parting_draft(root, faces, plane, label):
    """A draft from a fixed parting line at a plane. Prints why Fusion refuses it, so the other items still export."""
    try:
        draft(root, faces, plane, lambda i: i.setFixedPartingLineDraftFeatureType([plane], False))
    except RuntimeError as exc:
        print("%s: %s" % (label, exc))


def side_faces(body):
    return [f for f in body.faces if abs(f.geometry.normal.z) < 1e-6]


def split(root, face, tool, setup=None):
    splits = root.features.splitFaceFeatures
    split_input = splits.createInput(s.collection([face]), tool, True)
    if setup:
        setup(split_input)
    return splits.add(split_input)


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    for name in ("DraftFeatureTypes", "SplitFaceSplitTypes", "FixedPlaneAngleModes", "PartingLineTypes"):
        values = getattr(adsk.fusion, name)
        print(name, {k: v for k, v in vars(values).items() if not k.startswith("_")})

    draft(root, [s.face_at(box(design, 0, anchor=True), "x", "max")], root.xYConstructionPlane)

    middle = offset_plane(root, root.xYConstructionPlane, "d / 2")
    parting_draft(root, side_faces(box(design, 3)), middle, "parting draft of all walls")
    parting_draft(root, [s.face_at(box(design, 6), "x", "max")], middle, "parting draft of one wall")

    scales = root.features.scaleFeatures
    uniform = box(design, 9)
    scales.add(scales.createInput(s.collection([uniform]), uniform.vertices.item(0), s.expr("1.5")))
    stretched = box(design, 14)
    scale_input = scales.createInput(s.collection([stretched]), stretched.vertices.item(0), s.expr("1"))
    scale_input.setToNonUniform(s.expr("1.5"), s.expr("1"), s.expr("2"))
    scales.add(scale_input)

    cut_at = offset_plane(root, root.yZConstructionPlane, "210 mm")
    split(root, s.face_at(box(design, 20), "z", "max"), cut_at)

    by_line = box(design, 24)
    sketch = root.sketches.add(root.xYConstructionPlane)
    sketch.sketchCurves.sketchLines.addByTwoPoints(s.pt(25, -0.5), s.pt(25, 1.5))
    split(root, s.face_at(by_line, "z", "max"), sketch.sketchCurves.sketchLines.item(0),
          lambda i: i.setAlongVectorSplitType(root.zConstructionAxis))

    replaced = box(design, 28)
    target = offset_plane(root, root.xYConstructionPlane, "15 mm")
    replaces = root.features.replaceFaceFeatures
    replaces.add(replaces.createInput(s.collection([s.face_at(replaced, "z", "max")]), False, target))
    print("replace face sources", [n for n in dir(adsk.fusion.ReplaceFaceFeature) if "nput" in n or "ource" in n])


def run(_context):
    print(r.run_fixture(NAME, build))
