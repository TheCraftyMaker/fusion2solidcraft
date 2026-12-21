"""Curvature-continuous (G2) fillet of one top edge of a box."""
import adsk.fusion

import _runner as r
import _support as s

NAME = "fillet_g2"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "fillet_r", "2")
    body = s.block(design, anchor=True).bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    edge_set = inp.edgeSetInputs.addConstantRadiusEdgeSet(s.collection([s.edge_along(body, "x", y=0.0, z=1.0)]),
                                                         s.expr("fillet_r"), False)
    edge_set.continuity = adsk.fusion.SurfaceContinuityTypes.CurvatureSurfaceContinuityType
    fillets.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
