"""Planar faces with circular edges, judged with inspect.face_kernel_info (SolidCraft 0.63): police items 23 and the like."""

import math

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.face_region import UNKNOWN, locate
from fusion2solidcraft.mcp_client import McpError, McpTimeout
from fusion2solidcraft.picks import Unresolved, resolve_face
from scfakes import FakeSession
from test_pick_containment import rectangle
from test_resolve_picks import ctx_with, face


class KernelSession(FakeSession):
    """A FakeSession that answers inspect.face_kernel_info from `infos`, by face name."""

    def __init__(self, faces, edges, infos):
        super().__init__({"Body": {}}, {"Body": {"body": "Body", "faces": faces, "edges": edges}})
        self.infos = infos

    def face_kernel_info(self, body, index):
        name = self.topo[body]["faces"][index]["name"]
        if name not in self.infos:
            raise McpError("no such command")
        return self.infos[name]


def d_shape(name="B", centre_x=25.0, radius=5.0):
    """A planar face (z = 0): a straight base and a half circle over it."""
    x0, x1 = centre_x - radius, centre_x + radius
    plane = {"name": name, "area": math.pi * radius ** 2 / 2, "centroid": [centre_x, 2.0, 0.0], "point": [centre_x, 2.0, 0.0],
             "plane_normal": [0.0, 0.0, 1.0], "surface_type": "plane"}
    base = {"name": f"{name}|{name}-n0", "start": [x0, 0, 0], "end": [x1, 0, 0], "mid": [centre_x, 0, 0], "length": 2 * radius}
    arc = {"name": f"{name}|{name}-n1", "start": [x1, 0, 0], "end": [x0, 0, 0], "mid": [centre_x, radius, 0],
           "length": math.pi * radius}
    info = {"kind": "plane", "edges": 2, "loops": 1, "edge_curves": [{"curve": "line", "count": 1}, {"curve": "circle", "count": 1}]}
    return plane, [base, arc], info


def session_with(shapes, infos):
    faces, edges = [], []
    for plane, boundary in shapes:
        faces.append(plane)
        edges.extend(boundary)
    for i, f in enumerate(faces):
        f["index"] = i
    for i, e in enumerate(edges):
        e["index"] = i
    session = KernelSession(faces, edges, infos)
    bodies = BodyMap()
    bodies.bind("t1", "Body")
    return ctx_with(session, bodies)


def test_face_with_a_circular_edge_that_lacks_the_point_does_not_block_the_pick():
    plane, edges, info = d_shape()
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {"B": info})
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=100.0)) == pytest.approx([5, 5, 0])


def test_point_inside_the_circular_face_still_blocks_the_pick_of_another_size():
    plane, edges, info = d_shape()
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {"B": info})
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([25, 2, 0], area_mm2=100.0))


def test_without_kernel_info_a_circular_edge_stays_a_hit():
    plane, edges, _ = d_shape()
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {})
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def test_session_without_the_command_stays_unresolved():
    plane, edges, _ = d_shape()
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {})
    ctx.session.face_kernel_info = None
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def test_kernel_info_with_another_edge_count_is_not_trusted():
    plane, edges, info = d_shape()
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {"B": dict(info, edges=3)})
    assert locate(ctx.topology("Body"), plane, [5, 5, 0], info=dict(info, edges=3)) == UNKNOWN
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def test_kernel_info_with_a_spline_edge_is_not_trusted():
    plane, edges, info = d_shape()
    info["edge_curves"] = [{"curve": "line", "count": 1}, {"curve": "spline", "count": 1}]
    ctx = session_with([rectangle("A", (0, 10)), (plane, edges)], {"B": info})
    with pytest.raises(Unresolved):
        resolve_face(ctx, face([5, 5, 0], area_mm2=100.0))


def disc(name="D", centre=(15.0, 15.0), radius=4.0):
    """A planar face bounded by one closed circle (start and end are the same point, mid is opposite)."""
    plane = {"name": name, "area": math.pi * radius ** 2, "centroid": [*centre, 0.0], "point": [*centre, 0.0],
             "plane_normal": [0.0, 0.0, 1.0], "surface_type": "plane"}
    edge = {"name": f"R|{name}", "start": [centre[0] + radius, centre[1], 0], "end": [centre[0] + radius, centre[1], 0],
            "mid": [centre[0] - radius, centre[1], 0], "length": 2 * math.pi * radius}
    info = {"kind": "plane", "edges": 1, "loops": 1, "edge_curves": [{"curve": "circle", "count": 1}]}
    return plane, edge, info


def test_face_with_a_circular_hole_does_not_block_a_pick_in_the_hole():
    d, circle, d_info = disc()
    ring, ring_edges = rectangle("R", (0, 30), (0, 30))
    ring["area"] = 900 - d["area"]
    ring_info = {"kind": "plane", "edges": 5, "loops": 2, "edge_curves": [{"curve": "line", "count": 4},
                                                                          {"curve": "circle", "count": 1}]}
    ctx = session_with([(ring, ring_edges + [circle]), (d, [])], {"R": ring_info, "D": d_info})
    assert resolve_face(ctx, face([15, 15, 0], area_mm2=d["area"])) == pytest.approx([15, 15, 0])
    assert resolve_face(ctx, face([5, 5, 0], area_mm2=ring["area"])) == pytest.approx([5, 5, 0])


