"""results/<index>.json and results/<index>.step: the bodies that a feature reports, read with the marker just after it."""
import os
import tempfile

from .export_derived import step_bytes
from .common import iterate, member, native_token, point
from .export_timeline import marker_at_end, read_timeline
from .rollback import RollbackGuard


def body_record(body):
    native = getattr(body, "nativeObject", None) or body
    box = body.boundingBox
    return {
        "token": native_token(body), "name": native.name, "component": native.parentComponent.name,
        "faces": body.faces.count, "edges": body.edges.count, "volume_cm3": body.volume, "area_cm2": body.area,
        "bbox_cm": point(box.minPoint) + point(box.maxPoint),
    }


class ScratchStepExporter:
    """Fusion exports STEP only for a component. This copies bodies into a scratch document, exports it and closes the
    document without saving."""

    def __init__(self):
        import adsk.core
        import adsk.fusion
        self._core, self._fusion = adsk.core, adsk.fusion
        app = adsk.core.Application.get()
        self._app = app
        self._origin = app.activeDocument
        self._brep = adsk.fusion.TemporaryBRepManager.get()
        self._scratch = None
        self._design = None

    def _open(self):
        if self._scratch is None:
            self._scratch = self._app.documents.add(self._core.DocumentTypes.FusionDesignDocumentType)
            self._design = self._fusion.Design.cast(self._scratch.products.itemByProductType("DesignProductType"))
            self._design.designType = self._fusion.DesignTypes.DirectDesignType

    def export(self, bodies):
        copies = [self._brep.copy(b) for b in bodies]
        self._open()
        root = self._design.rootComponent
        added = [root.bRepBodies.add(c) for c in copies]
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "result.step")
                manager = self._design.exportManager
                if not manager.execute(manager.createSTEPExportOptions(path, root)):
                    raise RuntimeError("STEP export of a result failed")
                with open(path, "rb") as fh:
                    return fh.read()
        finally:
            for b in added:
                b.deleteMe()

    def close(self):
        if self._scratch is not None:
            self._scratch.close(False)
            self._scratch = None
            if self._origin is not None:
                self._origin.activate()


def new_step_exporter():
    return ScratchStepExporter()


def export_results(design, writer, progress):
    """Writes the result files of each item that reports bodies. Returns False when the user stopped."""
    timeline = design.timeline
    with marker_at_end(timeline):
        items = read_timeline(design)
        held = [timeline.item(i).entity for i in range(timeline.count)]
    exporter = None
    try:
        with RollbackGuard(timeline) as guard:
            for item in items:
                i = item["index"]
                if item["type"] in ("Sketch", "Unknown"):
                    continue
                if not progress(i, len(items), "results: " + item["name"]):
                    return False
                guard.roll_after(i)
                entity = timeline.item(i).entity or held[i]
                bodies = iterate(getattr(entity, "bodies", None))
                if not bodies:
                    continue
                writer.add_json(member("results/%d.json" % i), {"index": i, "bodies": [body_record(b) for b in bodies]})
                if exporter is None:
                    exporter = new_step_exporter()
                writer.add_bytes(member("results/%d.step" % i), exporter.export(bodies))
    finally:
        if exporter is not None:
            exporter.close()
    return True


def export_final(design, writer, progress):
    """Writes export.step: the final geometry of the root component and its sub-components, with the marker at the end."""
    timeline = design.timeline
    with marker_at_end(timeline):
        writer.add_bytes("export.step", step_bytes(design))
    return True
