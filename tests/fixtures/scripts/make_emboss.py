"""Emboss of a circle profile on the top face of a box, with a depth that follows a parameter."""
import _runner as r
import _support as s

NAME = "emboss"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "relief", "1")
    body = s.block(design, anchor=True).bodies.item(0)
    top = s.face_at(body, "z", "max")
    # A sketch on the face itself makes read_sketch raise on referencePlane (a BRepFace), so the sketch is on a plane.
    planes = root.constructionPlanes
    plane_input = planes.createInput()
    plane_input.setByOffset(root.xYConstructionPlane, s.expr("d"))
    sk = root.sketches.add(planes.add(plane_input))
    sk.sketchCurves.sketchCircles.addByCenterRadius(s.pt(1.0, 0.5, 0.0), 0.3)
    feats = root.features.embossFeatures
    feats.add(feats.createInput([sk.profiles.item(0)], [top], s.expr("relief")))


def run(_context):
    print(r.run_fixture(NAME, build))
