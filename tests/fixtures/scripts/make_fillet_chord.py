"""Chord length fillet of the four vertical edges of a box, with a chord length that follows a parameter."""
import adsk.fusion

import _runner as r
import _support as s

NAME = "fillet_chord"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "chord_w", "2")
    body = s.block(design, anchor=True).bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    inp.edgeSetInputs.addChordLengthEdgeSet(s.collection([s.vertical_edges(body)[0]]), s.expr("chord_w"), True)
    fillets.add(inp)


def run(_context):
    print(r.run_fixture(NAME, build))
