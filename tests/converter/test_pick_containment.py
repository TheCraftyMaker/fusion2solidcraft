"""Face picks on bodies where several faces share a surface or an edge (police items 23, 113, 126, 187, 221 and others)."""

import math

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.face_region import INSIDE, OUTSIDE, UNKNOWN, locate
from fusion2solidcraft.picks import Unresolved, resolve_face
from scfakes import FakeSession
from test_resolve_picks import ctx_with, face


def rectangle(name, xs, ys=(0.0, 10.0), z=0.0):
    """A planar face (normal +Z) and its four straight boundary edges, each shared with a neighbour called <name>-n."""
    (x0, x1), (y0, y1) = xs, ys
    corners = [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]]
    edges = []
    for i, a in enumerate(corners):
        b = corners[(i + 1) % 4]
        edges.append({"name": f"{name}|{name}-n{i}", "start": a, "end": b, "mid": [(p + q) / 2 for p, q in zip(a, b)],
                      "length": abs(b[0] - a[0]) + abs(b[1] - a[1])})
    centroid = [(x0 + x1) / 2, (y0 + y1) / 2, z]
    plane = {"name": name, "area": (x1 - x0) * (y1 - y0), "centroid": centroid, "point": centroid,
             "plane_normal": [0.0, 0.0, 1.0], "surface_type": "plane"}
    return plane, edges


def context(*rectangles, extra_faces=(), extra_edges=()):
    faces, edges = [], []
    for plane, boundary in rectangles:
        faces.append(plane)
        edges.extend(boundary)
    faces.extend(extra_faces)
    edges.extend(extra_edges)
    for i, f in enumerate(faces):
        f["index"] = i
    for i, e in enumerate(edges):
        e["index"] = i
    session = FakeSession({"Body": {}}, {"Body": {"body": "Body", "faces": faces, "edges": edges}})
    bodies = BodyMap()
    bodies.bind("t1", "Body")
    return ctx_with(session, bodies)


def test_coplanar_face_that_lacks_the_point_does_not_block_the_pick():
    ctx = context(rectangle("A", (0, 10)), rectangle("B", (20, 25)))
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=100.0)) == pytest.approx([5, 5, 0])
    assert resolve_face(ctx, face([22, 5, 0], area_mm2=50.0)) == pytest.approx([22, 5, 0])


def test_point_inside_a_coplanar_face_of_another_size_stays_unresolved():
    ctx = context(rectangle("A", (0, 10)), rectangle("B", (20, 25)))
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([22, 5, 0], area_mm2=100.0))


def test_coplanar_face_with_a_curved_boundary_still_blocks_the_pick():
    plane, edges = rectangle("B", (20, 25))
    edges[0].update(mid=[22.5, -2.0, 0], length=6.0)
    ctx = context(rectangle("A", (0, 10)), extra_faces=[plane], extra_edges=edges)
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def square_ring(name, outer, hole):
    """A planar face with a square hole: eight straight edges, the area of the ring."""
    plane, edges = rectangle(name, (0, outer), (0, outer))
    inner = rectangle(name + "-hole", hole, hole)
    for i, e in enumerate(inner[1]):
        e["name"] = f"{name}|{name}-h{i}"
    plane["area"] = outer * outer - (hole[1] - hole[0]) ** 2
    return plane, edges + inner[1]


def test_point_in_the_hole_of_a_coplanar_face_does_not_block_the_pick():
    ring = square_ring("R", 30, (10, 20))
    ctx = context(ring, rectangle("A", (12, 18), (12, 18)))
    assert resolve_face(ctx, face([15, 15, 0], area_mm2=36.0)) == pytest.approx([15, 15, 0])


def test_point_on_the_ring_still_resolves_to_the_ring_only_by_its_own_area():
    ctx = context(square_ring("R", 30, (10, 20)), rectangle("A", (12, 18), (12, 18)))
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=800.0)) == pytest.approx([5, 5, 0])
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=36.0))


def share_edge(ctx):
    """Make the right edge of A and the left edge of B one edge, A|B."""
    edges = [e for e in ctx.topology("Body")["edges"] if e["name"] != "B|B-n3"]
    for e in edges:
        if e["name"] == "A|A-n1":
            e["name"] = "A|B"
    ctx.topology("Body")["edges"] = edges
    return ctx


def shared_edge_context(second_x1):
    return share_edge(context(rectangle("A", (0, 10)), rectangle("B", (10, second_x1))))


