"""Shell of a box that opens the top face, with a wall thickness that follows a parameter."""
import _runner as r
import _support as s

NAME = "shell"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "wall", "2")
    body = s.block(design, anchor=True).bodies.item(0)
    shells = root.features.shellFeatures
    inp = shells.createInput(s.collection([s.face_at(body, "z", "max")]), False)
    inp.insideThickness = s.expr("wall")
    shells.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
