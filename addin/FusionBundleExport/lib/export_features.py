"""One features/<index>.json per timeline item that is not a sketch: the API properties and the picks of the feature.

Each feature is read with the marker just before it, because Fusion gives the picks of 96 of the 236 items only there."""
from .common import iterate, matrix, member, short_type
from .export_derived import DerivedExporter
from .export_picks import read_picks
from .export_timeline import marker_at_end, read_timeline
from .linked import describe, linked_objects, marker_index
from .rollback import RollbackGuard

# Fusion enum values by name. A value that is not in a table is written as the number.
_OPERATION = {0: "Join", 1: "Cut", 2: "Intersect", 3: "NewBody", 4: "NewComponent"}
_EXTENT_TYPE = {0: "OneSide", 1: "TwoSides", 2: "Symmetric"}
_DIRECTION = {0: "Positive", 1: "Negative", 2: "Symmetric"}
_SHELL_TYPE = {0: "Sharp", 1: "Rounded"}
_FILLET_TYPE = {0: "Rule", 1: "Constant", 2: "Chord", 3: "Variable", 4: "FullRound"}

# (attribute, role) pairs of the entities that a feature type picks.
PICK_FIELDS = {
    "Extrude": [("profile", "profile"), ("participantBodies", "participant")],
    "SplitBody": [("splitBodies", "bodies"), ("splittingTool", "tool")],
    "Remove": [("itemToRemove", "item")],
    "Combine": [("targetBody", "target"), ("toolBodies", "tools")],
    "Fillet": [("edgeSets", "edges")],
    "Shell": [("inputEntities", "inputs")],
    "DeleteFace": [("deletedFaces", "faces")],
    "Move": [("inputEntities", "inputs")],
    "OffsetFaces": [("inputFaces", "faces")],
    "Emboss": [("inputFaces", "faces"), ("profiles", "profiles")],
    "CopyPasteBody": [("sourceBody", "source")],
}


class _Reader:
    """Reads attributes of one feature. A failed read is recorded in `errors` and does not stop the export."""

    def __init__(self):
        self.errors = []

    def get(self, obj, attr, convert=None):
        try:
            value = getattr(obj, attr)
            return convert(value) if convert and value is not None else value
        except Exception as exc:
            self.errors.append("%s: %s" % (attr, type(exc).__name__))
            return None


def _enum(table):
    return lambda value: table.get(int(value), int(value))


def _expr(parameter):
    return {"expression": parameter.expression, "value": parameter.value}


def _extent(definition):
    """An extent definition: its class name and, when it has a distance, the distance as an expression."""
    rec = {"type": short_type(definition)}
    distance = getattr(definition, "distance", None)
    if distance is not None:
        rec["distance"] = _expr(distance)
    for flag in ("isFullLength", "isPositiveDirection"):
        if hasattr(definition, flag):
            rec[flag] = bool(getattr(definition, flag))
    if hasattr(definition, "direction"):  # AllExtentDefinition
        rec["direction"] = _enum(_DIRECTION)(definition.direction)
    return rec


def _start_extent(definition):
    rec = {"type": short_type(definition)}
    offset = getattr(definition, "offset", None)
    if offset is not None:
        rec["offset"] = _expr(offset)
    return rec


