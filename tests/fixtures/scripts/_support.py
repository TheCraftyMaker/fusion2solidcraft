"""Shared helpers of the fixture scripts. They run inside Fusion's Python, through tests/fixtures/export_all.py.

Each fixture is a new design in a new document. The add-in writes it to tests/fixtures/bundles, and the document is closed
without saving. The document that was active at the start is made active again at the end."""
import os
import sys

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLES = os.path.join(os.path.dirname(HERE), "bundles")
ADDIN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "addin", "FusionBundleExport")


def _load_addin_export():
    """Imports fusion_bundle_export.export from this repository's add-in folder, fresh, so an edited file is used."""
    for name in [n for n in sys.modules if n == "fusion_bundle_export" or n.startswith("fusion_bundle_export.")]:
        del sys.modules[name]
    if ADDIN not in sys.path:
        sys.path.insert(0, ADDIN)
    from fusion_bundle_export import export
    return export


def mm(value):
    return adsk.core.ValueInput.createByString("%s mm" % value)


def expr(text):
    return adsk.core.ValueInput.createByString(text)


def pt(x, y, z=0.0):
    return adsk.core.Point3D.create(x, y, z)


def new_design(app):
    """A new parametric design in a new document. The new document becomes the active one."""
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    return doc, design


def user_parameter(design, name, expression, units="mm"):
    return design.userParameters.add(name, expr(expression), units, "")


def drive(dimension, expression):
    """Makes a sketch dimension follow a parameter expression."""
    dimension.parameter.expression = expression
    return dimension


def corner_rectangle(sketch, x0, y0, width, height, width_expr=None, height_expr=None, anchor=None):
    """Axis-aligned rectangle from (x0, y0), sized in cm. Dimensions follow the expressions when given.

    With anchor set to the origin point, the lower left corner is fixed to it and the sketch is fully constrained."""
    lines = sketch.sketchCurves.sketchLines
    rect = lines.addTwoPointRectangle(pt(x0, y0), pt(x0 + width, y0 + height))
    bottom, right = rect.item(0), rect.item(1)
    if anchor is not None:
        sketch.geometricConstraints.addCoincident(bottom.startSketchPoint, anchor)
    dims = sketch.sketchDimensions
    w = dims.addDistanceDimension(bottom.startSketchPoint, bottom.endSketchPoint,
                                  adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation,
                                  pt(x0 + width / 2, y0 - 0.5))
    h = dims.addDistanceDimension(right.startSketchPoint, right.endSketchPoint,
                                  adsk.fusion.DimensionOrientations.VerticalDimensionOrientation,
                                  pt(x0 + width + 0.5, y0 + height / 2))
    if width_expr:
        drive(w, width_expr)
    if height_expr:
        drive(h, height_expr)
    return rect


def circle(sketch, cx, cy, radius, diameter_expr=None):
    c = sketch.sketchCurves.sketchCircles.addByCenterRadius(pt(cx, cy), radius)
    d = sketch.sketchDimensions.addDiameterDimension(c, pt(cx + radius * 2, cy + radius * 2))
    if diameter_expr:
        drive(d, diameter_expr)
    return c


def extrude(comp, profile, operation, extent, distance_expr, **kw):
    """One extrude. extent is 'one', 'symmetric' or 'two'. kw: second (expression for two sides), bodies."""
    inp = comp.features.extrudeFeatures.createInput(profile, operation)
    dist = expr(distance_expr)
    if extent == "one":
        inp.setDistanceExtent(False, dist)
    elif extent == "symmetric":
        inp.setSymmetricExtent(dist, kw.get("full_length", True))
    elif extent == "two":
        inp.setTwoSidesDistanceExtent(dist, expr(kw["second"]))
    if kw.get("bodies"):
        inp.participantBodies = kw["bodies"]
    return comp.features.extrudeFeatures.add(inp)


