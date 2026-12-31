"""Converts each fixture bundle with solidcraft-cli and compares the report with expected.json."""
import json
from pathlib import Path

import corpus_run
import pytest

from fusion2solidcraft.report import Loss, Report

EXPECTED = json.loads((Path(__file__).resolve().parent / "expected.json").read_text(encoding="utf-8"))


def test_every_bundle_on_disk_has_an_entry():
    on_disk = {p.name[: -len(".fusion-bundle")] for p in corpus_run.BUNDLES.glob("*.fusion-bundle")}
    assert on_disk == set(EXPECTED["bundles"]) | set(EXPECTED["refused"])


@pytest.mark.parametrize("name", sorted(EXPECTED["bundles"]))
def test_entry_lists_each_timeline_item(name):
    bundle = corpus_run.load(name)
    entry = EXPECTED["bundles"][name]
    assert [(i["index"], i["name"]) for i in entry["items"]] == [(i.index, i.name) for i in bundle.timeline]


@pytest.mark.parametrize("name", sorted(EXPECTED["refused"]))
def test_refused_bundle_gives_its_code(name):
    assert corpus_run.refusal_code(name) == EXPECTED["refused"][name]["code"]


def test_a_refused_constraint_in_a_proving_sketch_is_unexpected():
    report = Report()
    losses = [Loss("c", 0, "SolidCraft refused sketch.constraint.polygon"), Loss("c", 0, "S has 3 degrees of freedom left in SolidCraft"),
              Loss("c", 0, "a known loss")]
    report.items = [{"index": n, "name": "S", "status": "sketch", "losses": losses} for n in (0, 1)]
    entry = {"proves": {"cst-polygon": [0]}, "allowed_losses": ["known"]}
    assert corpus_run.unexpected_losses(entry, report) == ["SolidCraft refused sketch.constraint.polygon"]


@pytest.mark.solidcraft
@pytest.mark.parametrize("name", sorted(EXPECTED["bundles"]))
def test_live_bundle_matches_expected(name, solidcraft_cli, tmp_path):
    report = corpus_run.convert_bundle(name, solidcraft_cli, tmp_path)
    entry = EXPECTED["bundles"][name]
    assert report.error is None, report.error
    assert corpus_run.item_statuses(report) == [(i["index"], i["name"], i["status"]) for i in entry["items"]]
    assert corpus_run.unexpected_losses(entry, report) == []
    assert report.final_check["ok"] is entry["final_check_ok"], report.final_check