def _extrude(r, f):
    two = bool(r.get(f, "hasTwoExtents"))
    extent_type = r.get(f, "extentType", _enum(_EXTENT_TYPE))
    # A TwoSides extent definition has no distance: the two sides are extentOne and extentTwo.
    two_sides = extent_type == "TwoSides"
    props = {
        "operation": r.get(f, "operation", _enum(_OPERATION)),
        "extent_type": extent_type,
        "has_two_extents": two,
        "extent_one": r.get(f, "extentOne" if two_sides else "extentDefinition", _extent),
        "extent_two": r.get(f, "extentTwo", _extent) if two or two_sides else None,
        "taper_angle_one": r.get(f, "taperAngleOne", _expr) if two else r.get(f, "taperAngle", _expr),
        "taper_angle_two": r.get(f, "taperAngleTwo", _expr) if two else None,
        "start_extent": r.get(f, "startExtent", _start_extent),
        "is_solid": r.get(f, "isSolid", bool),
        "is_thin_extrude": r.get(f, "isThinExtrude", bool),
    }
    if extent_type == "Symmetric" and props["extent_one"] is not None:
        # The symmetric extentDefinition is a DistanceExtentDefinition; the full-length flag is on symmetricExtent.
        full = r.get(f, "symmetricExtent", lambda s: bool(s.isFullLength))
        if full is not None:
            props["extent_one"]["isFullLength"] = full
    if props["is_thin_extrude"]:
        props["thin_wall_thickness_one"] = r.get(f, "thinExtrudeWallThicknessOne", _expr)
        props["thin_wall_thickness_two"] = r.get(f, "thinExtrudeWallThicknessTwo", _expr) if two else None
    return props


def _fillet(r, f):
    sets = []
    for edge_set in iterate(r.get(f, "edgeSets")):
        radius = getattr(edge_set, "radius", None)
        sets.append({"type": short_type(edge_set), "radius": _expr(radius) if radius is not None else None})
    return {
        "fillet_feature_type": r.get(f, "filletFeatureType", _enum(_FILLET_TYPE)),
        "is_g2": r.get(f, "isG2", bool),
        "is_rolling_ball_corner": r.get(f, "isRollingBallCorner", bool),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
        "edge_sets": sets,
    }


def _shell(r, f):
    return {
        "shell_type": r.get(f, "shellType", _enum(_SHELL_TYPE)),
        "inside_thickness": r.get(f, "insideThickness", _expr),
        "outside_thickness": r.get(f, "outsideThickness", _expr),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
    }


def _emboss(r, f):
    return {
        "depth": r.get(f, "depth", _expr),
        "horizontal_distance": r.get(f, "horizontalDistance", _expr),
        "vertical_distance": r.get(f, "verticalDistance", _expr),
        "rotation_angle": r.get(f, "rotationAngle", _expr),
        "is_tangent_chain": r.get(f, "isTangentChain", bool),
    }


_PROPERTIES = {
    "Extrude": _extrude,
    "Fillet": _fillet,
    "Shell": _shell,
    "Emboss": _emboss,
    "SplitBody": lambda r, f: {"is_splitting_tool_extended": r.get(f, "isSplittingToolExtended", bool)},
    "Combine": lambda r, f: {"operation": r.get(f, "operation", _enum(_OPERATION)),
                             "is_keep_tool_bodies": r.get(f, "isKeepToolBodies", bool),
                             "is_new_component": r.get(f, "isNewComponent", bool)},
    "OffsetFaces": lambda r, f: {"distance": r.get(f, "distance", _expr)},
    "Move": lambda r, f: {"transform": r.get(f, "transform", matrix)},
}


def read_feature(index, name, kind, entity):
    """The feature record of one item. Call it with the marker just before the item."""
    reader = _Reader()
    props = _PROPERTIES[kind](reader, entity) if kind in _PROPERTIES else {}
    picks, unreadable = [], []
    for field in PICK_FIELDS.get(kind, []):
        # Each field on its own, so a field that does not read keeps the picks of the others.
        try:
            field_picks, field_unreadable = read_picks(entity, [field])
        except Exception as exc:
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


def export_features(design, writer, progress):
    """Writes features/<index>.json for each item that is not a sketch. Returns False when the user stopped."""
    timeline = design.timeline
    with marker_at_end(timeline):
        items = read_timeline(design)
        held = [timeline.item(i).entity for i in range(timeline.count)]
        links = linked_objects(items, held)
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
            if kind == "Derive":
                record["properties"].update(derived.export(guard, i, entity))
            writer.add_json(member("features/%d.json" % i), record)
    return True
