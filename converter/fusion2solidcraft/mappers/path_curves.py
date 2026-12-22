"""The curves of a path or a rail that a feature records as picks: sketch curves and body edges."""

from __future__ import annotations

from typing import Dict, List, Tuple

from ..context import FeatureContext, NotMapped
from ..picks import resolve_edge


def curve_refs(ctx: FeatureContext, curves: List[dict], what: str, command: str) -> List[Tuple[int, str]]:
    """The SolidCraft (sketch feature id, curve id) of each sketch curve pick. `what` names the path in the message."""
    refs = []
    for c in curves:
        ref = ctx.sketch_ref(c["sketch_index"], c["curve_id"])
        if ref is None:
            raise NotMapped(f"the {what} curve {c['curve_id']} of sketch {c['sketch_index']} did not build in SolidCraft or "
                            "has no known curve id", command)
        refs.append(ref)
    return refs


def edge_path(ctx: FeatureContext, curves: List[dict], what: str, command: str) -> Dict[str, object]:
    """The path_body and path_edges fields of edge picks."""
    if len({c.get("body_token") for c in curves}) != 1:
        raise NotMapped(f"the {what} edges belong to more than one body", command)
    points = [resolve_edge(ctx, c) for c in curves]
    return {"path_body": ctx.bodies.sc_name(curves[0]["body_token"]), "path_edges": points}
