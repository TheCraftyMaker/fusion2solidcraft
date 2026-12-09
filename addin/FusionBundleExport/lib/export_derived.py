"""Derive features. DeriveFeature.bodies is empty in the API, so the add-in finds the derived bodies as the bodies that
appear in the design when the marker passes the feature, and writes the final geometry of the source design as STEP."""
import os
import re
import tempfile

from .common import iterate, matrix, native_token

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]")


def design_bodies(design):
    """Native token, name and component of every body of every component, keyed by component and name."""
    bodies = {}
    for comp in iterate(design.allComponents):
        for b in iterate(comp.bRepBodies):
            native = getattr(b, "nativeObject", None) or b
            bodies[(comp.name, native.name)] = {"token": native_token(b), "name": native.name, "component": comp.name}
    return bodies


def _source_id(derive, index):
    ref = getattr(derive, "documentReference", None)
    data_file = getattr(ref, "dataFile", None) if ref is not None else None
    raw = getattr(data_file, "id", None) or getattr(data_file, "name", None) or "derive%d" % index
    return _UNSAFE.sub("_", raw)


def step_bytes(design):
    """STEP of the root component of a design, through a temporary file."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "final.step")
        manager = design.exportManager
        if not manager.execute(manager.createSTEPExportOptions(path, design.rootComponent)):
            raise RuntimeError("STEP export of the derive source failed")
        with open(path, "rb") as fh:
            return fh.read()


class DerivedExporter:
    def __init__(self, design, writer):
        self._design = design
        self._writer = writer
        self._written = set()

    def export(self, guard, index, derive):
        """Returns the properties for the feature record. Writes derived/<design-id>/final.step once per source."""
        guard.roll_before(index)
        before = design_bodies(self._design)
        guard.roll_after(index)
        after = design_bodies(self._design)
        bodies = [rec for key, rec in after.items() if key not in before]
        source_id = _source_id(derive, index)
        member = "derived/%s/final.step" % source_id
        if member not in self._written:
            self._writer.add_bytes(member, step_bytes(derive.sourceDesign))
            self._written.add(member)
        ref = getattr(derive, "documentReference", None)
        data_file = getattr(ref, "dataFile", None) if ref is not None else None
        transform = getattr(derive, "transform", None)
        return {
            "source": {"design_id": source_id, "name": getattr(data_file, "name", None),
                       "version": getattr(data_file, "versionNumber", None), "step": member},
            "bodies": bodies,
            "is_place_objects_at_origin": bool(getattr(derive, "isPlaceObjectsAtOrigin", False)),
            "transform": matrix(transform) if transform is not None else None,
        }