def test_closed_circle_whose_mid_is_not_opposite_the_start_is_not_trusted():
    d, circle, info = disc()
    circle["mid"] = [15.0, 19.0, 0.0]
    ring, ring_edges = rectangle("R", (0, 30), (0, 30))
    topo = {"faces": [ring, d], "edges": ring_edges + [circle]}
    assert locate(topo, d, [15, 15, 0], info=dict(info, area=d["area"])) == UNKNOWN


def test_arc_whose_length_does_not_fit_its_points_is_not_trusted():
    plane, edges, info = d_shape()
    edges[1]["length"] = 20.0
    topo = {"faces": [plane], "edges": edges}
    assert locate(topo, plane, [25, 2, 0], info=info) == UNKNOWN


def test_arc_that_needs_more_chords_than_the_limit_is_not_trusted():
    plane, edges, info = d_shape(centre_x=0.0, radius=1e6)
    topo = {"faces": [plane], "edges": edges}
    assert locate(topo, plane, [0, 5, 0], info=info) == UNKNOWN


def test_kernel_area_that_differs_from_the_face_area_is_not_trusted():
    plane, edges, info = d_shape()
    topo = {"faces": [plane], "edges": edges}
    assert locate(topo, plane, [25, 2, 0], info=dict(info, area=plane["area"] * 2)) == UNKNOWN
    assert locate(topo, plane, [25, 2, 0], info=dict(info, area=plane["area"])) == "inside"


def three_quarter_face(normal_z):
    """A face of a circle (radius 5, centre (25, 0)) with a 90 degree wedge cut out: two radii and a 270 degree arc."""
    c = [25.0, 0.0, 0.0]
    start, end = [30.0, 0.0, 0.0], [25.0, 5.0, 0.0]
    mid = [25.0 - 5.0, 0.0, 0.0]
    first = {"name": "Q|Q-n0", "start": c, "end": start, "mid": [27.5, 0, 0], "length": 5.0}
    arc = {"name": "Q|Q-n1", "start": start, "end": end, "mid": mid, "length": 1.5 * math.pi * 5}
    second = {"name": "Q|Q-n2", "start": end, "end": c, "mid": [25, 2.5, 0], "length": 5.0}
    if normal_z < 0:
        arc.update(start=end, end=start)
        first, second = second, first
    plane = {"name": "Q", "area": 0.75 * math.pi * 25, "centroid": [23.0, 0.0, 0.0], "point": [23.0, 0.0, 0.0],
             "plane_normal": [0.0, 0.0, float(normal_z)], "surface_type": "plane"}
    info = {"kind": "plane", "edges": 3, "loops": 1, "area": plane["area"],
            "edge_curves": [{"curve": "line", "count": 2}, {"curve": "circle", "count": 1}]}
    return {"faces": [plane], "edges": [first, arc, second]}, plane, info


@pytest.mark.parametrize("normal_z", [1, -1])
def test_arc_over_half_a_circle_is_located_with_either_normal(normal_z):
    topo, plane, info = three_quarter_face(normal_z)
    assert locate(topo, plane, [22, 0, 0], info=info) == "inside"
    assert locate(topo, plane, [29, 3, 0], info=info) == "outside"
    assert locate(topo, plane, [25.0, 5.0005, 0], info=info) == "boundary"


def test_face_info_is_read_once_per_face_and_a_missing_command_is_not_asked_again():
    plane, edges, info = d_shape()
    ctx = session_with([(plane, edges)], {"B": info})
    calls = []
    inner = ctx.session.face_kernel_info
    ctx.session.face_kernel_info = lambda body, index: calls.append(index) or inner(body, index)
    assert ctx.face_info("Body", 0) == ctx.face_info("Body", 0) == info
    assert calls == [0]
    missing = session_with([(plane, edges)], {})
    assert missing.face_info("Body", 0) is None
    assert missing.session.no_face_kernel_info is True


def test_a_timeout_of_the_kernel_info_call_is_not_swallowed():
    plane, edges, _ = d_shape()
    ctx = session_with([(plane, edges)], {})

    def hang(body, index):
        raise McpTimeout("no reply")

    ctx.session.face_kernel_info = hang
    with pytest.raises(McpTimeout):
        ctx.face_info("Body", 0)


def test_circle_whose_ends_differ_by_a_few_microns_is_still_a_closed_circle():
    d, circle, info = disc(centre=(15.0, 15.0), radius=200.0)
    circle["end"] = [circle["end"][0] + 2e-5, circle["end"][1] - 1e-5, 0.0]
    topo = {"faces": [d], "edges": [dict(circle, name="D|D")]}
    assert locate(topo, d, [15, 15.5, 0], info=info) == "inside"
    assert locate(topo, d, [15, 15, 0.0], info=info) == "inside"
    assert locate(topo, d, [215.5, 15, 0], info=info) == "outside"
    assert locate(topo, d, [214.5, 15, 0], info=info) == "inside"
