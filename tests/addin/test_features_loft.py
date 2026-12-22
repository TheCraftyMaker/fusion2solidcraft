"""Loft: the sections with their end conditions, the rails or the centerline, and their picks."""
import fusion as fx

import fusion_sketch as fs
from fusion_bundle_export.export_features import read_feature
from feature_support import check_schema, param


def condition(kind="LoftFreeEndCondition", **attrs):
    return fx.Obj(kind, **attrs)


def section(entity, end=None):
    return fx.Obj("LoftSection", entity=entity, endCondition=end)


def rail(entity, centerline=False):
    return fx.Obj("LoftCenterLineOrRail", entity=entity, isCenterLine=centerline, edgeCondition=0)


def loft(sections, rails=(), **over):
    attrs = dict(operation=3, isSolid=True, isClosed=False, loftSections=fx.Coll(sections),
                 centerLineOrRails=fx.Coll(rails), participantBodies=fx.Coll([]))
    attrs.update(over)
    return fx.Obj("LoftFeature", **attrs)


def read(feature):
    rec = read_feature(4, "Loft1", "Loft", feature)
    check_schema(rec)
    return rec


def roles(rec):
    return [(p["kind"], p["role"]) for p in rec["picks"]]


def sketch_point(x, y, z):
    sketch = fx.Obj("Sketch", timelineObject=fx.Obj("TimelineObject", index=2))
    return fx.Obj("SketchPoint", parentSketch=sketch, worldGeometry=fx.P(x, y, z))


def test_sections_keep_their_order_and_name_their_picks():
    face = fx.face(fx.body())
    rec = read(loft([section(fs.profile(), condition()), section(face, condition())]))
    assert roles(rec) == [("profile", "section.0"), ("face", "section.1")]
    assert rec["properties"]["sections"] == [
        {"entity": "Profile", "condition": {"type": "LoftFreeEndCondition"}},
        {"entity": "BRepFace", "condition": {"type": "LoftFreeEndCondition"}},
    ]
    assert rec["properties"]["operation"] == "NewBody" and rec["properties"]["is_closed"] is False
    assert rec["properties"]["is_solid"] is True and rec["properties"]["rails"] == []


def test_a_middle_section_has_no_condition():
    rec = read(loft([section(fs.profile(), condition()), section(fs.profile()), section(fs.profile(), condition())]))
    assert rec["properties"]["sections"][1] == {"entity": "Profile", "condition": None}


class NoCondition:
    """A section whose end condition Fusion raises on, as it does for one that is not at an end of the loft."""

    objectType = "adsk::fusion::LoftSection"

    def __init__(self, entity):
        self.entity = entity

    @property
    def endCondition(self):
        raise RuntimeError("3 : no end condition")


def test_a_middle_or_closed_loft_section_without_a_readable_condition_is_complete():
    rec = read(loft([section(fs.profile(), condition()), NoCondition(fs.profile()), section(fs.profile(), condition())]))
    assert rec["properties"]["sections"][1] == {"entity": "Profile", "condition": None}
    assert "incomplete" not in rec["properties"]
    closed = read(loft([NoCondition(fs.profile()) for _ in range(3)], isClosed=True))
    assert [s["condition"] for s in closed["properties"]["sections"]] == [None, None, None]


def test_an_end_section_of_an_open_loft_whose_condition_cannot_be_read_is_reported():
    rec = read(loft([NoCondition(fs.profile()), section(fs.profile(), condition())]))
    assert rec["properties"]["sections"] is None


def test_end_conditions_record_their_angle_and_weight():
    direction = condition("LoftDirectionEndCondition", angle=param("30 deg", 0.5236), weight=param("1.5", 1.5))
    tangent = condition("LoftTangentEndCondition", weight=param("2", 2.0))
    rec = read(loft([section(fs.profile(), direction), section(fs.profile(), tangent)]))
    first, last = [s["condition"] for s in rec["properties"]["sections"]]
    assert first == {"type": "LoftDirectionEndCondition", "angle": {"expression": "30 deg", "value": 0.5236},
                     "weight": {"expression": "1.5", "value": 1.5}}
    assert last == {"type": "LoftTangentEndCondition", "weight": {"expression": "2", "value": 2.0}}


def test_a_sketch_point_section_is_a_world_point_with_its_sketch():
    rec = read(loft([section(fs.profile(), condition()),
                     section(sketch_point(1, 2, 3), condition("LoftPointSharpEndCondition"))]))
    assert rec["picks"][1] == {"kind": "point", "sketch_index": 2, "point_cm": [1, 2, 3], "role": "section.1"}
    assert rec["properties"]["sections"][1]["entity"] == "SketchPoint"


def test_a_section_of_several_profiles_picks_each():
    many = fx.Obj("ObjectCollection", count=2, item=[fs.profile(), fs.profile()].__getitem__)
    rec = read(loft([section(many, condition()), section(fs.profile(), condition())]))
    assert roles(rec) == [("profile", "section.0"), ("profile", "section.0"), ("profile", "section.1")]


def test_rails_and_centerline_record_their_curves():
    owner = fx.body()
    path_items = [fx.Obj("PathEntity", entity=fx.edge(owner)), fx.Obj("PathEntity", entity=fx.edge(owner))]
    path = fx.Obj("Path", count=2, item=path_items.__getitem__)
    rec = read(loft([section(fs.profile(), condition()), section(fs.profile(), condition())],
                    rails=[rail(path), rail(fx.edge(owner), centerline=True)]))
    assert rec["properties"]["rails"] == [{"entity": "Path", "is_centerline": False},
                                          {"entity": "BRepEdge", "is_centerline": True}]
    assert roles(rec)[2:] == [("edge", "rail.0"), ("edge", "rail.0"), ("edge", "rail.1")]


def test_participants_of_a_cut_are_picked():
    body = fx.body("Plate", "Base")
    rec = read(loft([section(fs.profile(), condition()), section(fs.profile(), condition())], operation=1,
                    participantBodies=fx.Coll([body])))
    assert roles(rec)[-1] == ("body", "participant") and rec["properties"]["operation"] == "Cut"


def test_a_section_that_does_not_read_is_listed():
    broken = section(fx.Obj("Mystery"), condition())
    rec = read(loft([section(fs.profile(), condition()), broken]))
    assert rec["properties"]["unreadable_picks"] == ["Mystery"]


def test_unreadable_sections_are_a_read_error():
    rec = read(loft([], loftSections=fx.Raises()))
    assert any("loftSections" in e for e in rec["properties"]["read_errors"])
