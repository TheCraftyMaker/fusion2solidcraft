"""Offset Faces (Press Pull) of the top face of a box, with a distance that follows a parameter."""
import _runner as r
import _support as s

NAME = "offset_faces"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "press", "3")
    body = s.block(design, anchor=True).bodies.item(0)
    feats = root.features.offsetFacesFeatures
    inp = feats.createInput([s.face_at(body, "z", "max")], s.expr("press"))
    feats.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
