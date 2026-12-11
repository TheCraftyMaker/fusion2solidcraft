"""Copy/Paste Body of a box."""
import _runner as r
import _support as s

NAME = "copy_paste_body"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    body = s.block(design, anchor=True).bodies.item(0)
    root.features.copyPasteBodies.add(body)


def run(_context):
    print(r.run_fixture(NAME, build))