def block(design, x0=0.0, y0=0.0, width="w", height="h", depth="d", w_cm=2.0, h_cm=1.0, anchor=False):
    """A new box body on the XY plane, sized by expressions. Returns the extrude feature. Sizes in cm place its corner."""
    root = design.rootComponent
    sk = root.sketches.add(root.xYConstructionPlane)
    corner_rectangle(sk, x0, y0, w_cm, h_cm, width, height, sk.originPoint if anchor else None)
    return extrude(root, sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one", depth)


def standard_parameters(design):
    for name, value in (("w", "20"), ("h", "10"), ("d", "10")):
        user_parameter(design, name, value)


def collection(items):
    coll = adsk.core.ObjectCollection.create()
    for item in items:
        coll.add(item)
    return coll


def face_at(body, axis, side):
    """The planar face of a body that lies furthest along axis ('x', 'y' or 'z') on side 'max' or 'min'."""
    index = "xyz".index(axis)
    faces = [f for f in body.faces if f.geometry.objectType == "adsk::core::Plane"]
    key = lambda f: getattr(f.pointOnFace, axis)  # noqa: E731
    return max(faces, key=key) if side == "max" else min(faces, key=key)


def vertical_edges(body):
    """Edges of a body that run along Z."""
    found = []
    for e in body.edges:
        a, b = e.startVertex.geometry, e.endVertex.geometry
        if abs(a.x - b.x) < 1e-9 and abs(a.y - b.y) < 1e-9 and abs(a.z - b.z) > 1e-9:
            found.append(e)
    return found


def assert_healthy(design):
    bad = []
    tl = design.timeline
    for i in range(tl.count):
        item = tl.item(i)
        if item.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            bad.append("%d %s state=%s %s" % (i, item.name, item.healthState, item.errorOrWarningMessage))
    if bad:
        raise RuntimeError("fixture design is not healthy: " + "; ".join(bad))


def run_fixture(name, build, allow_broken=False, out_dir=BUNDLES):
    """Builds a design with build(design), exports it with the add-in and closes it without saving.

    Returns a one-line summary. allow_broken sets F2S_ALLOW_BROKEN for the export of a design that has a broken item."""
    app = adsk.core.Application.get()
    export = _load_addin_export()
    origin = app.activeDocument
    doc, design = new_design(app)
    previous = os.environ.get("F2S_ALLOW_BROKEN")
    try:
        build(design)
        if not allow_broken:
            assert_healthy(design)
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, name + ".fusion-bundle")
        if allow_broken:
            os.environ["F2S_ALLOW_BROKEN"] = "1"
        complete = export.export_file(design, path, lambda *a: True, app.version)
        return "%s: complete=%s items=%d bytes=%d" % (name, complete, design.timeline.count, os.path.getsize(path))
    finally:
        if previous is None:
            os.environ.pop("F2S_ALLOW_BROKEN", None)
        else:
            os.environ["F2S_ALLOW_BROKEN"] = previous
        try:
            doc.close(False)
        finally:
            if origin is not None:
                origin.activate()


def run_refusal(name, build, out_dir=BUNDLES):
    """Builds a design and runs the add-in on it without F2S_ALLOW_BROKEN. Returns the refusal message of the add-in.

    Raises when the add-in does not refuse the design or when it writes a file."""
    app = adsk.core.Application.get()
    export = _load_addin_export()
    origin = app.activeDocument
    doc, design = new_design(app)
    previous = os.environ.pop("F2S_ALLOW_BROKEN", None)
    try:
        build(design)
        path = os.path.join(out_dir, name + "-refused.fusion-bundle")
        try:
            export.export_file(design, path, lambda *a: True, app.version)
        except export.UnhealthyDesign as err:
            if os.path.exists(path):
                raise RuntimeError("the add-in refused the design but wrote " + path)
            return str(err)
        raise RuntimeError("the add-in did not refuse the design")
    finally:
        if previous is not None:
            os.environ["F2S_ALLOW_BROKEN"] = previous
        try:
            doc.close(False)
        finally:
            if origin is not None:
                origin.activate()
