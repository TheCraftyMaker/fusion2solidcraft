"""A Combine feature that falls back to the import of its result, and the context that the fallback gets."""

from typing import NamedTuple, Optional, Sequence

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap
from fusion2solidcraft.fallback import apply_fallback
from fusion2solidcraft.report import FEATURE_NOT_SUPPORTED, Loss
from mapper_support import feature_context
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm
from scbundles import timeline_item


# As the add-in writes a Combine: PICK_FIELDS roles "target" and "tools", snake_case properties.
COMBINE = {"index": 4, "name": "Combine1", "type": "Combine",
           "properties": {"operation": "Join", "is_keep_tool_bodies": False, "is_new_component": False}, "picks": [
    {"kind": "body", "role": "target", "token": "ta", "name": "A", "component": "Body"},
    {"kind": "body", "role": "tools", "token": "tb", "name": "B", "component": "Body"},
]}


class Later(NamedTuple):
    """What the design holds after item 4: its features, a sketch, the results by timeline index and the final
    components.json bodies."""

    features: Sequence[dict] = ()
    sketch: Optional[dict] = None
    results: Optional[dict] = None
    components: Optional[list] = None


def setup(make_bundle, feature=COMBINE, result=None, step=b"STEP-4", later=Later()):
    timeline = [timeline_item(4, feature["name"], feature["type"])]
    timeline += [timeline_item(f["index"], f["name"], f["type"]) for f in later.features]
    sketches = {}
    if later.sketch is not None:
        timeline.append(timeline_item(later.sketch["index"], later.sketch["name"], "Sketch"))
        sketches[later.sketch["index"]] = later.sketch
    features = {**{f["index"]: f for f in later.features}, 4: feature}
    result = result if result is not None else [box_cm("ta", "A", Box(0, 0, 0, 30, 10, 5))]
    path = make_bundle(timeline, features=features, sketches=sketches, results={**(later.results or {}), 4: result},
                       steps={4: step} if step else {}, components=later.components)
    session = FakeSession({"A": box_mm(Box(0, 0, 0, 20, 10, 5)), "B": box_mm(Box(20, 0, 0, 30, 10, 5)),
                           "Other": box_mm(Box(50, 0, 0, 51, 1, 1))})
    session.step_bodies = {b"STEP-4": [box_mm(Box(0, 0, 0, 30, 10, 5))]}
    bodies = BodyMap()
    bodies.bind("ta", "A")
    bodies.bind("tb", "B")
    bodies.bind("to", "Other")
    ctx = feature_context(load_bundle(path), 4, bodies=bodies, session=session)
    session.checkpoint("item-4")
    bodies.checkpoint("item-4")
    return ctx, session, bodies


def loss():
    return Loss(FEATURE_NOT_SUPPORTED, 4, "no mapping for Combine", "solid.combine")


def fall_back_keeping_the_tools(ctx, session):
    """Run the fallback of item 4. It removes only the body A, and A, B and Other are in the design afterwards."""
    apply_fallback(ctx, "item-4", loss())
    assert session.calls("remove_bodies")[0][1] == ["A"]
    assert sorted(session.bodies) == ["A", "B", "Other"]


def run(make_bundle, result, imported, warnings=()):
    """Run the fallback of item 4 with this result, while the STEP import gives the boxes `imported` and `warnings`."""
    ctx, session, bodies = setup(make_bundle, result=result)
    session.step_bodies = {b"STEP-4": [box_mm(b) for b in imported]}
    session.step_warnings = list(warnings)
    apply_fallback(ctx, "item-4", loss())
    return ctx, session, bodies
