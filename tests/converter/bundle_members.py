"""Members of a bundle, written to a zip by the add-in's writer or by hand."""

import hashlib
import json
import zipfile

from fusion_bundle_export.zipwriter import BundleWriter


FIELDS = {
    "root_design_id": "d1",
    "fusion_version": "2707.1.23",
    "addin_version": "0.1.0",
    "exported_at": "2026-12-09T10:00:00Z",
    "design": {"name": "Body", "lineage_urn": None, "version": 13},
}


def timeline_item(index, name="Sketch1", health="ok", message=""):
    return {"index": index, "name": name, "type": "Sketch", "health": health, "health_message": message,
            "suppressed": False, "group": None}


def good_members(items=None):
    items = items if items is not None else [timeline_item(0)]
    return {
        "designs/d1/timeline.json": {"items": items},
        "designs/d1/features/1.json": {"index": 1, "name": "Extrude1", "type": "Extrude",
                                         "properties": {"operation": "NewBody", "extent_type": "OneSide", "extent_one": None},
                                       "picks": [{"kind": "body", "token": "t1", "name": "Body1", "component": "Body"}]},
        "designs/d1/sketches/0.json": {"index": 0, "name": "Sketch1", "plane": {"type": "ConstructionPlane", "name": "XY"},
                                       "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], "curves": [],
                                       "points": [], "constraints": [], "dimensions": []},
        "designs/d1/parameters.json": {"parameters": [
            {"name": "detail_depth", "kind": "user", "expression": "1 mm", "value": 0.1, "unit": "mm",
             "owner": None, "role": None}]},
        "designs/d1/components.json": {"components": [{"id": "c1", "name": "Body"}], "occurrences": []},
        "designs/d1/results/1.json": {"index": 1, "bodies": [
            {"token": "t1", "name": "Body1", "component": "Body", "faces": 6, "edges": 12, "volume_cm3": 1.0,
             "area_cm2": 6.0, "bbox_cm": [0, 0, 0, 1, 1, 1]}]},
        "designs/d1/results/1.step": b"STEP-1",
        "export.step": b"STEP-ALL",
        "derived/d0/final.step": b"STEP-D0",
    }


def write_bundle(path, members, complete=True):
    writer = BundleWriter(str(path))
    for name, content in members.items():
        if isinstance(content, bytes):
            writer.add_bytes(name, content)
        else:
            writer.add_json(name, content)
    return writer.finish(complete, FIELDS)


def write_raw_zip(path, members, manifest_members=None, manifest_extra=None):
    """Write a zip by hand so a test can break one rule of the format."""
    manifest = dict(FIELDS, format="fusion-bundle/1", complete=True, units={"length": "cm", "angle": "rad"},
                    members=[{"path": n, "sha256": hashlib.sha256(d).hexdigest(), "size": len(d)}
                             for n, d in (manifest_members or members).items()])
    manifest.update(manifest_extra or {})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest))
        for name, data in members.items():
            z.writestr(name, data)
    return str(path)
