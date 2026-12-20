"""Planar faces with circular edges, judged with inspect.face_kernel_info (SolidCraft 0.63): police items 23 and the like."""

import math

import pytest

from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.face_region import UNKNOWN, locate
from fusion2solidcraft.mcp_client import McpError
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
