"""Asymmetric fillet (two distances) of one top edge of a box, with a distance that follows a parameter."""
import adsk.fusion

import _runner as r
import _support as s

NAME = "fillet_asymmetric"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "off_one", "1")
    body = s.block(design, anchor=True).bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    inp.edgeSetInputs.addAsymmetricRadiusEdgeSet(s.collection([s.edge_along(body, "x", y=0.0, z=1.0)]),
                                                 s.expr("off_one"), s.expr("3 mm"), False)
    fillets.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