def test_point_on_the_shared_edge_resolves_to_a_point_inside_the_picked_face():
    p = resolve_face(shared_edge_context(14), face([10, 5, 0], area_mm2=100.0))
    assert p == pytest.approx([5, 5, 0])


def test_shared_edge_pick_of_a_face_too_thin_to_hold_a_clear_point_stays_unresolved():
    ctx = share_edge(context(rectangle("A", (0, 0.01), (0, 0.5)), rectangle("B", (0.01, 10), (0, 0.5))))
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([0.01, 0.25, 0], area_mm2=0.005))


def test_plane_pick_on_a_shared_edge_is_unresolved_when_the_body_has_a_face_without_surface_data():
    ctx = shared_edge_context(14)
    ctx.topology("Body")["faces"].append({"index": 9, "name": "S", "area": 3.0, "centroid": [50, 0, 0], "point": [50, 0, 0],
                                          "surface_type": "bspline"})
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([10, 5, 0], area_mm2=100.0))


def test_two_matching_faces_on_a_shared_edge_resolve_at_the_picked_point():
    p = resolve_face(shared_edge_context(20), face([10, 5, 0], area_mm2=100.0))
    assert p == pytest.approx([10, 5, 0])


def test_concave_face_whose_centroid_lies_outside_stays_unresolved():
    ctx = context(rectangle("B", (10, 20)))
    l_shape = [[0, 0, 0], [10, 0, 0], [10, 2, 0], [2, 2, 0], [2, 10, 0], [0, 10, 0]]
    edges = []
    for i, a in enumerate(l_shape):
        b = l_shape[(i + 1) % len(l_shape)]
        name = "L|B" if i == 0 else f"L|L-n{i}"
        edges.append({"name": name, "start": a, "end": b, "mid": [(x + y) / 2 for x, y in zip(a, b)],
                      "length": abs(b[0] - a[0]) + abs(b[1] - a[1]), "index": 100 + i})
    area = 10 * 2 + 2 * 8
    ctx.topology("Body")["faces"].append({"index": 50, "name": "L", "area": area, "centroid": [6, 6, 0], "point": [6, 6, 0],
                                          "plane_normal": [0.0, 0.0, 1.0], "surface_type": "plane"})
    ctx.topology("Body")["edges"].extend(edges)
    for e in ctx.topology("Body")["edges"]:
        if e["name"] == "B|B-n3":
            e["name"] = "L|B"
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([10, 1, 0], area_mm2=float(area)))


def test_face_whose_boundary_edges_do_not_close_is_never_judged_to_lack_the_point():
    plane, edges = rectangle("B", (20, 25))
    ctx = context(rectangle("A", (0, 10)), extra_faces=[plane], extra_edges=edges[:3] + [dict(edges[3], name="X|Y")])
    topo = ctx.topology("Body")
    assert locate(topo, plane, [5, 5, 0]) == UNKNOWN
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def test_edges_named_with_a_use_suffix_belong_to_their_face():
    plane, edges = rectangle("B", (20, 25))
    edges[1]["name"] = "B~1|B-n1"
    ctx = context(rectangle("A", (0, 10)), extra_faces=[plane], extra_edges=edges)
    assert locate(ctx.topology("Body"), plane, [22, 5, 0]) == INSIDE
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=100.0)) == pytest.approx([5, 5, 0])


def test_edge_ends_a_few_microns_apart_still_close_the_loop():
    ctx = context(rectangle("A", (0, 10)), rectangle("B", (20, 25)))
    for e in ctx.topology("Body")["edges"]:
        if e["name"] == "B|B-n1":
            e["start"] = [e["start"][0] + 0.0041, e["start"][1] - 0.0037, 0.0]
            e["length"] = math.dist(e["start"], e["end"])
    plane = [f for f in ctx.topology("Body")["faces"] if f["name"] == "B"][0]
    assert locate(ctx.topology("Body"), plane, [5, 5, 0]) == OUTSIDE
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=100.0)) == pytest.approx([5, 5, 0])


def test_edges_far_apart_do_not_close_the_loop():
    ctx = context(rectangle("A", (0, 10)), rectangle("B", (20, 25)))
    for e in ctx.topology("Body")["edges"]:
        if e["name"] == "B|B-n1":
            e["start"] = [e["start"][0] + 0.05, e["start"][1], 0.0]
            e["length"] = math.dist(e["start"], e["end"])
    plane = [f for f in ctx.topology("Body")["faces"] if f["name"] == "B"][0]
    assert locate(ctx.topology("Body"), plane, [5, 5, 0]) == UNKNOWN
