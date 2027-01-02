"""Ribs in the corner of an L-shaped bracket and against a round post. Each case is its own bundle, rib_<case>."""
import _cases
import _ribs as ribs
import _support as s
from _ribs import Spec

# The bracket: a floor of 40 x 20 x 4 mm and a wall of 4 mm that is 30 mm high, about the plane y = 0.
PROFILE = [(0, 0, 0), (4, 0, 0), (4, 0, 0.4), (0.4, 0, 0.4), (0.4, 0, 3), (0, 0, 3), (0, 0, 0)]
WALL_END, FLOOR_END = (0.4, 0, 2.4), (3.0, 0, 0.4)


def bracket(design):
    s.user_parameter(design, "t", "3")
    root = design.rootComponent
    sketch = root.sketches.add(root.xZConstructionPlane)
    ribs.lines(sketch, PROFILE)
    return s.extrude(root, sketch.profiles.item(0), ribs.NEW, "symmetric", "20 mm").bodies.item(0)


def post(design):
    """A round post of 10 mm on a plate."""
    s.user_parameter(design, "t", "3")
    root = design.rootComponent
    body = s.block(design, s.Rect(-0.8, -1.0, s.Size(4.8), s.Size(2.0)), "4 mm").bodies.item(0)
    sketch = root.sketches.add(root.xYConstructionPlane)
    s.circle(sketch, 0, 0, 0.5)
    s.extrude(root, sketch.profiles.item(0), ribs.JOIN, "one", "30 mm", bodies=[body])
    return body


INWARD = Spec(flipped=True)  # Fusion grows these ribs away from the corner unless they are flipped, whichever way the line runs.


def rib(design, body, points, spec=INWARD):
    root = design.rootComponent
    sketch = root.sketches.add(root.xZConstructionPlane)
    ribs.add(root.features.ribFeatures, ribs.lines(sketch, points), body, spec)


def diagonal(design, spec):
    rib(design, bracket(design), [WALL_END, FLOOR_END], spec)


def to_next(design):
    diagonal(design, INWARD)


def reversed_line(design):
    rib(design, bracket(design), [FLOOR_END, WALL_END])


def one_side(design):
    diagonal(design, INWARD._replace(symmetric=False))


def short(design):
    """The line stops before the wall and before the floor."""
    rib(design, bracket(design), [(1.05, 0, 1.9), (2.35, 0, 0.9)])


def distance(design):
    diagonal(design, INWARD._replace(depth="5 mm"))


def chain(design):
    rib(design, bracket(design), [(0.4, 0, 2.4), (1.2, 0, 2.0), (3.0, 0, 0.4)])


def curved(design):
    body = bracket(design)
    root = design.rootComponent
    sketch = root.sketches.add(root.xZConstructionPlane)
    ribs.add(root.features.ribFeatures, ribs.arc(sketch, WALL_END, (1.4, 0, 1.2), FLOOR_END), body, INWARD)


def round_post(design):
    rib(design, post(design), [(0.5, 0, 2.4), (3.2, 0, 0.4)])


def outward(design):
    """Not flipped, the rib grows away from the corner."""
    diagonal(design, Spec(depth="5 mm"))


def other_body(design):
    """A pin of another body stands where the rib goes. The rib passes through it."""
    body = bracket(design)
    root = design.rootComponent
    sketch = root.sketches.add(root.xYConstructionPlane)
    s.circle(sketch, 1.2, 0, 0.1)
    s.extrude(root, sketch.profiles.item(0), ribs.NEW, "one", "12 mm")
    rib(design, body, [WALL_END, FLOOR_END])


def fillet(design):
    diagonal(design, INWARD._replace(fillet="1 mm"))


def draft(design):
    diagonal(design, INWARD._replace(draft="2 deg", pull=design.rootComponent.xYConstructionPlane))


def draft_from_top(design):
    diagonal(design, INWARD._replace(draft="2 deg", pull=design.rootComponent.xYConstructionPlane, from_top=True))


# The options that need the Fusion Design Extension come last.
CASES = [to_next, reversed_line, one_side, short, distance, chain, curved, round_post, outward, other_body, fillet, draft, draft_from_top]


def run(_context):
    _cases.run("rib", CASES)
