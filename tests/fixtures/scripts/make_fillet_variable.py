"""Variable radius fillet of one top edge of a box: a start radius, an end radius and one radius between them."""
import adsk.fusion

import _runner as r
import _support as s

NAME = "fillet_variable"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "r_start", "1")
    s.user_parameter(design, "r_end", "3")
    body = s.block(design, anchor=True).bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    edge_set = inp.edgeSetInputs.addVariableRadiusEdgeSet(s.collection([s.edge_along(body, "x", y=0.0, z=1.0)]),
                                                         s.expr("r_start"), s.expr("r_end"), False)
    edge_set.setMidRadii([s.expr("2 mm")], [s.expr("0.25")])
    fillets.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
