"""Construction planes, axes and points by each setBy* method, on a block and a cylinder.

A method that the API refuses is skipped and named in the printed line, so one wrong call does not stop the others.
Each plane gets a sketch with a circle, so a sketch on a construction plane is covered too."""
import _runner as r
import _support as s
from _support import adsk

NAME = "construction"
FAILED = []


def attempt(label, make):
    """The result of make(), or None when Fusion refuses it. The reason is kept for the printed line."""
    try:
        return make()
    except (RuntimeError, TypeError) as err:  # RuntimeError: Fusion refuses; TypeError: an earlier item was not built
        FAILED.append("%s: %s" % (label, str(err).splitlines()[0] if str(err) else type(err).__name__))
        return None


def direction(edge):
    a, b = edge.startVertex.geometry, edge.endVertex.geometry
    return (b.x - a.x, b.y - a.y, b.z - a.z)


def not_parallel(edge, others):
    ex = direction(edge)
    for other in others:
        ox = direction(other)
        dot = sum(p * q for p, q in zip(ex, ox))
        size = (sum(p * p for p in ex) * sum(q * q for q in ox)) ** 0.5
        if size and abs(dot) / size < 0.5:
            return other
    return None


def sketch_on(root, plane):
    """A sketch with one circle on the plane."""
    sk = root.sketches.add(plane)
    s.circle(sk, 0.0, 0.0, 0.2)
    return sk


def build_planes(root, planes, body, cylinder):
    top = s.face_at(body, "z", "max")
    wall = [f for f in cylinder.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    top_edges = list(top.edges)
    vertical = s.vertical_edges(body)
    made = {}

    def add(label, setup):
        def make():
            inp = planes.createInput()
            setup(inp)
            plane = planes.add(inp)
            sketch_on(root, plane)
            return plane
        made[label] = attempt("plane " + label, make)
        return made[label]

    add("offset_xy", lambda i: i.setByOffset(root.xYConstructionPlane, s.expr("lift")))
    add("offset_xz", lambda i: i.setByOffset(root.xZConstructionPlane, s.expr("lift")))
    add("offset_yz", lambda i: i.setByOffset(root.yZConstructionPlane, s.expr("lift")))
    add("offset_face", lambda i: i.setByOffset(top, s.expr("5 mm")))
    add("offset_plane", lambda i: i.setByOffset(made["offset_xy"], s.expr("5 mm")))
    add("angle", lambda i: i.setByAngle(top_edges[0], s.expr("30 deg"), top))
    add("two_planes", lambda i: i.setByTwoPlanes(root.xYConstructionPlane, made["offset_xy"]))
    add("two_edges", lambda i: i.setByTwoEdges(vertical[0], vertical[1]))
    add("three_points", lambda i: i.setByThreePoints(top.vertices.item(0), top.vertices.item(1), top.vertices.item(2)))
    add("offset_through_point", lambda i: i.setByOffsetThroughPoint(root.xYConstructionPlane, top.vertices.item(0)))
    add("tangent", lambda i: i.setByTangent(wall, s.expr("0 deg"), root.xYConstructionPlane))
    add("distance_on_path", lambda i: i.setByDistanceOnPath(top_edges[0], s.expr("0.5")))
    add("tangent_at_point", lambda i: i.setByTangentAtPoint(wall, top.vertices.item(0)))
    add("plane", lambda i: i.setByPlane(adsk.core.Plane.create(s.pt(0, 0, 3), adsk.core.Vector3D.create(0, 0, 1))))
    return made


def build_axes(root, axes, body, cylinder):
    top = s.face_at(body, "z", "max")
    wall = [f for f in cylinder.faces if f.geometry.objectType == "adsk::core::Cylinder"][0]
    vertical = s.vertical_edges(body)
    corner = top.vertices.item(0)

    def add(label, setup):
        def make():
            inp = axes.createInput()
            setup(inp)
            return axes.add(inp)
        return attempt("axis " + label, make)

    add("edge", lambda i: i.setByEdge(vertical[0]))
    add("two_points", lambda i: i.setByTwoPoints(top.vertices.item(0), top.vertices.item(1)))
    add("two_planes", lambda i: i.setByTwoPlanes(root.xYConstructionPlane, root.xZConstructionPlane))
    add("circular_face", lambda i: i.setByCircularFace(wall))
    add("perpendicular_at_point", lambda i: i.setByPerpendicularAtPoint(top, corner))
    add("normal_to_face_at_point", lambda i: i.setByNormalToFaceAtPoint(top, corner))
    add("line", lambda i: i.setByLine(adsk.core.InfiniteLine3D.create(s.pt(0, 0, 0), adsk.core.Vector3D.create(1, 1, 0))))


def build_points(root, points, body, cylinder):
    top = s.face_at(body, "z", "max")
    top_edges = list(top.edges)
    circle_edge = [e for e in cylinder.edges if e.geometry.objectType == "adsk::core::Circle3D"][0]
    vertical = s.vertical_edges(body)

    def add(label, setup):
        def make():
            inp = points.createInput()
            setup(inp)
            return points.add(inp)
        return attempt("point " + label, make)

    crossing = not_parallel(top_edges[0], top_edges[1:])
    add("two_edges", lambda i: i.setByTwoEdges(top_edges[0], crossing))
    add("three_planes", lambda i: i.setByThreePlanes(root.xYConstructionPlane, root.xZConstructionPlane,
                                                     root.yZConstructionPlane))
    add("edge_plane", lambda i: i.setByEdgePlane(vertical[0], root.xYConstructionPlane))
    add("center", lambda i: i.setByCenter(circle_edge))
    add("point", lambda i: i.setByPoint(top.vertices.item(0)))


def build(design):
    root = design.rootComponent
    s.standard_parameters(design)
    s.user_parameter(design, "lift", "15")
    block = s.block(design)
    body = block.bodies.item(0)
    sk = root.sketches.add(root.xYConstructionPlane)
    s.circle(sk, 4.0, 0.5, 0.5)
    cylinder = s.extrude(root, sk.profiles.item(0), adsk.fusion.FeatureOperations.NewBodyFeatureOperation, "one",
                         "d").bodies.item(0)
    build_planes(root, root.constructionPlanes, body, cylinder)
    build_axes(root, root.constructionAxes, body, cylinder)
    build_points(root, root.constructionPoints, body, cylinder)


def run(_context):
    del FAILED[:]
    summary = r.run_fixture(NAME, build)
    print(summary + ("; not built: " + " | ".join(FAILED) if FAILED else "; every method built"))
