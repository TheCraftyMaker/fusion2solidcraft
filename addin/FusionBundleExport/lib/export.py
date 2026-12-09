"""Writes the timeline, sketches, parameters and components of a design, then calls the hooks of the later steps."""
import datetime

from . import hooks
from .common import ROOT_DESIGN_ID, member
from .export_components import read_components
from .export_params import read_parameters
from .export_sketches import read_sketch
from .export_timeline import read_timeline
from .health import broken_items, broken_message
from .zipwriter import BundleWriter

ADDIN_VERSION = "0.1.0"


class UnhealthyDesign(Exception):
    """The design has timeline items with an error or a warning. str() is the message for the user."""


def check_health(design):
    broken = broken_items(read_timeline(design))
    if broken:
        raise UnhealthyDesign(broken_message(broken))


def _manifest_fields(design, app_version):
    doc = design.parentDocument
    data_file = getattr(doc, "dataFile", None)
    return {
        "root_design_id": ROOT_DESIGN_ID,
        "fusion_version": app_version,
        "addin_version": ADDIN_VERSION,
        "exported_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "design": {
            "name": doc.name,
            "lineage_urn": data_file.id if data_file else None,
            "version": data_file.versionNumber if data_file else None,
        },
    }


def export_design(design, writer, progress, app_version=""):
    """Writes the bundle members and finishes the file. Returns True when complete, False when the user stopped."""
    check_health(design)
    items = read_timeline(design)
    total = len(items)
    writer.add_json(member("timeline.json"), {"items": items})
    complete = True
    timeline = design.timeline
    for item in items:
        i = item["index"]
        if not progress(i, total, item["name"]):
            complete = False
            break
        if item["type"] == "Sketch":
            writer.add_json(member("sketches/%d.json" % i), read_sketch(i, timeline.item(i).entity))
    if complete:
        writer.add_json(member("parameters.json"), read_parameters(design))
        writer.add_json(member("components.json"), read_components(design))
        complete = hooks.export_features(design, writer, progress) and hooks.export_results(design, writer, progress)
    writer.finish(complete, _manifest_fields(design, app_version))
    return complete


def export_file(design, path, progress, app_version=""):
    """Checks health before any file exists, then exports to path. Raises UnhealthyDesign and writes nothing."""
    check_health(design)
    writer = BundleWriter(path)
    try:
        return export_design(design, writer, progress, app_version)
    except BaseException:
        writer.abort()
        raise
