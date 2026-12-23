"""A step log for a fixture that can crash Fusion.

With F2S_TRACE set to a file path, each step is written to that file before it starts and flushed to disk, so the last line
names the step that did not return. Without the variable, nothing is written."""
import functools
import importlib
import os
import time


def step(text):
    path = os.environ.get("F2S_TRACE")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as fh:
        fh.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
        fh.flush()
        os.fsync(fh.fileno())


def wrap(owner, name, label):
    """Replaces owner.name with a version that logs label first."""
    original = getattr(owner, name)

    @functools.wraps(original)
    def traced(*args, **kwargs):
        step(label)
        return original(*args, **kwargs)

    setattr(owner, name, traced)


def wrap_export_file(export):
    """Logs the start, each progress call and the end of export.export_file."""
    original = export.export_file

    def export_file(design, path, progress, app_version=""):
        def traced(done, total, label):
            step("export: item %d %s" % (done, label))
            return progress(done, total, label)

        step("export: start")
        result = original(design, path, traced, app_version)
        step("export: done")
        return result

    export.export_file = export_file


def _wrap_addin(export):
    hooks = importlib.import_module("fusion_bundle_export.hooks")
    results = importlib.import_module("fusion_bundle_export.export_results")
    for name in ("export_features", "export_results", "export_final"):
        wrap(hooks, name, "export: " + name)
    exporter = results.ScratchStepExporter
    for name in ("_open", "export", "close"):
        wrap(exporter, name, "scratch document: " + name.lstrip("_"))
    wrap(results, "step_bytes", "export: final STEP")
    wrap_export_file(export)


def instrument(runner):
    """Logs the document calls of the runner and the export steps of the add-in that it loads."""
    wrap(runner, "new_design", "new document")
    load = runner._load_addin_export  # pylint: disable=protected-access

    def load_traced():
        export = load()
        _wrap_addin(export)
        step("build: start")
        return export

    runner._load_addin_export = load_traced  # pylint: disable=protected-access
