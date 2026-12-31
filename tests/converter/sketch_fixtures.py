"""Steps of the sketches in the fixture bundles, by command."""
from pathlib import Path

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.params import ParamMap
from fusion2solidcraft.sketch_offsets import OffsetSteps
from fusion2solidcraft.sketches import SketchBuild

BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"


def fixture_sketch(bundle, index):
    """The sketch record at a timeline index of a fixture bundle, and the parameters of the design."""
    loaded = load_bundle(str(BUNDLES / (bundle + ".fusion-bundle")))
    return loaded.sketch(index), ParamMap(loaded.parameters())


def built(record, params, refused=None, join=True, index=0):
    """The finished SketchBuild of a record. `refused` maps the key of an optional step to the reason of its refusal."""
    made = SketchBuild(index, record, params, lambda token: "Body1", OffsetSteps(refused or {}, join=join))
    made.build()
    return made


def params_of(made, command):
    return [s["params"] for s in made.out.steps if s["command"] == command]


def messages(made):
    return [loss.message for loss in made.out.losses]
