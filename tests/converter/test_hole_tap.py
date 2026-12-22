"""Tapped and clearance holes: the thread, the drill diameter, the fastener and the options that fall back."""
import pytest

from hole_support import context, expr, hole, mapped, thread
from hole_cases import one, refused


def tapped(**over):
    record = over.pop("thread", thread())
    return hole(tap_type="Tapped", thread=record, **over)


def test_a_tapped_hole(make_bundle):
    params = one(make_bundle, tapped())
    assert (params["thread"], params["thread_class"], params["diameter"]) == ("M6x1", "6H", "4.917 mm")
    assert "hand" not in params and "thread_depth" not in params and "modeled" not in params


def test_a_left_hand_modeled_thread_with_a_length(make_bundle):
    record = tapped(thread=thread(is_right_handed=False, is_modeled=True, is_full_length=False, length=expr("4 mm", 0.4),
                                  offset=expr("0 mm", 0.0), **{"class": ""}))
    params = one(make_bundle, record)
    assert (params["hand"], params["modeled"], params["thread_depth"]) == ("left", True, "4 mm")
    assert "thread_class" not in params


def test_a_modeled_thread_says_that_the_two_programs_cut_it_differently(make_bundle):
    ctx = context(make_bundle, tapped(thread=thread(is_modeled=True)))
    mapped(ctx)
    assert any("modeled thread" in note for note in ctx.warnings)


def test_a_thread_offset_falls_back(make_bundle):
    record = tapped(thread=thread(is_full_length=False, length=expr("4 mm", 0.4), offset=expr("1 mm", 0.1)))
    refused(make_bundle, record, "thread offset")


def test_a_tapped_hole_without_thread_data_falls_back(make_bundle):
    refused(make_bundle, tapped(thread=None), "thread")


def clearance(standard="ISO", size="M6", fit="Normal", diameter=0.66):
    info = {"standard": standard, "fastener_type": "Hex Head Bolt", "size": size, "fit": fit}
    return hole(tap_type="Clearance", clearance=info, diameter=expr("%g mm" % (diameter * 10), diameter))


def test_an_iso_clearance_hole_keeps_its_fastener(make_bundle):
    params = one(make_bundle, clearance())
    assert (params["clearance"], params["fit"]) == ("M6", "normal") and "diameter" not in params


@pytest.mark.parametrize("record", [clearance(standard="Ansi Unified", size="1/4"), clearance(diameter=0.68)])
def test_another_clearance_hole_keeps_fusions_diameter(make_bundle, record):
    ctx = context(make_bundle, record)
    params = mapped(ctx)[0]
    assert "clearance" not in params and params["diameter"] == record["properties"]["diameter"]["expression"]
    assert any("clearance" in note for note in ctx.warnings)


@pytest.mark.parametrize("field", ["is_modeled", "is_full_length"])
def test_a_thread_without_its_settings_falls_back(make_bundle, field):
    refused(make_bundle, tapped(thread=thread(**{field: None})), "thread settings")


def test_a_taper_tapped_hole_takes_the_standard_drill(make_bundle):
    record = tapped()
    record["properties"]["tap_type"] = "TaperTapped"
    assert "diameter" not in one(make_bundle, record)


def test_a_tapped_hole_without_a_minor_diameter_takes_the_standard_drill_and_says_so(make_bundle):
    ctx = context(make_bundle, tapped(thread=thread(minor_diameter_cm=None)))
    assert "diameter" not in mapped(ctx)[0]
    assert any("standard drill" in note for note in ctx.warnings)
