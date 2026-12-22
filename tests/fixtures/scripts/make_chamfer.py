"""Chamfers of a 20 x 10 x 10 mm box: equal distance, two distances, distance and angle, several edge sets, corner types.

One run makes six bundles: chamfer, chamfer_two_distances, chamfer_angle, chamfer_sets, chamfer_corner and
chamfer_orientation."""
import adsk.core
import adsk.fusion

import _runner as r
import _support as s

CORNER_TYPES = adsk.fusion.ChamferCornerTypes


def _top_edges(body):
    """The four edges of the top face, in the order of the face."""
    return list(s.face_at(body, "z", "max").edges)


def _chamfers(design):
    return design.rootComponent.features.chamferFeatures


def _add(design, edge_sets, corner=None):
    """One chamfer feature. edge_sets is a list of (kind, edges, values, flipped, tangent_chain)."""
    inp = _chamfers(design).createInput2()
    sets = inp.chamferEdgeSets
    for kind, edges, values, flipped, chain in edge_sets:
        coll = s.collection(edges)
        if kind == "equal":
            sets.addEqualDistanceChamferEdgeSet(coll, s.expr(values[0]), chain)
        elif kind == "two":
            sets.addTwoDistancesChamferEdgeSet(coll, s.expr(values[0]), s.expr(values[1]), flipped, chain)
        else:
            sets.addDistanceAndAngleChamferEdgeSet(coll, s.expr(values[0]), s.expr(values[1]), flipped, chain)
    if corner is not None:
        inp.cornerType = corner
    return _chamfers(design).add(inp)


def _box(design):
    s.standard_parameters(design)
    s.user_parameter(design, "cham_d", "1")
    return s.block(design, anchor=True).bodies.item(0)


def build_equal(design):
    body = _box(design)
    edges = _top_edges(body)
    _add(design, [("equal", edges[:2], ["cham_d"], False, False)])


def build_two_distances(design):
    body = _box(design)
    edges = _top_edges(body)
    _add(design, [("two", [edges[0]], ["1 mm", "3 mm"], False, False)])
    _add(design, [("two", [edges[2]], ["1 mm", "3 mm"], True, False)])


def build_angle(design):
    body = _box(design)
    edges = _top_edges(body)
    _add(design, [("angle", [edges[0]], ["2 mm", "30 deg"], False, False)])
    _add(design, [("angle", [edges[2]], ["2 mm", "30 deg"], True, False)])


def build_sets(design):
    body = _box(design)
    edges = _top_edges(body)
    bottom = [e for e in s.face_at(body, "z", "min").edges]
    _add(design, [("equal", [edges[0]], ["1 mm"], False, False), ("two", [bottom[0]], ["1 mm", "2 mm"], False, False)])


def _corner_edges(body):
    """The three edges that meet at the vertex of the box furthest along +X, +Y and +Z."""
    corner = max(body.vertices, key=lambda v: v.geometry.x + v.geometry.y + v.geometry.z)
    return list(corner.edges)


def build_corner(design):
    body = _box(design)
    _add(design, [("equal", _corner_edges(body), ["2 mm"], False, False)], CORNER_TYPES.MiterCornerType)


def build_orientation(design):
    """Unequal distances on edges that do not touch a top face: two vertical edges and one bottom edge."""
    body = _box(design)
    vertical = [e for e in s.vertical_edges(body) if e.startVertex.geometry.x < 1e-9]
    far = max(s.face_at(body, "z", "min").edges, key=lambda e: e.pointOnEdge.x)
    _add(design, [("two", [vertical[0]], ["1 mm", "3 mm"], False, False)])
    _add(design, [("two", [vertical[1]], ["1 mm", "3 mm"], True, False)])
    _add(design, [("two", [far], ["1 mm", "2 mm"], False, False)])


def run(_context):
    for name, build in (("chamfer", build_equal), ("chamfer_two_distances", build_two_distances),
                        ("chamfer_angle", build_angle), ("chamfer_sets", build_sets), ("chamfer_corner", build_corner),
                        ("chamfer_orientation", build_orientation)):
        print(r.run_fixture(name, build))
