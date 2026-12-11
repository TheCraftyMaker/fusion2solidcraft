"""A design with broken items, for the health gate: an extrude whose profile sketch curves were deleted (Fusion reports
a warning) and a fillet whose radius is too big (Fusion reports an error).

The add-in refuses such a design, so this fixture is exported with F2S_ALLOW_BROKEN=1. The converter must refuse the
bundle as fusion/bundle.unhealthy. refuse() runs the add-in without the flag and prints its message."""
import _runner as r
import _support as s

NAME = "broken"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "edge_r", "1")
    extrude = s.block(design, anchor=True)
    body = extrude.bodies.item(0)
    fillets = root.features.filletFeatures
    inp = fillets.createInput()
    inp.addConstantRadiusEdgeSet(s.collection(s.vertical_edges(body)), s.expr("edge_r"), True)
    fillets.add(inp)
    sketch = extrude.profile.parentSketch
    for curve in list(sketch.sketchCurves):
        curve.deleteMe()
    design.userParameters.itemByName("edge_r").expression = "100 mm"


def run(_context):
    print(r.run_fixture(NAME, build, allow_broken=True))


def refuse(_context):
    print(r.run_refusal(NAME, build))
