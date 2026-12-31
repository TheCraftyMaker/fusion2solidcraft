"""The records of sketch constraints, dimensions, splines and texts that hold more than a list of entities."""
import fusion as fx

import fusion_sketch as fs
from fusion2solidcraft.bundle import load_schema, validate
from fusion_bundle_export.export_sketches import read_sketch

SCHEMA = load_schema("sketch")


def read(**collections):
    data = read_sketch(0, fs.sketch(**collections))
    assert validate(data, SCHEMA) == []
    return data


def _param(expression, value):
    return fx.Param("d1", expression, value)


def _rows(count):
    return [fs.line((0, y, 0), (1, y, 0)) for y in range(count)]


def test_rectangular_pattern_records_directions_and_created_entities():
    seed, copy, axis = _rows(3)
    pattern = fx.Obj("RectangularPatternConstraint", entities=[seed], createdEntities=[copy], directionOneEntity=axis,
                     directionTwoEntity=None, quantityOne=_param("n", 2.0), quantityTwo=_param("1", 1.0),
                     distanceOne=_param("10 mm", 1.0), distanceTwo=_param("0 mm", 0.0), isSymmetricInDirectionOne=True,
                     isSymmetricInDirectionTwo=False, distanceType=1, isSuppressed=[False])
    record = read(curves=[seed, copy, axis], constraints=[pattern])["constraints"][0]
    assert record["entities"] == ["c0"]
    assert record["pattern"] == {
        "created": ["c1"], "suppressed": [False], "distance_type": "spacing",
        "directions": [
            {"entity": "c2", "quantity": {"expression": "n", "value": 2.0},
             "distance": {"expression": "10 mm", "value": 1.0}, "symmetric": True},
            {"entity": None, "quantity": {"expression": "1", "value": 1.0},
             "distance": {"expression": "0 mm", "value": 0.0}, "symmetric": False}]}


def test_circular_pattern_records_center_and_angle():
    seed, copy = _rows(2)
    pattern = fx.Obj("CircularPatternConstraint", entities=[seed], createdEntities=[copy], centerPoint=seed.startSketchPoint,
                     quantity=_param("2", 2.0), totalAngle=_param("180 deg", 3.14), isSymmetric=False, isSuppressed=[])
    record = read(curves=[seed, copy], constraints=[pattern])["constraints"][0]
    assert record["pattern"] == {
        "created": ["c1"], "suppressed": [], "center": "c0.start", "quantity": {"expression": "2", "value": 2.0},
        "angle": {"expression": "180 deg", "value": 3.14}, "symmetric": False}


def test_unreadable_pattern_keeps_the_entities():
    seed, = _rows(1)
    data = read(curves=[seed], constraints=[fx.Obj("CircularPatternConstraint", entities=[seed], isSuppressed=fx.Raises())])
    assert data["constraints"] == [{"type": "CircularPattern", "entities": ["c0"]}]
    assert data["read_errors"] == ["constraint 0 pattern: RuntimeError"]


def test_points_and_polygon_constraints_name_their_points():
    a, b = _rows(2)
    level = fx.Obj("HorizontalPointsConstraint", pointOne=a.startSketchPoint, pointTwo=b.endSketchPoint)
    polygon = fx.Obj("PolygonConstraint", points=[a.startSketchPoint, a.endSketchPoint, b.endSketchPoint])
    constraints = read(curves=[a, b], constraints=[level, polygon])["constraints"]
    assert constraints == [{"type": "HorizontalPoints", "entities": ["c0.start", "c1.end"]},
                           {"type": "Polygon", "entities": ["c0.start", "c0.end", "c1.end"]}]


def test_surface_constraint_and_dimension_record_the_surface():
    a, = _rows(1)
    plane = fx.Obj("ConstructionPlane", name="YZ")
    on = fx.Obj("LineOnPlanarSurfaceConstraint", line=a, planarSurface=plane)
    far = fx.Obj("SketchDistanceBetweenPointAndSurfaceDimension", point=a.endSketchPoint, surface=plane,
                 parameter=_param("10 mm", 1.0))
    data = read(curves=[a], constraints=[on], dimensions=[far])
    surface = {"kind": "plane", "token": plane.entityToken, "name": "YZ"}
    assert data["constraints"] == [{"type": "LineOnPlanarSurface", "entities": ["c0"], "surface": surface}]
    assert data["dimensions"][0]["entities"] == ["c0.end"]
    assert data["dimensions"][0]["surface"] == surface


