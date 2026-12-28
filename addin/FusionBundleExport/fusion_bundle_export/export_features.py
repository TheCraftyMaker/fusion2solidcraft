"""One features/<index>.json per timeline item that is not a sketch: the API properties and the picks of the feature.

Each feature is read with the marker just before it, because Fusion gives the picks of 96 of the 236 items only there."""
from .common import member
from .export_derived import DerivedExporter
from .export_construction import CONSTRUCTION_KINDS, read_construction
from .export_picks import PICK_ERRORS, read_picks
from .export_timeline import snapshot_timeline
from .feature_properties import Reader, read_properties
from .features import PICK_FIELDS
from .features._primitive import READ_AFTER
from .linked import describe, marker_index
from .rollback import RollbackGuard


def read_feature(index, name, kind, entity):
    """The feature record of one item. Call it with the marker just before the item."""
    reader = Reader()
    props = read_properties(reader, kind, entity)
    picks, unreadable = [], []
    if kind in CONSTRUCTION_KINDS:
        extra, picks, unreadable = read_construction(reader, entity)
        props.update(extra)
    for field in PICK_FIELDS.get(kind, []):
        # Each field on its own, so a field that does not read keeps the picks of the others.
        try:
            field_picks, field_unreadable = read_picks(entity, [field])
        except PICK_ERRORS as exc:
            reader.errors.append("picks %s: %s" % (field[1], type(exc).__name__))
            continue
        picks.extend(field_picks)
        unreadable.extend(field_unreadable)
    if unreadable:
        props["unreadable_picks"] = unreadable
    if reader.errors:
        props["read_errors"] = reader.errors
    return {"index": index, "name": name, "type": kind, "properties": props, "picks": picks}


def read_linked_feature(guard, index, name, kind, linked):
    """The record of a linked item, read from the linked features. The marker goes just before the first of them.

    With several linked features the record holds the properties of the first one and lists all of them in
    `linked_from`, so the converter can refuse it."""
    guard.roll_before(marker_index(linked[0], index))
    record = read_feature(index, name, kind, linked[0])
    described = [describe(f) for f in linked]
    record["linked_from"] = described[0] if len(described) == 1 else described
    return record


def read_after(guard, record, entity, marker):
    """Reads the properties again with the marker just after the item."""
    guard.roll_after(marker)
    reader = Reader()
    props = read_properties(reader, record["type"], entity)
    if reader.errors:
        props["read_errors"] = reader.errors
    record["properties"] = props


def export_features(design, writer, progress):
    """Writes features/<index>.json for each item that is not a sketch. Returns False when the user stopped."""
    timeline, items, held, links = snapshot_timeline(design)
    derived = DerivedExporter(design, writer)
    with RollbackGuard(timeline) as guard:
        for item in items:
            i, kind = item["index"], item["type"]
            if kind in ("Sketch", "Unknown"):
                continue
            if not progress(i, len(items), "picks: " + item["name"]):
                return False
            guard.roll_before(i)
            entity = timeline.item(i).entity or held[i]
            if i in links:
                record = read_linked_feature(guard, i, item["name"], kind, links[i])
            else:
                record = read_feature(i, item["name"], kind, entity)
            if kind in READ_AFTER:
                first = links[i][0] if i in links else entity
                read_after(guard, record, first, marker_index(first, i) if i in links else i)
            if kind == "Derive":
                record["properties"].update(derived.export(guard, i, entity))
            writer.add_json(member("features/%d.json" % i), record)
    return True
