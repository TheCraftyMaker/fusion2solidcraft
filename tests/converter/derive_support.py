"""A bundle with one Derive feature and the context that the Derive mapper gets."""

from fusion2solidcraft.bundle import load_bundle
from fusion_bundle_export.zipwriter import BundleWriter
from mapper_support import feature_context
from scbundles import FIELDS


TRANSLATE = [1, 0, 0, 5.0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def derive_feature(transform=None, at_origin=False, bodies=None):
    bodies = [{"token": "tk", "name": "Chassis", "component": "Body"}] if bodies is None else bodies
    props = {"source": {"design_id": "urn_chassis", "name": "Chassis v26", "version": 26,
                        "step": "derived/urn_chassis/final.step"},
             "bodies": bodies, "is_place_objects_at_origin": at_origin, "transform": transform}
    return {"index": 0, "name": "Derived from Chassis v26", "type": "Derive", "properties": props, "picks": []}


def derive_bundle(tmp_path, step=b"STEP-CHASSIS", feature=None, export=b"STEP-ALL", components=None):
    """A bundle with one Derive item at index 0, made with the add-in's BundleWriter. Fusion derives only from a saved
    design, so no fixture bundle has one."""
    writer = BundleWriter(str(tmp_path / "derive.fusion-bundle"))
    item = {"index": 0, "name": "Derived from Chassis v26", "type": "Derive", "health": "ok", "health_message": "",
            "suppressed": False, "group": None}
    writer.add_json("designs/d1/timeline.json", {"items": [item]})
    writer.add_json("designs/d1/features/0.json", feature or derive_feature())
    writer.add_json("designs/d1/parameters.json", {"parameters": []})
    writer.add_json("designs/d1/components.json", {"components": components or [{"id": "c1", "name": "Body"}],
                                                          "occurrences": []})
    writer.add_bytes("derived/urn_chassis/final.step", step)
    writer.add_bytes("export.step", export)
    return load_bundle(writer.finish(True, FIELDS))


def context(bundle, session):
    return feature_context(bundle, 0, session=session)
