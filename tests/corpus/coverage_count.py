"""Counts the rows of docs/coverage.md per status. Each `done` row needs a proof in expected.json.

    python tests/corpus/coverage_count.py [--coverage docs/coverage.md] [--expected tests/corpus/expected.json]

A row has an id in its first column. A bundle of expected.json proves a row with `"proves": {"<id>": [<item index>, ...]}`.
Each named item must have converted, be a sketch or be suppressed as in Fusion. The entry "final" names a whole design: its final check must pass.
A bundle that the converter refuses is listed under `refused` with its code and its own `proves` list of row ids.
Exit code 1 when a problem is found, 0 otherwise."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATUSES = ("done", "partial", "no-export", "no-mapper", "no-sc", "out")
PROVING = ("converted", "sketch", "suppressed")


def parse_rows(text):
    """The rows of every table that has an Id column: dicts with id, item and status."""
    rows, in_table = [], False
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.startswith("|") else None
        if cells is None:
            in_table = False
        elif cells[0] == "Id":
            in_table = True
        elif in_table and set(cells[0]) != {"-"}:
            if not cells[0] or len(cells) != 7:
                raise ValueError("a row of the coverage table has no id or has a wrong number of cells: " + line)
            rows.append({"id": cells[0], "item": cells[1], "status": cells[-1].strip("`")})
    return rows


def count(rows):
    return {s: sum(1 for r in rows if r["status"] == s) for s in STATUSES}


def summary_counts(text):
    """The counts of the Summary table, with the total under the key `total`."""
    section = text.split("## Summary", 1)[1].split("\n## ", 1)[0]
    found = re.findall(r"^\| `?([a-z-]+|Total)`? \| (\d+) \|$", section, re.MULTILINE)
    return {("total" if k == "Total" else k): int(v) for k, v in found}


def _proof_problems(row_id, refs, name, entry, items):
    for ref in refs:
        if ref == "final":
            if not entry.get("final_check_ok"):
                yield f"{row_id}: bundle {name} is cited for the final check, and its final check does not pass"
        elif ref not in items:
            yield f"{row_id}: bundle {name} has no item {ref}"
        elif items[ref]["status"] not in PROVING:
            yield f"{row_id}: item {ref} of bundle {name} is {items[ref]['status']}, so it proves nothing"


def _id_problems(rows):
    seen = set()
    for row in rows:
        if row["id"] in seen:
            yield f"the id {row['id']} is used twice"
        seen.add(row["id"])


def _summary_problems(rows, text):
    summary, counted = summary_counts(text), count(rows)
    for status in STATUSES:
        if summary.get(status) != counted[status]:
            yield f"summary says {summary.get(status)} for {status}, the tables have {counted[status]}"
    if summary.get("total") != len(rows):
        yield f"summary says {summary.get('total')} rows in total, the tables have {len(rows)}"


def _bundle_proofs(expected, ids, proved):
    """Yields the problems of the proofs of the bundles and adds each good proof to `proved`."""
    for name, entry in sorted(expected["bundles"].items()):
        items = {i["index"]: i for i in entry["items"]}
        for row_id, refs in entry.get("proves", {}).items():
            if row_id not in ids:
                yield f"bundle {name} proves an unknown row: {row_id}"
                continue
            bad = list(_proof_problems(row_id, refs, name, entry, items))
            yield from bad
            if refs and not bad:
                proved.add(row_id)


def _refused_proofs(expected, ids, proved):
    for name, entry in sorted(expected.get("refused", {}).items()):
        for row_id in entry.get("proves", []):
            if row_id in ids:
                proved.add(row_id)
            else:
                yield f"refused bundle {name} proves an unknown row: {row_id}"


def problems(rows, expected, text):
    ids = {r["id"] for r in rows}
    proved = set()
    found = list(_id_problems(rows)) + list(_summary_problems(rows, text))
    found += _bundle_proofs(expected, ids, proved)
    found += _refused_proofs(expected, ids, proved)
    found += [f"{r['id']} is done and no corpus item proves it: {r['item']}"
              for r in rows if r["status"] == "done" and r["id"] not in proved]
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--coverage", default=str(ROOT / "docs" / "coverage.md"))
    parser.add_argument("--expected", default=str(Path(__file__).resolve().parent / "expected.json"))
    args = parser.parse_args(argv)
    text = Path(args.coverage).read_text(encoding="utf-8")
    expected = json.loads(Path(args.expected).read_text(encoding="utf-8"))
    rows = parse_rows(text)
    counted = count(rows)
    for status in STATUSES:
        print(f"{status:<10} {counted[status]:>4}")
    print(f"{'total':<10} {len(rows):>4}")
    found = problems(rows, expected, text)
    for line in found:
        print("PROBLEM: " + line)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
