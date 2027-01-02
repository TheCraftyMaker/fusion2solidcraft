"""Webs in an open box and in a round cup. Each case is its own bundle, web_<case>."""
import _cases
import _ribs as ribs
import _support as s
from _ribs import Spec

HEIGHT = 1.5  # cm: the height of the sketch plane over the outside of the floor


def hollow(design, outside, inside):
    """A body of 20 mm high with walls and a floor of 3 mm. outside and inside draw the two outlines."""
    s.user_parameter(design, "t", "2")
    root = design.rootComponent
    sketch = root.sketches.add(root.xYConstructionPlane)
    outside(sketch)
    body = s.extrude(root, sketch.profiles.item(0), ribs.NEW, "one", "20 mm").bodies.item(0)
    sketch = root.sketches.add(ribs.plane_at(root, "3 mm"))
    inside(sketch)
    s.extrude(root, sketch.profiles.item(0), ribs.CUT, "one", "20 mm", bodies=[body])
    return body


def box(design):
    """An open box of 40 x 30 mm. The inside runs from x = 0.3 to 3.7 and from y = 0.3 to 2.7."""
    return hollow(design, lambda k: s.corner_rectangle(k, s.Rect(0, 0, s.Size(4.0), s.Size(3.0))),
                  lambda k: s.corner_rectangle(k, s.Rect(0.3, 0.3, s.Size(3.4), s.Size(2.4))))


def web(design, body, chains, spec=Spec()):
    root = design.rootComponent
    sketch = root.sketches.add(ribs.plane_at(root, "%s cm" % HEIGHT))
    curves = [curve for chain in chains for curve in ribs.lines(sketch, [(x, y, HEIGHT) for x, y in chain])]
    ribs.add(root.features.webFeatures, curves, body, spec)


def one_line(design, spec):
    web(design, box(design), [[(1.0, 1.5), (3.0, 1.5)]], spec)


def extended(design):
    one_line(design, Spec(extended=True))


def not_extended(design):
    one_line(design, Spec(extended=False))


def one_side(design):
    one_line(design, Spec(symmetric=False))


def distance(design):
    one_line(design, Spec(depth="5 mm"))


def cross(design):
    web(design, box(design), [[(1.0, 1.5), (3.0, 1.5)], [(2.0, 0.8), (2.0, 2.2)]])


def chain(design):
    web(design, box(design), [[(1.0, 1.0), (2.0, 1.0), (3.0, 2.0)]])


def oblique(design):
    """The line meets the walls at an angle, so each end of the web is cut to the wall."""
    web(design, box(design), [[(1.0, 1.0), (3.0, 2.0)]])


def round_cup(design):
    cup = hollow(design, lambda k: s.circle(k, 0, 0, 2.0), lambda k: s.circle(k, 0, 0, 1.7))
    web(design, cup, [[(-1.0, 0.4), (1.0, 0.4)]])


def two_in_cup(design):
    """Two webs that have other distances to the round wall."""
    cup = hollow(design, lambda k: s.circle(k, 0, 0, 2.0), lambda k: s.circle(k, 0, 0, 1.7))
    web(design, cup, [[(-1.0, 0.4), (0.6, 0.4)], [(-0.4, -0.8), (1.0, -0.8)]])


def chain_and_line(design):
    web(design, box(design), [[(1.0, 1.0), (2.0, 1.0), (3.0, 2.0)], [(1.5, 0.6), (1.5, 2.2)]])


def flipped(design):
    """The web grows up from the sketch, away from the floor."""
    one_line(design, Spec(depth="3 mm", flipped=True))


def fillet(design):
    one_line(design, Spec(fillet="1 mm"))


def draft(design):
    one_line(design, Spec(draft="2 deg"))


def draft_from_top(design):
    one_line(design, Spec(draft="2 deg", from_top=True))


# The options that need the Fusion Design Extension come last.
CASES = [extended, not_extended, one_side, distance, cross, chain, oblique, round_cup, two_in_cup, chain_and_line, flipped, fillet,
         draft, draft_from_top]


def run(_context):
    _cases.run("web", CASES)
