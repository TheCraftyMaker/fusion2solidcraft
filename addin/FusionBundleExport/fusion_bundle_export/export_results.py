"""results/<index>.json and results/<index>.step: the bodies that a feature reports, read with the marker just after it."""
import os
import tempfile

from .export_derived import step_bytes
from .common import iterate, log, member, native_token, point
from .export_timeline import marker_at_end, snapshot_timeline
from .linked import marker_index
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
        self._scratch.activate()
        try:
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "result.step")
                manager = self._design.exportManager
                if not manager.execute(manager.createSTEPExportOptions(path, root)):
                    raise RuntimeError("STEP export of a result failed")
                with open(path, "rb") as fh:
                    return fh.read()
        finally:
            try:
                for b in added:
                    b.deleteMe()
            finally:
                # The marker moves on the origin design, which must be the active document again.
                self._origin.activate()

    def close(self):
        """Closes the scratch document without saving and re-activates the origin. The origin is activated also when the
        close fails, and the close error is raised after it."""
        scratch, self._scratch = self._scratch, None
        try:
            if scratch is not None:
                scratch.close(False)
        finally:
            if self._origin is not None:
                self._origin.activate()


def new_step_exporter():
    return ScratchStepExporter()


def _linked_bodies(guard, index, linked):
    """The bodies of the linked features, each read with the marker just after its own feature."""
    bodies = []
    for feature in linked:
        guard.roll_after(marker_index(feature, index))
        bodies.extend(iterate(getattr(feature, "bodies", None)))
    return bodies


class _LazyStepExporter:
    """Opens the scratch document at the first export, so a design with no result bodies never creates one."""

    def __init__(self):
        self._exporter = None

    def export(self, bodies):
        if self._exporter is None:
            self._exporter = new_step_exporter()
        return self._exporter.export(bodies)

    def close(self):
        if self._exporter is not None:
            self._exporter.close()


def _write_results(writer, progress, snapshot, steps):
    timeline, items, held, links = snapshot
    with RollbackGuard(timeline) as guard:
        for item in items:
            i = item["index"]
            if item["type"] in ("Sketch", "Unknown"):
                continue
            if not progress(i, len(items), "results: " + item["name"]):
                return False
            if i in links:
                bodies = _linked_bodies(guard, i, links[i])
            else:
                guard.roll_after(i)
                entity = timeline.item(i).entity or held[i]
                bodies = iterate(getattr(entity, "bodies", None))
            if not bodies:
                continue
            writer.add_json(member("results/%d.json" % i), {"index": i, "bodies": [body_record(b) for b in bodies]})
            writer.add_bytes(member("results/%d.step" % i), steps.export(bodies))
    return True


def _close_after_failure(steps):
    """Closes the scratch document while another error is in flight. A close error must not replace that error, so it
    goes to the log."""
    try:
        steps.close()
    except Exception:  # pylint: disable=broad-exception-caught
        log.exception("The scratch document did not close after the export stopped")


def export_results(design, writer, progress):
    """Writes the result files of each item that reports bodies. Returns False when the user stopped."""
    snapshot = snapshot_timeline(design)
    steps = _LazyStepExporter()
    try:
        done = _write_results(writer, progress, snapshot, steps)
    except BaseException:
        _close_after_failure(steps)
        raise
    steps.close()
    return done


def export_final(design, writer, progress):
    """Writes export.step: the final geometry of the root component and its sub-components, with the marker at the end."""
    timeline = design.timeline
    with marker_at_end(timeline):
        writer.add_bytes("export.step", step_bytes(design))
    return True
