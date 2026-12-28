"""Fusion gives no sizes for a primitive feature, so its record holds the geometry of its faces."""
from ..common import iterate, point, short_type

# Fusion fills the faces of a feature only with the marker after it.
READ_AFTER = ("Box", "Cylinder", "Sphere", "Torus", "Coil")

_SURFACE_ATTRS = (("origin", "origin_cm"), ("axis", "axis"))
_CIRCLES = ("Circle3D", "Arc3D")


def _face(face):
    on_face = face.pointOnFace
    _, normal = face.evaluator.getNormalAtPoint(on_face)
    box, geometry = face.boundingBox, face.geometry
    kind = short_type(geometry)
    record = {"surface": kind, "point_cm": point(on_face), "normal": point(normal),
              "box_cm": point(box.minPoint) + point(box.maxPoint), "circles": []}
    if kind in ("Cylinder", "Cone", "Sphere", "Torus"):
        for attr, key in _SURFACE_ATTRS:
            if hasattr(geometry, attr):
                record[key] = point(getattr(geometry, attr))
    if kind in ("Cylinder", "Sphere"):
        record["radius_cm"] = geometry.radius
    if kind == "Torus":
        record["radius_cm"], record["minor_radius_cm"] = geometry.majorRadius, geometry.minorRadius
    for edge in iterate(face.edges):
        curve = edge.geometry
        if short_type(curve) in _CIRCLES:
            record["circles"].append({"center_cm": point(curve.center), "radius_cm": curve.radius})
    return record


def read(r, f):
    return {"faces": r.get(f, "faces", lambda faces: [_face(face) for face in iterate(faces)])}
