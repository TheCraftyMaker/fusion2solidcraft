"""Runs the cases of a fixture script. Each case is its own design and bundle, <fixture>_<case>.

F2S_CASE names one case to run, as <fixture>_<case>. Without it, all cases run. A case that needs the Fusion Design
Extension is skipped when the user has none."""
import os

import _runner as r


NO_EXTENSION = "Design Extension"


def run(name, cases):
    builds = {"%s_%s" % (name, build.__name__): build for build in cases}
    only = os.environ.get("F2S_CASE")
    if only and only not in builds:
        raise ValueError("unknown case %r. The cases are: %s" % (only, ", ".join(builds)))
    for bundle in [only] if only else list(builds):
        try:
            print(r.run_fixture(bundle, builds[bundle]))
        except RuntimeError as err:
            if NO_EXTENSION not in str(err):
                raise
            print("%s: skipped, it needs the Fusion Design Extension" % bundle)
