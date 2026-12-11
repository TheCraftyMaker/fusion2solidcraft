"""Helpers that the feature tests share."""

import json
from pathlib import Path

import fusion as fx

import fusion_sketch as fs
from fusion2solidcraft.bundle import validate


SCHEMA = Path(__file__).resolve().parents[2] / "converter" / "fusion2solidcraft" / "schema" / "feature.schema.json"


def check_schema(record):
    assert validate(record, json.loads(SCHEMA.read_text(encoding="utf-8"))) == []


def param(expr, value):
    return fx.Obj("ModelParameter", expression=expr, value=value)


def full_extrude(**over):
    attrs = dict(operation=3, extentType=2, hasTwoExtents=False,
                 extentDefinition=fx.Obj("DistanceExtentDefinition", distance=param("5 mm", 0.5)),
                 symmetricExtent=fx.Obj("SymmetricExtentDefinition", distance=param("5 mm", 0.5), isFullLength=True),
                 taperAngle=param("0 deg", 0.0),
                 startExtent=fx.Obj("OffsetStartDefinition", offset=param("1 mm", 0.1)),
                 isSolid=True, isThinExtrude=True, thinExtrudeWallThicknessOne=param("0.5 mm", 0.05),
                 profile=fx.Coll([fs.profile()]))
    attrs.update(over)
    return fx.extrude(**attrs)
