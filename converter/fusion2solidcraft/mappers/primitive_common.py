"""What the mappers of Box, Cylinder, Sphere, Torus and Coil share.

Fusion gives no sizes and no operation for a primitive feature. The mapper takes the sizes from the faces of the record and
links a size to a model parameter of the feature that has the role of the size and the same value. The operation follows
from the faces: faces that point into the primitive make a cut of the bodies that Fusion changes or removes. A cut that
removes a body converts only when the faces of a box enclose that body, because an open side can hide a part of the tool.
Else a feature that touches no earlier body makes a new one, and a feature that touches one joins it when its volume grows and intersects
it when its volume shrinks.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from ..context import FeatureContext, NotMapped, ensure_complete
from ..units import cm_to_mm
from .feature_bodies import feature_bodies

TOL_CM = 1e-6
TOL_MM = 1e-5
# A recorded bounding box agrees with the faces within this.
BOX_CM = 1e-4


def faces_of(ctx: FeatureContext, kind: str, command: str, surfaces: tuple) -> List[dict]:
    """The faces of the record. Raises NotMapped without a face, or with a face on another surface."""
    ensure_complete(ctx, kind)
    faces = ctx.feature.get("properties", {}).get("faces")
    if not faces:
        raise NotMapped(f"the bundle records no face of the {kind}", command)
    other = sorted({f["surface"] for f in faces} - set(surfaces))
    if other:
        raise NotMapped(f"the {kind} has a {', '.join(other)} face that {command} does not make", command)
    return faces


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def minus(a, b) -> list:
    return [x - y for x, y in zip(a, b)]


def point_mm(point_cm) -> List[float]:
    return [round(cm_to_mm(v), 9) + 0.0 for v in point_cm]


def size(ctx: FeatureContext, field: str, value_cm: float, roles: tuple, factor: float = 1.0) -> str:
    """A size field: the expression of the model parameter of this feature that has one of these roles and gives this
    value, else the number. `factor` is what the field takes of the parameter. Two such parameters with different
    expressions give the number, because the record does not say which is which."""
    owned = [p for p in ctx.bundle.parameters()
             if p["kind"] != "user" and p.get("owner") == ctx.index and p.get("role") in roles]
    value_mm = cm_to_mm(value_cm)
    form = "{}" if factor == 1.0 else "({}) / 2"
    found = {form.format(ctx.params.expr_for(ctx.index, p["role"]))
             for p in owned if abs(cm_to_mm(p["value"]) * factor - value_mm) <= TOL_MM}
    if len(found) == 1:
        return found.pop()
    if owned:
        number_size(ctx, field, value_mm, "several parameters have" if found else "no parameter has")
    return number(value_mm)


def number(value_mm: float) -> str:
    return f"{round(value_mm, 9):.12g} mm"


def number_size(ctx: FeatureContext, field: str, value_mm: float, why: str) -> str:
    """The number of a size that no parameter drives, with the warning that says why."""
    ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): {why} the {field} of {value_mm:.12g} mm, "
                        "so it is a number")
    return number(value_mm)


def _recorded_box(ctx: FeatureContext, token: str) -> Optional[list]:
    """The bounding box of the body in the last result record before this item, in cm."""
    for index in range(ctx.index - 1, -1, -1):
        for body in (ctx.bundle.result(index) or {}).get("bodies", []):
            if body["token"] == token:
                return body["bbox_cm"]
    return None


def _encloses(tool: Optional[list], box: Optional[list]) -> bool:
    return bool(tool and box) and all(tool[i] - BOX_CM <= box[i] and box[i + 3] <= tool[i + 3] + BOX_CM
                                      for i in range(3))


def _removed_bodies(ctx: FeatureContext, names: List[str], tool: Optional[list]) -> List[str]:
    """The names of the bodies, other than `names`, that the cut removes completely. Fusion's result lacks them, so
    they are targets too. Raises NotMapped when `tool` does not enclose one of them."""
    removed = [(token, name) for token, name in ctx.bodies.items()
               if name not in names and ctx.bundle.body_gone_after(token, ctx.index)]
    left = [name for token, name in removed if not _encloses(tool, _recorded_box(ctx, token))]
    if left:
        ctx.used_up.extend(token for token, _ in removed)
        raise NotMapped(f"Fusion removes {', '.join(left)} in this cut or a later one, and the faces do not show that the "
                        "tool of this cut reaches all of it", "solid.combine")
    return [name for _, name in removed]


def bodies_and_operation(ctx: FeatureContext, faces: List[dict], inward: Callable[[dict], bool],
                         tool: Optional[list] = None) -> Dict[str, object]:
    """The operation field and the body fields. `inward` says whether a face points into the primitive, and `tool` is
    the box that a cut fills, when the faces give one."""
    sides = {inward(f) for f in faces}
    if len(sides) != 1:
        raise NotMapped("some faces of the primitive point into it and some out of it", "solid.combine")
    result = ctx.result_bodies()
    known = [b for b in result if ctx.bodies.has(b["token"])]
    names = [ctx.bodies.sc_name(b["token"]) for b in known]
    if sides.pop():
        names += _removed_bodies(ctx, names, tool)
        if not names:
            raise NotMapped("no body that the cut changes is known", "solid.combine")
        return {"operation": "cut", "targets": names}
    if not known:
        return {"operation": "new", **feature_bodies(ctx, "new")}
    before = sum(b["volume_mm3"] for b in ctx.session.measure(names)["bodies"])
    op = "join" if sum(b["volume_cm3"] * 1000.0 for b in result) > before else "intersect"
    return {"operation": op, **({"targets": names} if names else {"all_bodies_touched": True})}
