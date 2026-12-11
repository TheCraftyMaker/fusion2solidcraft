"""Split Body by a tool body and by a sketch curve."""
import _runner as r
import _support as s

NAME = "split_body"


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    a = s.block(design, anchor=True).bodies.item(0)
    tool = s.block(design, s.Rect(0.8, -0.5, s.Size(0.4, "4 mm"), s.Size(2.0, "20 mm")), "30 mm").bodies.item(0)
    splits = root.features.splitBodyFeatures
    splits.add(splits.createInput(a, tool, True))

    c = s.block(design, s.Rect(4, 0)).bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    line = sk.sketchCurves.sketchLines.addByTwoPoints(s.pt(5, -0.5), s.pt(5, 1.5))
    splits.add(splits.createInput(c, line, True))


def run(_context):
    print(r.run_fixture(NAME, build))
