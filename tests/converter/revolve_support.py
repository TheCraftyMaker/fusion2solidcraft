"""Revolve features in a bundle, the context that the Revolve mapper gets, and its one step."""

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.mappers import MAPPERS
from mapper_support import feature_context
from scbundles import profile_pick, rect_sketch, timeline_item
from scfakes import FakeSession

AXIS_CURVE = "a0"
SC_AXIS_CURVE = "c9"
SKETCH_FEATURE = 7


def expr(text, value=0.0):
    return {"expression": text, "value": value}


def angle_extent(angle="90 deg", symmetric=False):
    return {"type": "AngleExtentDefinition", "angle": expr(angle, 1.5707963), "is_symmetric": symmetric}


def two_sides(one="30 deg", two="45 deg"):
    return {"type": "TwoSidesAngleExtentDefinition", "angle_one": expr(one, 0.5236), "angle_two": expr(two, 0.7854)}


def to_entity(offset="0 mm", value=0.0, chained=True, **extra):
    return dict({"type": "ToEntityExtentDefinition", "offset": expr(offset, value), "is_chained": chained}, **extra)


def axis_curve(sketch=0, curve=AXIS_CURVE, role="axis"):
    return {"kind": "sketch_curve", "sketch_index": sketch, "curve_id": curve, "point": [0.0, 0.5, 0.0], "role": role}


def revolve_feature(extent=None, operation="NewBody", picks=None, index=1, **props):
    """A Revolve record as the add-in writes it (schema/features/revolve.schema.json). `picks` defaults to the profile of
    rect_sketch(0) and an axis line of that sketch."""
    body = {"operation": operation, "extent": extent or angle_extent(), "is_solid": True, "is_project_axis": False}
    body.update(props)
    return {"index": index, "name": "Revolve1", "type": "Revolve", "properties": body,
            "picks": [dict(profile_pick(), role="profile"), axis_curve()] if picks is None else list(picks)}


def sketch_with_axis(index=0):
    sketch = rect_sketch(index)
    sketch["curves"].append({"id": AXIS_CURVE, "type": "SketchLine", "construction": True, "reference": False,
                             "geometry": {"start": [0.0, -1.0, 0.0], "end": [0.0, 2.0, 0.0]}, "projected_from": None})
    return sketch


def context(make_bundle, feature, result=None, session=None, extra_sketches=None, **fields):
    """The context of a Revolve feature after Sketch1. `extra_sketches` maps a timeline index to a sketch record."""
    sketches = {0: sketch_with_axis()}
    sketches.update(extra_sketches or {})
    items = [timeline_item(0, "Sketch1", "Sketch")]
    items += [timeline_item(i, "Sketch%d" % (i + 1), "Sketch") for i in sorted(extra_sketches or {})]
    items.append(timeline_item(feature["index"], feature["name"], "Revolve"))
    path = make_bundle(items, features={feature["index"]: feature}, sketches=sketches,
                       results={feature["index"]: result} if result is not None else None)
    session = session or FakeSession()
    session.profiles.setdefault("Sketch1", [{"index": 0, "area_mm2": 200.0, "centroid_sketch": [10.0, 5.0]}])
    names = {0: "Sketch1"}
    refs = {0: (SKETCH_FEATURE, {AXIS_CURVE: SC_AXIS_CURVE})}
    for i in extra_sketches or {}:
        names[i] = "Sketch%d" % (i + 1)
        refs[i] = (SKETCH_FEATURE + i, {AXIS_CURVE: "c%d" % i})
    fields.setdefault("sketch_refs", refs)
    return feature_context(load_bundle(path), feature["index"], sketches=names, session=session, **fields)


def mapped(ctx, command="solid.revolve"):
    steps = MAPPERS["Revolve"](ctx)
    assert [s["command"] for s in steps] == [command]
    return steps[0]["params"]
