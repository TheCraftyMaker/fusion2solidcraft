"""What a mapper sees of one timeline item."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .body_map import BodyMap
from .mcp_client import McpError, McpServerExited, McpTimeout
from .params import ParamMap
from .report import Loss
from .units import cm_to_mm, is_formula


class NotMapped(Exception):
    """A mapper cannot build this feature, or this option of it. The feature then falls back."""

    def __init__(self, reason: str, suggestion: Optional[str] = None):
        super().__init__(reason)
        self.reason = reason
        self.suggestion = suggestion


def ensure_named(what: str, value, suggestion: Optional[str] = None) -> None:
    """Raise NotMapped for a number where the add-in writes the name of a Fusion enum: its table did not know the value."""
    if isinstance(value, int) and not isinstance(value, bool):
        raise NotMapped(f"unknown {what} value {value}", suggestion)


def ensure_complete(ctx: "FeatureContext", kind: str) -> None:
    """Raise NotMapped when the record lacks part of its selection: the add-in could not read a field, or a picked
    entity has no record kind."""
    props = ctx.feature.get("properties", {})
    if props.get("unreadable_picks"):
        raise NotMapped(f"the {kind} picks an entity that the bundle does not record: "
                        f"{', '.join(props['unreadable_picks'])}", "the same feature in SolidCraft")
    if props.get("read_errors"):
        raise NotMapped(f"the add-in could not read {', '.join(props['read_errors'])} of the {kind}",
                        "the same feature in SolidCraft")


@dataclass
class FeatureContext:
    """One timeline item for a mapper. `sketches` maps a sketch's timeline index to its SolidCraft name, or to None
    when the sketch could not be built. `sketch_refs` maps it to the feature id that SolidCraft gave the sketch and the map
    from Fusion curve ids to SolidCraft curve ids. `built` maps the timeline index of each item that converted to the SolidCraft
    feature ids that its steps made. Losses that a mapper records go to `losses`, notes for the whole report to
    `warnings`. `shape_proven` is set by a mapper that compared the shape of its steps with Fusion's result. `used_up`
    holds the tokens of bodies that Fusion removes and that the record does not name; the fallback removes them."""

    bundle: Any
    index: int
    feature: dict
    bodies: BodyMap
    params: ParamMap
    session: Any
    sketches: Dict[int, Optional[str]] = field(default_factory=dict)
    sketch_refs: Dict[int, Tuple[int, Dict[str, str]]] = field(default_factory=dict)
    built: Dict[int, List[int]] = field(default_factory=dict)
    losses: List[Loss] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    suppressed: bool = False
    shape_proven: bool = False
    used_up: List[str] = field(default_factory=list)
    _topology: Dict[str, dict] = field(default_factory=dict, repr=False)
    _face_info: Dict[Tuple[str, int], Optional[dict]] = field(default_factory=dict, repr=False)

    def face_info(self, body: str, face: Optional[int]) -> Optional[dict]:
        """inspect.face_kernel_info of a face (its index in body_topology), read once per item. None when this SolidCraft
        has no such command: it is not asked again in the session. A timeout or a dead server is raised."""
        key = (body, face)
        ask = getattr(self.session, "face_kernel_info", None)
        if face is None or ask is None or getattr(self.session, "no_face_kernel_info", False):
            return None
        if key not in self._face_info:
            try:
                self._face_info[key] = ask(body, face)
            except (McpTimeout, McpServerExited):
                raise
            except McpError:
                self.session.no_face_kernel_info = True
                self._face_info[key] = None
        return self._face_info[key]

    def topology(self, body: str) -> dict:
        """body_topology of a SolidCraft body, read once per item: the design does not change before the batch."""
        if body not in self._topology:
            self._topology[body] = self.session.topology(body)
        return self._topology[body]

    def length(self, role: Optional[str], value: Optional[dict]) -> str:
        """A length field: the expression of the feature's model parameter with this role, else the recorded
        {expression, value} (value in cm). A numbers-only expression gives the value in mm, so its unit is known."""
        expr = self.params.expr_for(self.index, role) if role else None
        if expr:
            return expr
        if not value or "value" not in value:
            raise NotMapped(f"the feature records no value for {role or 'a length'}")
        text = (value.get("expression") or "").strip()
        if text and not is_formula(text):
            return self.params.convert(text)
        return f"{cm_to_mm(value['value'])} mm"

    def sketch_ref(self, sketch_index: int, curve_id: str) -> Optional[Tuple[int, str]]:
        """The SolidCraft sketch feature id (an integer) and curve id of a Fusion sketch curve, or None when the sketch did not
        build or SolidCraft's id for the curve is not known."""
        ref = self.sketch_refs.get(sketch_index)
        if ref is None or curve_id not in ref[1]:
            return None
        return ref[0], ref[1][curve_id]

    def body_picks(self, role: str) -> List[dict]:
        """The body picks of the feature that have this role."""
        return [p for p in self.feature.get("picks", []) if p.get("kind") == "body" and p.get("role") == role]

    def result_bodies(self) -> List[dict]:
        """The bodies of results/<index>.json, or an empty list when the feature has no result. A suppressed feature has
        none: a mapper that needs them refuses the feature."""
        if self.suppressed:
            raise NotMapped("the feature is suppressed in Fusion, which gives no result bodies, so the body names are unknown")
        result = self.bundle.result(self.index) if self.bundle is not None else None
        return list(result["bodies"]) if result else []


def sc_component(session, fusion_component: Optional[str]):
    """The SolidCraft component for a Fusion component name: the component of that name when the converter made it for an
    Occurrence, else the root (0)."""
    return fusion_component if fusion_component and fusion_component in session.component_names() else 0


def type_key(fusion_type: str) -> str:
    """The MAPPERS key of a Fusion timeline type: `adsk::fusion::ExtrudeFeature`, `ExtrudeFeature` and `Extrude`
    all give `Extrude`."""
    key = fusion_type.rsplit("::", 1)[-1]
    if key.endswith("Feature") and key != "Feature":
        key = key[: -len("Feature")]
    return key
