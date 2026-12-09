"""Writes the timeline, sketches, parameters and components of a design, then calls the hooks of the later steps."""
import datetime
import os
from collections import namedtuple

from . import hooks
from .common import ROOT_DESIGN_ID, member
from .export_components import read_components
from .export_params import read_parameters
from .export_sketches import read_sketch
from .export_timeline import marker_at_end, read_timeline
from .health import broken_items, broken_message
from .zipwriter import BundleWriter

ADDIN_VERSION = "0.1.0"


class UnhealthyDesign(Exception):
    """The design has timeline items with an error or a warning. str() is the message for the user."""


def check_health(design):
    broken = broken_items(read_timeline(design))
    if broken:
        raise UnhealthyDesign(broken_message(broken))


DesignData = namedtuple("DesignData", ["items", "sketches", "parameters", "components", "complete"])


def read_design(design, progress, allow_broken=False):
    """Reads everything in one pass with the marker at the end. Raises UnhealthyDesign before the first progress call.

    allow_broken skips that gate. The items keep their health in timeline.json, so the converter still refuses them."""
    timeline = design.timeline
    with marker_at_end(timeline):
        items = read_timeline(design)
        broken = broken_items(items)
        if broken and not allow_broken:
            raise UnhealthyDesign(broken_message(broken))
        sketches = {}
        for item in items:
            i = item["index"]
            if not progress(i, len(items), item["name"]):
                return DesignData(items, sketches, None, None, False)
            if item["type"] == "Sketch":
                sketches[i] = read_sketch(i, timeline.item(i).entity)
        return DesignData(items, sketches, read_parameters(design), read_components(design), True)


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


def _write_design(design, writer, data, progress, app_version):
    writer.add_json(member("timeline.json"), {"items": data.items})
    for i, record in data.sketches.items():
        writer.add_json(member("sketches/%d.json" % i), record)
    complete = data.complete
    if complete:
        writer.add_json(member("parameters.json"), data.parameters)
        writer.add_json(member("components.json"), data.components)
        # The hooks move the marker themselves, so they run after the read phase has put it back.
        complete = (hooks.export_features(design, writer, progress) and hooks.export_results(design, writer, progress)
                    and hooks.export_final(design, writer, progress))
    writer.finish(complete, _manifest_fields(design, app_version))
    return complete


def export_design(design, writer, progress, app_version=""):
    """Writes the bundle members and finishes the file. Returns True when complete, False when the user stopped."""
    return _write_design(design, writer, read_design(design, progress), progress, app_version)


def export_file(design, path, progress, app_version=""):
    """Reads the design first, so a refused export creates no file. Raises UnhealthyDesign and writes nothing.

    The environment variable F2S_ALLOW_BROKEN=1 turns the health gate off. Only the fixture scripts set it."""
    data = read_design(design, progress, os.environ.get("F2S_ALLOW_BROKEN") == "1")
    writer = BundleWriter(path)
    try:
        return _write_design(design, writer, data, progress, app_version)
    except BaseException:
        writer.abort()
        raise
