"""Helpers of the draft, scale, split face and replace face mappers: a complete record, a plane from a pick, and the
faces of Fusion's result bodies. This module registers no mapper."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator, List, Sequence, Tuple

from ..context import FeatureContext, NotMapped, sc_component
from ..mcp_client import McpServerExited, McpTimeout
from ..picks import resolve_face
from ..topology import POINT_TOL_MM, face_distance, surface_kind
from ..units import point_mm

PROBE = "face-tools"


def complete(ctx: FeatureContext, what: str, ignored: Sequence[str] = ()) -> dict:
    """The properties of the record. Raises NotMapped when the add-in could not read a pick or a property. `ignored` are
    the prefixes of read errors of attributes that this option of the feature does not have."""
    props = ctx.feature.get("properties", {})
    if props.get("unreadable_picks"):
        raise NotMapped(f"the {what} picks an entity that the bundle does not record: "
                        f"{', '.join(props['unreadable_picks'])}", None)
    errors = [e for e in props.get("read_errors", []) if not e.startswith(tuple(ignored))]
    if errors:
        raise NotMapped(f"the add-in could not read {', '.join(errors)} of the {what}", None)
    return props


def role_picks(ctx: FeatureContext, role: str) -> List[dict]:
    return [p for p in ctx.feature.get("picks", []) if p.get("role") == role]


def face_of_pick(ctx: FeatureContext, pick: dict) -> Tuple[str, List[float], dict]:
    """(SolidCraft body, world point, topology face) of a face pick."""
    point = resolve_face(ctx, pick)
    body = ctx.bodies.sc_name(pick["body_token"])
    area = pick.get("area_cm2", 0.0) * 100.0
    at = [f for f in ctx.topology(body).get("faces", [])
          if face_distance(f, point) is not None and face_distance(f, point) <= POINT_TOL_MM]
    if not at:
        raise NotMapped(f"SolidCraft gives no surface for the face of {body} at {point}", None)
    return body, point, min(at, key=lambda f: abs(f["area"] - area))


def plane_of(ctx: FeatureContext, pick: dict, what: str) -> dict:
    """{origin, normal} in mm of a construction plane, origin plane or planar face pick."""
    if pick.get("kind") == "plane" and pick.get("origin_cm") and pick.get("normal"):
        return {"origin": point_mm(pick["origin_cm"]), "normal": pick["normal"]}
    if pick.get("kind") == "face":
        _, point, face = face_of_pick(ctx, pick)
        if surface_kind(face.get("surface_type")) == "plane" and face.get("plane_normal"):
            return {"origin": point, "normal": face["plane_normal"]}
    raise NotMapped(f"the {what} is not a plane or a planar face", None)


def result_data(ctx: FeatureContext) -> Tuple[List[dict], bytes]:
    """The result bodies of the feature and their STEP data."""
    bodies = ctx.result_bodies()
    data = ctx.bundle.result_step(ctx.index)
    if not bodies or data is None:
        raise NotMapped("the bundle has no Fusion result for the feature", None)
    return bodies, data


@contextmanager
def scratch(session) -> Iterator[None]:
    """Undoes every change that the block makes. A stopped or hung server is not asked to restore."""
    session.checkpoint(PROBE)
    try:
        yield
    except (McpServerExited, McpTimeout):
        raise
    except BaseException:
        session.restore(PROBE)
        raise
    session.restore(PROBE)


def imported_bodies(ctx: FeatureContext, bodies: List[dict], data: bytes) -> List[str]:
    """Imports Fusion's result bodies and returns their SolidCraft names, in the order of `bodies`."""
    created = ctx.session.insert_step(data, sc_component(ctx.session, bodies[0].get("component")))
    if len(created) != len(bodies):
        raise NotMapped(f"the import of Fusion's result gave {len(created)} bodies, not {len(bodies)}", None)
    return created
