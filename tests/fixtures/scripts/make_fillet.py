"""Fillet of the four vertical edges of a box, with a radius that follows a parameter."""
import _runner as r
import _support as s

NAME = "fillet"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "fillet_r", "2")
    body = s.block(design, anchor=True).bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    inp.addConstantRadiusEdgeSet(s.collection(s.vertical_edges(body)), s.expr("fillet_r"), True)
    fillets.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
