"""Fake designs that the export tests share."""

import fusion as fx

import fusion_sketch as fs
import fusion_rollback as fr


def three_item_design():
    return fx.FakeDesign([
        fx.timeline_item("Sketch1", fs.sketch("Sketch1")),
        fx.timeline_item("Extrude1", fx.Obj("ExtrudeFeature")),
        fx.timeline_item("Fillet1", fx.Obj("FilletFeature"), state=3, isSuppressed=True,
                         parentGroup=fx.Obj("TimelineGroup", name="G1")),
    ])


def marker_design(items, marker):
    design = fx.FakeDesign([])
    design.timeline = fr.MarkerTimeline(items, marker)
    return design
