"""Runs a fixture script inside Fusion: builds a design with the fixture's build function and exports it with the add-in.

Each fixture is a new design in a new document. The add-in writes it to tests/fixtures/bundles, and the document is closed
without saving. The document that was active at the start is made active again at the end."""
import os
import sys

import adsk.core
import adsk.fusion

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLES = os.path.join(os.path.dirname(HERE), "bundles")
ADDIN = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "addin", "FusionBundleExport")


def _load_addin_export():
    """Imports fusion_bundle_export.export from this repository's add-in folder, fresh, so an edited file is used.

    Raises when the module comes from another folder."""
    for name in [n for n in sys.modules if n == "fusion_bundle_export" or n.startswith("fusion_bundle_export.")]:
        del sys.modules[name]
    if sys.path[:1] != [ADDIN]:
        sys.path.insert(0, ADDIN)
    from fusion_bundle_export import export
    where = os.path.normcase(os.path.realpath(export.__file__))
    if not where.startswith(os.path.normcase(os.path.realpath(ADDIN)) + os.sep):
        raise RuntimeError("The add-in module comes from another folder (%s). Expected a file under %s." % (export.__file__, ADDIN))
    return export


def new_design(app):
    """A new parametric design in a new document. The new document becomes the active one."""
    doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    design.designType = adsk.fusion.DesignTypes.ParametricDesignType
    return doc, design


def assert_healthy(design):
    bad = []
    tl = design.timeline
    states = adsk.fusion.FeatureHealthStates
    fine = (states.HealthyFeatureHealthState, states.SuppressedFeatureHealthState)
    for i in range(tl.count):
        item = tl.item(i)
        if item.healthState not in fine:
            bad.append("%d %s state=%s %s" % (i, item.name, item.healthState, item.errorOrWarningMessage))
    if bad:
        raise RuntimeError("fixture design is not healthy: " + "; ".join(bad))


def run_fixture(name, build, allow_broken=False, out_dir=BUNDLES):
    """Builds a design with build(design), exports it with the add-in and closes it without saving.

    Returns a one-line summary. allow_broken sets F2S_ALLOW_BROKEN for the export of a design that has a broken item."""
    app = adsk.core.Application.get()
    export = _load_addin_export()
    origin = app.activeDocument
    doc, design = new_design(app)
    previous = os.environ.get("F2S_ALLOW_BROKEN")
    try:
        build(design)
        if not allow_broken:
            assert_healthy(design)
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, name + ".fusion-bundle")
        if allow_broken:
            os.environ["F2S_ALLOW_BROKEN"] = "1"
        complete = export.export_file(design, path, lambda *a: True, app.version)
        return "%s: complete=%s items=%d bytes=%d" % (name, complete, design.timeline.count, os.path.getsize(path))
    finally:
        if previous is None:
            os.environ.pop("F2S_ALLOW_BROKEN", None)
        else:
            os.environ["F2S_ALLOW_BROKEN"] = previous
        try:
            doc.close(False)
        finally:
            if origin is not None:
                origin.activate()


def run_refusal(name, build, out_dir=BUNDLES):
    """Builds a design and runs the add-in on it without F2S_ALLOW_BROKEN. Returns the refusal message of the add-in.

    Raises when the add-in does not refuse the design or when it writes a file."""
    app = adsk.core.Application.get()
    export = _load_addin_export()
    origin = app.activeDocument
    doc, design = new_design(app)
    previous = os.environ.pop("F2S_ALLOW_BROKEN", None)
    try:
        build(design)
        path = os.path.join(out_dir, name + "-refused.fusion-bundle")
        try:
            export.export_file(design, path, lambda *a: True, app.version)
        except export.UnhealthyDesign as err:
            if os.path.exists(path):
                raise RuntimeError("the add-in refused the design but wrote " + path)
            return str(err)
        raise RuntimeError("the add-in did not refuse the design")
    finally:
        if previous is not None:
            os.environ["F2S_ALLOW_BROKEN"] = previous
        try:
            doc.close(False)
        finally:
            if origin is not None:
                origin.activate()
