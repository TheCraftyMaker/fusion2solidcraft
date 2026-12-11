"""Makes every fixture bundle. Run it in Fusion through the Fusion MCP script tool with a stub like this:

    import runpy
    def run(_context):
        runpy.run_path(r"<repo>\\tests\\fixtures\\export_all.py", run_name="export_all")["main"]()

main(only=None) takes a list of fixture names to make. Each fixture is a new document, closed without saving.
The document that was active at the start is active again at the end."""
import glob
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "scripts")


def main(only=None):
    if SCRIPTS not in sys.path:
        sys.path.insert(0, SCRIPTS)
    for name in ("_support", "_runner"):
        sys.modules.pop(name, None)
    results = []
    for path in sorted(glob.glob(os.path.join(SCRIPTS, "make_*.py"))):
        name = os.path.basename(path)[len("make_"):-len(".py")]
        if only and name not in only:
            continue
        module = runpy.run_path(path, run_name="fixture_" + name)
        results.append(_summary(name, module))
    print("\n".join(results))


def _summary(name, module):
    import io
    from contextlib import redirect_stdout
    out = io.StringIO()
    with redirect_stdout(out):
        module["run"](None)
    return out.getvalue().strip()
