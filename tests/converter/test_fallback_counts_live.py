"""Fallbacks in a live SolidCraft session whose STEP does not give one body for each body of the result."""
import re

import pytest

from fusion2solidcraft.report import FALLBACK
from sclive import converted_live, live_step
from scbundles import timeline_item
from scshapes import Box, box_cm, lumped

LEFT, RIGHT = Box(0, 0, 0, 10, 10, 5), Box(20, 0, 0, 30, 10, 5)
THICKEN = {"index": 0, "name": "Thicken1", "type": "Thicken", "properties": {}, "picks": []}


def two_solids(cli, folder):
    """STEP bytes of one body with two lumps, as SolidCraft writes it: one solid for each lump."""
    session_boxes = [[10, 10, 5, [0, 0, 0]], [10, 10, 5, [20, 0, 0]]]
    data = live_step(cli, folder, session_boxes)
    assert len(re.findall(rb"MANIFOLD_SOLID_BREP\s*\(", data)) == 2
    return data


def without_loop(text, face):
    return re.sub(r"(#%s\s*=\s*ADVANCED_FACE\s*\(\s*'[^']*'\s*,\s*)\([^)]*\)" % face, r"\1()", text)


def with_second_solid_unreadable(data):
    """The STEP with a second solid that the SolidCraft reader cannot build: its shell keeps one face without a loop."""
    text = data.decode("latin-1")
    shell = re.findall(r"MANIFOLD_SOLID_BREP\s*\(\s*'[^']*'\s*,\s*#(\d+)", text)[1]
    faces = re.search(r"#%s\s*=\s*CLOSED_SHELL\s*\(\s*'[^']*'\s*,\s*\(([^)]*)\)" % shell, text)
    face = faces.group(1).split(",")[0].strip()
    text = text[:faces.start(1)] + face + text[faces.end(1):]
    return without_loop(text, face[1:]).encode("latin-1")


def with_second_solid_open(data):
    """The STEP with a second solid that the SolidCraft reader imports as surfaces: one of its faces has no loop."""
    text = data.decode("latin-1")
    shell = re.findall(r"MANIFOLD_SOLID_BREP\s*\(\s*'[^']*'\s*,\s*#(\d+)", text)[1]
    face = re.search(r"#%s\s*=\s*CLOSED_SHELL\s*\(\s*'[^']*'\s*,\s*\(\s*#(\d+)" % shell, text).group(1)
    return without_loop(text, face).encode("latin-1")


def bundle_of(make_bundle, result, step, export):
    return make_bundle([timeline_item(0, "Thicken1", "Thicken")], features={0: THICKEN}, results={0: result},
                       steps={0: step}, export=export)


@pytest.mark.solidcraft
def test_live_a_body_with_two_lumps_keeps_both(solidcraft_cli, make_bundle, tmp_path):
    data = two_solids(solidcraft_cli, tmp_path)
    path = bundle_of(make_bundle, [lumped("ta", "A", LEFT, RIGHT)], data, data)
    with converted_live(solidcraft_cli, path) as (session, report):
        assert report.items[0]["status"] == FALLBACK
        assert sorted(session.body_names()) == ["A", "A (2)"]
        assert report.final_check["ok"], report.final_check


@pytest.mark.solidcraft
def test_live_a_solid_that_solidcraft_cannot_read_costs_only_its_body(solidcraft_cli, make_bundle, tmp_path):
    data = two_solids(solidcraft_cli, tmp_path)
    result = [box_cm("ta", "A", LEFT), box_cm("tc", "C", RIGHT)]
    path = bundle_of(make_bundle, result, with_second_solid_unreadable(data), data)
    with converted_live(solidcraft_cli, path) as (session, report):
        assert session.body_names() == ["A"]
        assert not report.final_check["ok"]
        assert any("C (token tc)" in w for w in report.warnings), report.warnings
        assert "solid 'B': not imported: " in report.items[0]["losses"][-1].message


@pytest.mark.solidcraft
def test_live_a_solid_that_comes_in_as_surfaces_is_reported(solidcraft_cli, make_bundle, tmp_path):
    data = two_solids(solidcraft_cli, tmp_path)
    result = [box_cm("ta", "A", LEFT), box_cm("tc", "C", RIGHT)]
    path = bundle_of(make_bundle, result, with_second_solid_open(data), data)
    with converted_live(solidcraft_cli, path) as (session, report):
        assert session.body_names() == ["A", "C"]
        message = report.items[0]["losses"][-1].message
        assert "solid 'B': imported as surfaces: " in message and "solid 'B': left out: face #" in message