def test_dimension_records_orientation_driven_state_and_entity_order():
    a, b = _rows(2)
    level = fx.Obj("SketchLinearDimension", entityOne=a, entityTwo=b, orientation=2, isDriving=False,
                   parameter=_param("10 mm", 1.0))
    across = fx.Obj("SketchLinearDiameterDimension", line=a, entityTwo=b, isDriving=True, parameter=_param("20 mm", 2.0))
    dimensions = read(curves=[a, b], dimensions=[level, across])["dimensions"]
    assert dimensions == [
        {"type": "Linear", "entities": ["c0", "c1"], "expression": "10 mm", "value": 1.0, "orientation": "vertical",
         "driven": True},
        {"type": "LinearDiameter", "entities": ["c0", "c1"], "expression": "20 mm", "value": 2.0}]


def test_driven_dimension_without_a_parameter_keeps_its_value():
    a, = _rows(1)
    driven = fx.Obj("SketchLinearDimension", entityOne=a, isDriving=False, parameter=None, value=1.5)
    assert read(curves=[a], dimensions=[driven])["dimensions"] == [
        {"type": "Linear", "entities": ["c0"], "expression": "", "value": 1.5, "driven": True}]


def test_curves_that_share_an_end_are_listed_as_joined():
    a, b = fs.line((0, 0, 0), (1, 0, 0)), fs.line((1, 0, 0), (1, 1, 0))
    b.startSketchPoint = a.endSketchPoint
    assert read(curves=[a, b])["joined"] == [["c0.end", "c1.start"]]


def test_fitted_spline_keeps_its_fit_points():
    spline = fs.curve("SketchFittedSpline", fs.nurbs(3, [(0, 0, 0), (1, 1, 0)], [0, 0, 1, 1]),
                      fitPoints=fx.Coll([fx.Obj("SketchPoint", geometry=fx.P(0, 0)), fx.Obj("SketchPoint", geometry=fx.P(1, 1))]))
    assert read(curves=[spline])["curves"][0]["geometry"]["fit_points"] == [[0, 0, 0], [1, 1, 0]]


def test_conic_keeps_its_apex_and_rho():
    conic = fs.curve("SketchConicCurve", fs.nurbs(2, [(0, 0, 0), (1, 1, 0), (2, 0, 0)], [0, 0, 0, 1, 1, 1], [1.0, 2.0, 1.0]),
                     apexSketchPoint=fx.Obj("SketchPoint", geometry=fx.P(1, 1)), rhoValue=0.6)
    geometry = read(curves=[conic])["curves"][0]["geometry"]
    assert (geometry["apex"], geometry["rho"]) == ([1, 1, 0], 0.6)


def _outline(*ends):
    a, b = ends
    evaluator = fx.Obj("CurveEvaluator3D", getParameterExtents=lambda: (True, 0.0, 1.0),
                       getPointAtParameter=lambda t: (True, fx.P(*(b if t else a))))
    return fx.Obj("Line3D", evaluator=evaluator)


def _text(definition, **attrs):
    return fx.Obj("SketchText", text="HI", height=0.5, angle=0.0, fontName="Arial", definition=definition, **attrs)


def test_text_records_its_box_style_flips_and_ink():
    side, = _rows(1)
    box = fx.Obj("MultiLineTextDefinition", rectangleLines=[side], horizontalAlignment=1, verticalAlignment=2,
                 characterSpacing=10.0)
    text = _text(box, position=fx.P(1, 2), textStyle=3, isHorizontalFlip=False, isVerticalFlip=True,
                 asCurves=lambda: [_outline((1, 2, 0), (3, 2, 0)), _outline((3, 2, 0), (2, 5, 0))])
    geometry = read(curves=[side], texts=[text])["curves"][1]["geometry"]
    assert geometry["layout"] == {"kind": "box", "box": ["c0"], "vertical": 2, "horizontal": 1, "spacing": 10.0}
    assert (geometry["style"], geometry["flip"], geometry["ink"]) == (3, [False, True], [1, 2, 3, 5])


def test_the_ink_is_read_after_the_bounding_box():
    """Fusion gives no outline for a text whose extrude is the last feature, until the bounding box of the text is read."""
    class Text(fx.Obj):
        @property
        def boundingBox(self):
            self.asCurves = lambda: [_outline((1, 2, 0), (3, 5, 0))]

    box = fx.Obj("AlongPathTextDefinition", path=None, isAbovePath=True, horizontalAlignment=0, characterSpacing=0.0)
    text = Text("SketchText", text="HI", height=0.5, angle=0.0, fontName="Arial", definition=box, asCurves=lambda: [])
    assert read(texts=[text])["curves"][0]["geometry"]["ink"] == [1, 2, 3, 5]


def test_text_on_a_path_names_the_path_curve():
    path, = _rows(1)
    along = fx.Obj("AlongPathTextDefinition", path=path, isAbovePath=True, horizontalAlignment=0, characterSpacing=0.0)
    geometry = read(curves=[path], texts=[_text(along, position=fx.P(1, 2))])["curves"][1]["geometry"]
    assert geometry["layout"] == {"kind": "along_path", "path": "c0", "above": True, "horizontal": 0, "spacing": 0.0}
