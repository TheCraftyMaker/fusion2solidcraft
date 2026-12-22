"""Asymmetric and variable radius fillets on a vertical and a bottom edge, where the two sides of a fillet can come out
the other way round. One box for each, so that no fillet touches another."""
import _runner as r
import _support as s

NAME = "fillet_orientation"


def _box(design, x):
    return s.block(design, s.Rect(x0=x, width=s.Size(2.0), height=s.Size(1.0))).bodies.item(0)


def _asymmetric(design, edge, flipped):
    inp = design.rootComponent.features.filletFeatures.createInput()
    edge_set = inp.edgeSetInputs.addAsymmetricRadiusEdgeSet(s.collection([edge]), s.expr("1 mm"), s.expr("3 mm"), False)
    edge_set.isFlipped = flipped
    design.rootComponent.features.filletFeatures.add(inp)


def _variable(design, edge):
    inp = design.rootComponent.features.filletFeatures.createInput()
    inp.edgeSetInputs.addVariableRadiusEdgeSet(s.collection([edge]), s.expr("1 mm"), s.expr("3 mm"), False)
    design.rootComponent.features.filletFeatures.add(inp)


def build(design):
    s.standard_parameters(design)
    for n, (flipped, axis, at) in enumerate([(False, "z", {"y": 0.0}), (True, "z", {"y": 0.0}),
                                             (False, "x", {"y": 0.0, "z": 0.0}), (True, "x", {"y": 0.0, "z": 0.0})]):
        x = 3.0 * n
        body = _box(design, x)
        _asymmetric(design, s.edge_along(body, axis, **({"x": x, **at} if axis == "z" else at)), flipped)
    for n, (axis, at) in enumerate([("z", {"y": 0.0}), ("x", {"y": 0.0, "z": 0.0})]):
        x = 3.0 * (n + 4)
        body = _box(design, x)
        _variable(design, s.edge_along(body, axis, **({"x": x, **at} if axis == "z" else at)))


def run(_context):
    print(r.run_fixture(NAME, build))
