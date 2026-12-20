"""Bundle builders for the converter tests: timeline items, sketches, extrude features and the bundle file itself."""

from typing import NamedTuple, Optional, Tuple

import pytest

from fusion_bundle_export.zipwriter import BundleWriter

FIELDS = {
    "root_design_id": "d1",
    "fusion_version": "2707.1.23",
    "addin_version": "0.1.0",
    "exported_at": "2026-12-09T10:00:00Z",
    "design": {"name": "Body", "lineage_urn": None, "version": 1},
}
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def timeline_item(index, name, type_, health="ok", suppressed=False):
    return {"index": index, "name": name, "type": type_, "health": health, "health_message": "",
            "suppressed": suppressed, "group": None}


def rect_sketch(index, name="Sketch1", w=2.0, h=1.0):
    """A sketch of one w x h cm rectangle on the XY plane."""
    pts = [[0, 0, 0], [w, 0, 0], [w, h, 0], [0, h, 0]]
    curves = [{"id": "l%d" % i, "type": "SketchLine", "construction": False, "reference": False,
               "geometry": {"start": pts[i], "end": pts[(i + 1) % 4]}, "projected_from": None} for i in range(4)]
    return {"index": index, "name": name, "plane": {"type": "ConstructionPlane", "name": "XY"}, "transform": IDENTITY,
            "curves": curves, "points": [], "constraints": [], "dimensions": []}


def user_param(name, expression, value, unit):
    """A user parameter record as the add-in writes it. The value is in Fusion API units: cm for lengths."""
    return {"name": name, "kind": "user", "expression": expression, "value": value, "unit": unit, "owner": None,
            "role": None}


def model_param(name, expression, value, unit, made_by):
    """A model parameter record. `made_by` is (timeline index of the feature that owns it, role)."""
    owner, role = made_by
    return {"name": name, "kind": "model", "expression": expression, "value": value, "unit": unit, "owner": owner,
            "role": role}


class Extent(NamedTuple):
    """The extent of an extrude: its type, and the distance of each side as (expression, value in cm)."""

    kind: str = "OneSide"
    one: Tuple[str, float] = ("5 mm", 0.5)
    two: Optional[Tuple[str, float]] = None


def distance(expression_and_value):
    expression, value = expression_and_value
    return {"type": "DistanceExtentDefinition", "distance": {"expression": expression, "value": value}}


def profile_pick(sketch=0, point=(1.0, 0.5, 0.0), area=2.0):
    """The profile pick of an extrude. The default is the whole rect_sketch(0): its area centroid in world cm and its
    area in cm2."""
    return {"kind": "profile", "sketch_index": sketch, "point_cm": list(point), "area_cm2": area, "role": "profile"}


def extrude_feature(index, name, operation="NewBody", extent=Extent(), picks=None, **extra):
    """An Extrude record as the add-in writes it (schema/features/extrude.schema.json). `picks` defaults to the default
    profile_pick(). Other keywords replace a property of the record."""
    props = {
        "operation": operation,
        "extent_type": extent.kind,
        "has_two_extents": extent.two is not None,
        "extent_one": distance(extent.one),
        "extent_two": None,
        "taper_angle_one": {"expression": "0 deg", "value": 0.0},
        "taper_angle_two": None,
        "start_extent": {"type": "ProfilePlaneStartDefinition"},
        "is_solid": True,
        "is_thin_extrude": False,
    }
    if extent.two is not None:
        props["extent_two"] = distance(extent.two)
        props["taper_angle_two"] = {"expression": "0 deg", "value": 0.0}
    props.update(extra)
    return {"index": index, "name": name, "type": "Extrude", "properties": props,
            "picks": [profile_pick()] if picks is None else list(picks)}


class DesignFiles(NamedTuple):
    """The files of a bundle that describe the whole design."""

    parameters: Tuple = ()
    components: Optional[list] = None
    export: bytes = b"STEP-ALL"


@pytest.fixture
def make_bundle(tmp_path):
    """Write a bundle and return its path. The records are dicts keyed by timeline index. The other keywords are the
    fields of DesignFiles."""
    count = [0]

    def make(timeline, features=None, sketches=None, results=None, steps=None, **design_files):
        design = DesignFiles(**design_files)
        count[0] += 1
        path = tmp_path / ("b%d.fusion-bundle" % count[0])
        writer = BundleWriter(str(path))
        writer.add_json("designs/d1/timeline.json", {"items": timeline})
        for i, f in (features or {}).items():
            writer.add_json("designs/d1/features/%d.json" % i, f)
        for i, s in (sketches or {}).items():
            writer.add_json("designs/d1/sketches/%d.json" % i, s)
        for i, r in (results or {}).items():
            writer.add_json("designs/d1/results/%d.json" % i, {"index": i, "bodies": r})
        for i, data in (steps or {}).items():
            writer.add_bytes("designs/d1/results/%d.step" % i, data)
        writer.add_json("designs/d1/parameters.json", {"parameters": design.parameters or []})
        writer.add_json("designs/d1/components.json",
                        {"components": design.components or [{"id": "c1", "name": "Body"}], "occurrences": []})
        writer.add_bytes("export.step", design.export)
        return writer.finish(True, FIELDS)

    return make
