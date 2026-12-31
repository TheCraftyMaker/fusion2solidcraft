"""Plastic Boss: the types of the shank, the hole and the ribs, the sizes, and the sketch points that place it."""
from ..common import iterate, point
from ..feature_reading import enum_of
from ._parameter import with_role

_SHAPE = {0: "Blank", 1: "ConstantDiameter", 2: "ConstantThickness"}
_ALIGNMENT = {0: "Flat", 1: "StepOut", 2: "StepIn"}
_HOLE_TYPE = {0: "Simple", 1: "Counterbore", 2: "Countersink"}
_HOLE_EXTENT = {0: "Through", 1: "BlindFull", 2: "BlindDepth"}
_RIB_TYPE = {0: "None", 1: "Chamfer", 2: "Fillet"}

_TYPES = (("shape", "shapeType", _SHAPE), ("alignment", "alignmentType", _ALIGNMENT), ("hole_type", "holeType", _HOLE_TYPE),
          ("hole_extent", "holeExtentType", _HOLE_EXTENT), ("rib_type", "ribType", _RIB_TYPE))

# The record key and the BossFeature attribute of each size.
_SIZES = (
    ("offset", "offset"), ("offset_clearance", "offsetClearance"), ("diameter", "diameter"), ("draft_angle", "draftAngle"),
    ("alignment_diameter", "alignmentDiameter"), ("alignment_depth", "alignmentDepth"),
    ("alignment_draft_angle", "alignmentDraftAngle"), ("hole_diameter", "holeDiameter"),
    ("hole_draft_angle", "holeDraftAngle"), ("hole_depth", "holeDepth"), ("hole_major_diameter", "holeMajorDiameter"),
    ("hole_major_depth", "holeMajorDepth"), ("hole_major_draft_angle", "holeMajorDraftAngle"),
    ("hole_countersink_angle", "holeCountersinkAngle"), ("root_radius", "rootRadius"), ("tip_radius", "tipRadius"),
    ("alignment_tip_radius", "alignmentTipRadius"), ("alignment_root_radius", "alignmentRootRadius"),
    ("hole_start_radius", "holeStartRadius"), ("hole_end_radius", "holeEndRadius"),
    ("hole_major_tip_radius", "holeMajorTipRadius"), ("hole_major_root_radius", "holeMajorRootRadius"),
    ("rib_length", "ribLength"), ("rib_offset", "ribOffset"), ("rib_thickness", "ribThickness"),
    ("rib_draft_angle", "ribDraftAngle"), ("rib_outer_draft_angle", "ribOuterDraftAngle"), ("rib_cut_size", "ribCutSize"),
    ("rib_chamfer_angle", "ribChamferAngle"), ("rib_tip_radius", "ribTipRadius"), ("rib_root_radius", "ribBlendRadius"),
    ("rib_rotation", "ribRotation"), ("rib_total_angle", "ribTotalAngle"), ("rib_count", "ribCount"))


def _sketch_points(definition):
    return [{"sketch_index": p.parentSketch.timelineObject.index, "point_cm": point(p.worldGeometry)}
            for p in iterate(definition.sketchPoints)]


def read(r, f):
    record = {key: r.get(f, attr, enum_of(table)) for key, attr, table in _TYPES}
    record.update({
        "direction": r.get(f, "direction", point),
        "is_direction_flipped": r.get(f, "isDirectionFlipped", bool),
        "is_geometry_opposite": r.get(f, "isGeometryOpposite", bool),
        "sketch_points": r.get(f, "positionDefinition", _sketch_points),
        "sizes": {key: r.get(f, attr, with_role) for key, attr in _SIZES},
    })
    return record


def register(readers):
    readers.add("Boss", read=read)
