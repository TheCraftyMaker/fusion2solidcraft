"""Plastic bosses over a plate. Each case is its own bundle, boss_<case>. A boss needs the Fusion Design Extension."""
import _cases
import _ribs as ribs
import _support as s
from _support import adsk, pt

EXTENT = adsk.fusion.BossHoleExtentTypes
TOP = 1.4  # cm: the height of the sketch plane, 10 mm over the plate

# The sizes that a new boss takes from the plastic rule of the design. A case sets those that it needs.
RULE_SIZES = ("draftAngle", "holeDraftAngle", "rootRadius", "tipRadius", "holeStartRadius", "holeEndRadius",
              "offsetClearance")


def boss(design, shape, points=((2.0, 1.5),), **sizes):
    """A boss from a sketch 10 mm over a plate of 40 x 30 x 4 mm. shape sets the shank and the hole of the side input."""
    s.user_parameter(design, "od", "8")
    root = design.rootComponent
    body = s.block(design, s.Rect(0, 0, s.Size(4.0), s.Size(3.0)), "4 mm").bodies.item(0)
    sketch = root.sketches.add(ribs.plane_at(root, "%s cm" % TOP))
    placed = [sketch.sketchPoints.add(pt(x, y)) for x, y in points]
    bosses = root.features.bossFeatures
    boss_input = bosses.createInput()
    boss_input.setPositionBySketchPoints(s.collection(placed))
    boss_input.participantBodies = [body]
    side = boss_input.createSideInput()
    shape(side)
    for name in RULE_SIZES:
        setattr(side, name, s.expr("0 deg" if name.endswith("Angle") else "0 mm"))
    for name, value in sizes.items():
        setattr(side, name, s.expr(value) if isinstance(value, str) else value)
    boss_input.side2 = side
    if not bosses.add(boss_input):
        raise RuntimeError("Fusion made no boss")


def simple(side):
    side.setSimple(s.expr("od"), s.expr("4 mm"))


def blank(design):
    boss(design, lambda side: side.setBlank(s.expr("od")))


def hole_through(design):
    boss(design, simple, holeExtentType=EXTENT.BossHoleThrough)


def hole_blind_full(design):
    boss(design, simple, holeExtentType=EXTENT.BossBlindFull, holeDepth="1 mm")


def hole_blind_depth(design):
    boss(design, simple, holeExtentType=EXTENT.BossBlindDepth, holeDepth="8 mm")


def two_points(design):
    boss(design, simple, points=((1.0, 1.5), (3.0, 1.5)), holeExtentType=EXTENT.BossBlindDepth, holeDepth="8 mm")


def draft(design):
    boss(design, lambda side: side.setBlank(s.expr("od")), draftAngle="2 deg")


def root_radius(design):
    boss(design, lambda side: side.setBlank(s.expr("od")), rootRadius="1 mm")


def counterbore(design):
    boss(design, lambda side: side.setCounterbore(s.expr("od"), s.expr("3 mm"), s.expr("5 mm"), s.expr("2 mm")),
         holeExtentType=EXTENT.BossHoleThrough)


CASES = [blank, hole_through, hole_blind_full, hole_blind_depth, two_points, draft, root_radius, counterbore]


def run(_context):
    _cases.run("boss", CASES)
