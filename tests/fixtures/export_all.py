"""Makes every fixture bundle. Run it in Fusion through the Fusion MCP script tool with a stub like this:

    import runpy
    def run(_context):
        runpy.run_path(r"<repo>\\tests\\fixtures\\export_all.py", run_name="export_all")["main"]()

main(only=None) takes a list of fixture names to make. Each fixture is a new document, closed without saving.
The document that was active at the start is active again at the end."""
import glob
import importlib
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "scripts")
ADDIN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "addin", "FusionBundleExport")
ADDIN_PACKAGE = "fusion_bundle_export"


def main(only=None):
    """Makes the fixture bundles with the runner, fixtures and add-in of the worktree that holds this file.

    Fusion keeps one Python process for all worktrees, so sys.path and sys.modules can hold the files of another worktree.
    Those entries are set aside for the run. The run stops when a module still comes from another folder. sys.path and
    sys.modules are put back at the end, also after an error, so the installed add-in keeps working."""
    saved_path = list(sys.path)
    saved_modules = {name: module for name, module in sys.modules.items() if _is_managed(name)}
    try:
        for name in saved_modules:
            del sys.modules[name]
        sys.path[:0] = [SCRIPTS, ADDIN]
        for name in ("_support", "_runner", ADDIN_PACKAGE):
            importlib.import_module(name)
        _require_own_modules()
        results = []
        for path in sorted(glob.glob(os.path.join(SCRIPTS, "make_*.py"))):
            name = os.path.basename(path)[len("make_"):-len(".py")]
            if only and name not in only:
                continue
            module = runpy.run_path(path, run_name="fixture_" + name)
            results.append(_summary(name, module))
            _require_own_modules()
        print("\n".join(results))
    finally:
        sys.path[:] = saved_path
        for name in [n for n in sys.modules if _is_managed(n)]:
            del sys.modules[name]
        sys.modules.update(saved_modules)


def _is_managed(name):
    """True for the modules that live in the scripts folder or in the add-in package."""
    top = name.split(".")[0]
    return top == ADDIN_PACKAGE or os.path.isfile(os.path.join(SCRIPTS, top + ".py"))


def _require_own_modules():
    for name, module in list(sys.modules.items()):
        if _is_managed(name):
            _require_inside(name, module)


def _require_inside(name, module):
    where = os.path.normcase(os.path.realpath(getattr(module, "__file__", None) or ""))
    for folder in (SCRIPTS, ADDIN):
        root = os.path.normcase(os.path.realpath(folder))
        if where.startswith(root + os.sep):
            return
    raise RuntimeError("Module %s comes from another folder (%s). Expected a file under %s or %s."
                       % (name, getattr(module, "__file__", None), SCRIPTS, ADDIN))


def _summary(name, module):
    import io
    from contextlib import redirect_stdout
    out = io.StringIO()
    with redirect_stdout(out):
        module["run"](None)
    return out.getvalue().strip()
