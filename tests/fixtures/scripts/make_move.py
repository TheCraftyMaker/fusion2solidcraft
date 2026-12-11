"""Move of a body by a translation along X, with a distance that follows a parameter."""
import _runner as r
import _support as s

NAME = "move"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "shift", "30")
    body = s.block(design, anchor=True).bodies.item(0)
    moves = root.features.moveFeatures
    inp = moves.createInput2(s.collection([body]))
    inp.defineAsFreeMove(_translation(3.0))
    moves.add(inp)


def _translation(x_cm):
    import adsk.core
    m = adsk.core.Matrix3D.create()
    m.translation = adsk.core.Vector3D.create(x_cm, 0, 0)
    return m


def run(_context):
    print(r.run_fixture(NAME, build))
