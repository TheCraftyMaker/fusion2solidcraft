"""Converts a fixture bundle and prints its item statuses, the starting point for an entry of expected.json.

    python tests/corpus/corpus_run.py extrude sketch      # needs solidcraft-cli on PATH
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

from fusion2solidcraft.bundle import BundleRefused, load_bundle
from fusion2solidcraft.convert import convert
from fusion2solidcraft.launch import open_session
from fusion2solidcraft.report import Report

BUNDLES = Path(__file__).resolve().parents[1] / "fixtures" / "bundles"


def path_of(name):
    return str(BUNDLES / (name + ".fusion-bundle"))


def load(name):
    return load_bundle(path_of(name))


def refusal_code(name):
    """The code with which load_bundle refuses the bundle, or None when it loads."""
    try:
        load(name)
    except BundleRefused as refused:
        return refused.code
    return None


def convert_bundle(name, cli, workdir):
    """Convert the bundle in a headless SolidCraft session and return the Report."""
    report = Report()
    session = open_session(cli=cli, allow_paths=[str(workdir)])
    try:
        convert(load(name), session, report, lambda *args: None)
    finally:
        session.close()
    return report


def item_statuses(report):
    return [(i["index"], i["name"], i["status"]) for i in report.items]


def unexpected_losses(entry, report):
    """The losses of the sketches that prove a row, without the count of the degrees of freedom and the `allowed_losses` of the
    entry. The status of a sketch does not show them."""
    proofs = {index for items in entry.get("proves", {}).values() for index in items}
    allowed = ["degrees of freedom left", *entry.get("allowed_losses", [])]
    return [loss.message for i in report.items if i["index"] in proofs and i["status"] == "sketch" for loss in i["losses"]
            if not any(text in loss.message for text in allowed)]


def entry_of(report):
    """The expected.json entry for a report, without proofs."""
    return {"final_check_ok": bool(report.final_check and report.final_check["ok"]),
            "items": [{"index": i, "name": n, "status": s} for i, n, s in item_statuses(report)]}


def main(names):
    cli = shutil.which("solidcraft-cli")
    if cli is None:
        print("solidcraft-cli is not on PATH", file=sys.stderr)
        return 1
    entries = {}
    for name in names:
        with tempfile.TemporaryDirectory() as workdir:
            entries[name] = entry_of(convert_bundle(name, cli, workdir))
    print(json.dumps(entries, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
