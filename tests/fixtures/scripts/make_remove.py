"""Remove of a body."""
import _support as s

NAME = "remove"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.block(design, anchor=True)
    spare = s.block(design, 4, 0).bodies.item(0)
    root.features.removeFeatures.add(spare)


def run(_context):
    print(s.run_fixture(NAME, build))
