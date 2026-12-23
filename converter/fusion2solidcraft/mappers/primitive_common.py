"""What the mappers of Box, Cylinder, Sphere and Torus share.

Fusion gives no sizes and no operation for a primitive feature. The mapper takes the sizes from the faces of the record and
links a size to the model parameter of the feature that has the same value. The operation follows from the faces: faces
that point into the primitive make a cut. Else a feature that touches no earlier body makes a new one, and a feature that
touches one joins it when its volume grows and intersects it when its volume shrinks.
"""

from __future__ import annotations

from typing import Callable, Dict, List

from ..context import FeatureContext, NotMapped, ensure_complete
from ..units import cm_to_mm, unit_for_parameter
from .feature_bodies import feature_bodies

TOL_CM = 1e-6
TOL_MM = 1e-5
NO_LENGTH_UNITS = ("", "deg", "rad")
# A size field is the parameter itself, or half of it where Fusion asks for a diameter and SolidCraft for a radius.
SAME = (1.0, "{}")
HALF = (0.5, "({}) / 2")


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


def size(ctx: FeatureContext, value_cm: float, forms: tuple = (SAME,)) -> str:
    """A size field: the expression of the model parameter of this feature that has this value, else the number. Two
    parameters with different expressions and one value give the number, because the record does not say which is which."""
    owned = [p for p in ctx.bundle.parameters()
             if p["kind"] != "user" and p.get("owner") == ctx.index and p.get("unit") not in NO_LENGTH_UNITS]
    value_mm = cm_to_mm(value_cm)
    for factor, form in forms:
        found = {form.format(ctx.params.convert(p["expression"], unit_for_parameter(p.get("unit"))))
                 for p in owned if abs(cm_to_mm(p["value"]) * factor - value_mm) <= TOL_MM}
        if len(found) == 1:
            return found.pop()
        if found:
            ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature['name']}): several parameters have the size "
                                f"{value_mm:.12g} mm, so the size is a number")
            break
    return f"{round(value_mm, 9):.12g} mm"


def bodies_and_operation(ctx: FeatureContext, faces: List[dict], inward: Callable[[dict], bool]) -> Dict[str, object]:
    """The operation field and the body fields. `inward` says whether a face points into the primitive."""
    sides = {inward(f) for f in faces}
    if len(sides) != 1:
        raise NotMapped("some faces of the primitive point into it and some out of it", "solid.combine")
    result = ctx.result_bodies()
    known = [b for b in result if ctx.bodies.has(b["token"])]
    names = [ctx.bodies.sc_name(b["token"]) for b in known]
    if sides.pop():
        op = "cut"
    elif not known:
        return {"operation": "new", **feature_bodies(ctx, "new")}
    else:
        before = sum(b["volume_mm3"] for b in ctx.session.measure(names)["bodies"])
        op = "join" if sum(b["volume_cm3"] * 1000.0 for b in result) > before else "intersect"
    return {"operation": op, **({"targets": names} if names else {"all_bodies_touched": True})}
