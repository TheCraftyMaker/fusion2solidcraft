"""Hole: the type and tap type, the sizes, the extent, where it starts and which way it drills, and its thread."""
from ..common import iterate, point, short_type
from ..feature_reading import enum_of, expr
from ._thread import thread_record

_HOLE_TYPE = {0: "Simple", 1: "Counterbore", 2: "Countersink"}
_TAP_TYPE = {0: "Simple", 1: "Clearance", 2: "Tapped", 3: "TaperTapped"}
_FIT = {0: "Close", 1: "Normal", 2: "Loose"}
_EDGE_POSITION = {0: "Start", 1: "Mid", 2: "End"}

# The record key and the HoleFeature attribute of each size. A hole type has only its own sizes.
_SIZES = (("diameter", "holeDiameter"), ("tip_angle", "tipAngle"), ("cb_diameter", "counterboreDiameter"),
          ("cb_depth", "counterboreDepth"), ("cs_diameter", "countersinkDiameter"), ("cs_angle", "countersinkAngle"))


def _optional(reader, obj, attr, convert):
    return reader.get(obj, attr, convert) if hasattr(obj, attr) else None


def _extent(reader, definition):
    return {"type": short_type(definition),
            "distance": _optional(reader, definition, "distance", expr),
            "offset": _optional(reader, definition, "offset", expr)}


def _placement(reader, definition):
    record = {"type": short_type(definition)}
    if record["type"] == "PlaneAndOffsetsHolePositionDefinition":
        record["offset_one"] = reader.get(definition, "offsetOne", expr)
        record["offset_two"] = reader.get(definition, "offsetTwo", expr)
    if record["type"] == "OnEdgeHolePositionDefinition":
        record["edge_position"] = reader.get(definition, "position", enum_of(_EDGE_POSITION))
    return record


def _sketch_points(definition):
    """The sketch points that the holes stand on: the index of the sketch and the world point of each."""
    one = getattr(definition, "sketchPoint", None)
    points = [one] if one is not None else iterate(getattr(definition, "sketchPoints", None))
    return [{"sketch_index": p.parentSketch.timelineObject.index, "point_cm": point(p.worldGeometry)} for p in points]


def _drill_diameter(feature):
    """The diameter of the narrowest cylinder of the hole, or None when Fusion gives no faces."""
    radii = [f.geometry.radius for f in iterate(feature.sideFaces) if short_type(f.geometry) == "Cylinder"]
    return 2 * min(radii) if radii else None


def _clearance(reader, feature):
    info = reader.get(feature, "clearanceHoleInfo")
    if info is None:
        return None
    return {"standard": reader.get(info, "standard"), "fastener_type": reader.get(info, "fastenerType"),
            "size": reader.get(info, "size"), "fit": reader.get(info, "fit", enum_of(_FIT))}


def _thread(reader, feature, tap_type):
    if tap_type not in ("Tapped", "TaperTapped"):
        return None
    thread = reader.get(feature, "thread")
    info = reader.get(thread, "threadInfo") if thread is not None else reader.get(feature, "tappedHoleInfo")
    return thread_record(reader, info, thread) if info is not None else None


def read(r, f):
    record = {"hole_type": r.get(f, "holeType", enum_of(_HOLE_TYPE)),
              "tap_type": r.get(f, "holeTapType", enum_of(_TAP_TYPE))}
    for key, attr in _SIZES:
        record[key] = r.get(f, attr, expr)
    definition = r.get(f, "holePositionDefinition")
    record.update({
        "extent": r.get(f, "extentDefinition", lambda d: _extent(r, d)),
        "position": r.get(f, "position", point),
        "direction": r.get(f, "direction", point),
        "is_default_direction": r.get(f, "isDefaultDirection", bool),
        "placement": _placement(r, definition) if definition is not None else None,
        "sketch_points": r.get(f, "holePositionDefinition", _sketch_points) or [],
        "clearance": _clearance(r, f) if record["tap_type"] == "Clearance" else None,
        "thread": _thread(r, f, record["tap_type"]),
        "drill_diameter_cm": r.get(f, "sideFaces", lambda _: _drill_diameter(f)),
    })
    return record


def register(readers):
    definition = "holePositionDefinition."
    readers.add("Hole", read=read, picks=[
        ("participantBodies", "participant"), ("extentDefinition.entity", "to"), ("extentDefinition.toEntity", "to"),
        (definition + "edgeOne", "ref1"), (definition + "edgeTwo", "ref2"), (definition + "centerEdge", "center")])
