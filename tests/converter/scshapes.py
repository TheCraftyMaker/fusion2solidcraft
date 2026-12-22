"""Box-shaped bodies as the converter tests meet them: a SolidCraft measurement, a bundle record and a topology."""

from typing import NamedTuple


class Box(NamedTuple):
    """An axis-aligned box in mm, by its two opposite corners."""

    x0: float
    y0: float
    z0: float
    x1: float
    y1: float
    z1: float


def box_mm(box, faces=6, edges=12):
    """A body as `measure` reports it, in mm."""
    dx, dy, dz = box.x1 - box.x0, box.y1 - box.y0, box.z1 - box.z0
    return {
        "volume_mm3": dx * dy * dz,
        "area_mm2": 2 * (dx * dy + dy * dz + dx * dz),
        "faces": faces,
        "edges": edges,
        "bbox": {"min": [box.x0, box.y0, box.z0], "max": [box.x1, box.y1, box.z1]},
    }


def box_cm(token, name, box, component="Body"):
    """A result body as the bundle records it, in cm (the box is in mm)."""
    m = box_mm(box)
    return {
        "token": token,
        "name": name,
        "component": component,
        "faces": 6,
        "edges": 12,
        "volume_cm3": m["volume_mm3"] / 1000.0,
        "area_cm2": m["area_mm2"] / 100.0,
        "bbox_cm": [v / 10.0 for v in box],
    }


def lumped(token, name, *boxes):
    """One Fusion body whose lumps are the boxes, as the bundle records it."""
    parts = [box_cm(token, name, b) for b in boxes]
    body = dict(parts[0])
    for key in ("volume_cm3", "area_cm2"):
        body[key] = sum(p[key] for p in parts)
    body["bbox_cm"] = [f(p["bbox_cm"][i] for p in parts) for i, f in enumerate([min] * 3 + [max] * 3)]
    return body


def box_topology(name, box):
    """A body_topology reply for an axis-aligned box: 6 planar faces and 12 edges."""
    faces = []
    lo, hi = [box.x0, box.y0, box.z0], [box.x1, box.y1, box.z1]
    for axis in range(3):
        for side, value in ((-1, lo[axis]), (1, hi[axis])):
            centroid = [(a + b) / 2 for a, b in zip(lo, hi)]
            centroid[axis] = value
            normal = [0.0, 0.0, 0.0]
            normal[axis] = float(side)
            sizes = [b - a for a, b in zip(lo, hi)]
            area = sizes[(axis + 1) % 3] * sizes[(axis + 2) % 3]
            faces.append({"index": len(faces), "name": "F%d" % len(faces), "area": area, "centroid": centroid,
                          "point": centroid, "plane_normal": normal, "surface_type": "plane"})
    edges = []
    corners = [[x, y, z] for x in (box.x0, box.x1) for y in (box.y0, box.y1) for z in (box.z0, box.z1)]
    for a in corners:
        for b in corners:
            diff = [i for i in range(3) if a[i] != b[i]]
            if len(diff) == 1 and a < b:
                mid = [(p + q) / 2 for p, q in zip(a, b)]
                edges.append({"index": len(edges), "name": "Fa|Fb", "start": a, "end": b, "mid": mid,
                              "length": abs(b[diff[0]] - a[diff[0]])})
    return {"body": name, "faces": faces, "edges": edges}
