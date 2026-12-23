"""What the mappers of Box, Cylinder, Sphere and Torus share.

Fusion gives no sizes and no operation for a primitive feature. The mapper takes the sizes from the faces of the record and
links a size to a model parameter of the feature that has the role of the size and the same value. The operation follows
from the faces: faces that point into the primitive make a cut of the bodies that Fusion changes or removes. Else a feature
that touches no earlier body makes a new one, and a feature that touches one joins it when its volume grows and intersects
it when its volume shrinks.
"""

from __future__ import annotations

from typing import Callable, Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete
from ..units import cm_to_mm
from .feature_bodies import feature_bodies

TOL_CM = 1e-6
TOL_MM = 1e-5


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


def bodies_and_operation(ctx: FeatureContext, faces: List[dict], inward: Callable[[dict], bool]) -> Dict[str, object]:
    """The operation field and the body fields. `inward` says whether a face points into the primitive."""
    sides = {inward(f) for f in faces}
    if len(sides) != 1:
        raise NotMapped("some faces of the primitive point into it and some out of it", "solid.combine")
    result = ctx.result_bodies()
    known = [b for b in result if ctx.bodies.has(b["token"])]
    names = [ctx.bodies.sc_name(b["token"]) for b in known]
    if sides.pop():
        # Fusion's result lacks a body that the cut removes completely, so that body is a target too.
        names += [name for token, name in ctx.bodies.items()
                  if name not in names and ctx.bundle.body_gone_after(token, ctx.index)]
        if not names:
            raise NotMapped("no body that the cut changes is known", "solid.combine")
        return {"operation": "cut", "targets": names}
    if not known:
        return {"operation": "new", **feature_bodies(ctx, "new")}
    before = sum(b["volume_mm3"] for b in ctx.session.measure(names)["bodies"])
    op = "join" if sum(b["volume_cm3"] * 1000.0 for b in result) > before else "intersect"
    return {"operation": op, **({"targets": names} if names else {"all_bodies_touched": True})}
