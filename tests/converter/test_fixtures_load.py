"""Each fixture bundle is made by a script in tests/fixtures/scripts, run in Fusion through tests/fixtures/export_all.py."""
from pathlib import Path

import pytest

from fusion2solidcraft.bundle import BundleRefused, load_bundle

BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"

HEALTHY = [
    "primitives_pipe", "primitives_pipe_hollow", "primitives_pipe_cut", "primitives_solids",
    "sketch_splines", "sketch_patterns", "sketch_dimensions", "sketch_text", "sketch_3d", "sketch_surface",
    "sketch", "extrude", "extrude_other", "extrude_taper", "extrude_thin", "extrude_to", "split_body", "body_options",
    "remove", "combine",
    "fillet", "fillet_asymmetric", "fillet_chord",
    "fillet_g2", "fillet_orientation", "fillet_variable", "shell", "shell_both", "delete_face", "move",
    "offset_faces", "emboss", "copy_paste_body", "components", "construction_plane", "timeline", "construction",
    "chamfer", "chamfer_two_distances", "chamfer_angle", "chamfer_sets", "chamfer_corner", "chamfer_orientation",
    "revolve", "revolve_surface",
    "pattern", "pattern_options", "mirror", "hole", "hole_place", "hole_tap", "hole_modeled",
    "thread", "thread_internal", "thread_modeled", "thread_modeled_bore",
    "sweep", "sweep_path", "sweep_rail", "sweep_fallback", "sweep_guide",
    "loft", "loft_ends", "loft_guides",
    "face_tools_draft_plane", "face_tools_scale_uniform", "face_tools_scale_xyz", "face_tools_split_plane",
    "face_tools_split_line", "face_tools_replace_face", "face_tools_parting_one", "face_tools_parting_all",
    "rib_chain", "rib_curved", "rib_distance", "rib_one_side", "rib_other_body", "rib_outward", "rib_reversed_line",
    "rib_round_post", "rib_short", "rib_to_next", "web_chain", "web_chain_and_line", "web_cross", "web_distance",
    "web_extended", "web_flipped", "web_not_extended", "web_oblique", "web_one_side", "web_round_cup",
    "web_two_in_cup",
]


@pytest.mark.skip(reason="Fusion refuses a Derive from a design that was never saved, and the fixtures never save a design")
def test_derive_fixture_loads():
    assert (BUNDLES / "derive.fusion-bundle").is_file()


@pytest.mark.parametrize("name", HEALTHY)
def test_fixture_loads(name):
    path = BUNDLES / (name + ".fusion-bundle")
    assert path.is_file(), "run tests/fixtures/export_all.py in Fusion to make %s" % path.name
    bundle = load_bundle(str(path))
    assert bundle.timeline, "the %s design has no timeline items" % name
    assert any(p["kind"] == "user" for p in bundle.parameters()), "the %s design has no user parameter" % name
    assert bundle.export_step()


def test_every_bundle_on_disk_is_listed():
    on_disk = {p.name[: -len(".fusion-bundle")] for p in BUNDLES.glob("*.fusion-bundle")}
    assert on_disk == set(HEALTHY) | {"broken"}


def test_broken_is_refused_as_unhealthy():
    path = BUNDLES / "broken.fusion-bundle"
    assert path.is_file(), "run tests/fixtures/export_all.py in Fusion to make %s" % path.name
    with pytest.raises(BundleRefused) as err:
        load_bundle(str(path))
    assert err.value.code == "fusion/bundle.unhealthy"
    assert {i.name: i.health for i in err.value.items} == {"Extrude1": "warning", "Fillet1": "error"}
    assert all(i.name in err.value.message for i in err.value.items)
