"""Box, Cylinder, Sphere and Torus to their SolidCraft commands, from the faces of the Fusion feature."""
import pytest

from fusion2solidcraft.context import BodyMap, NotMapped
from fusion2solidcraft.fallback import apply_fallback
from fusion2solidcraft.report import Loss
from mapper_support import against, steps_of
from primitive_support import box_faces, context, face
from scbundles import model_param, user_param
from scfakes import FakeSession
from scshapes import Box, box_cm, box_mm

NEW = [box_cm("t9", "Body1", Box(0, 0, 0, 20, 30, 40))]


def one_step(ctx, kind, command):
    [params] = steps_of(ctx, kind, [command])
    return params


def joined(make_bundle, kind, faces, volume_before, volume_after):
    """A primitive that touches the bound body "Plate" (token t1), with its volume before and after in mm3."""
    bodies = BodyMap()
    bodies.bind("t1", "Plate")
    before = dict(box_mm(Box(0, 0, 0, 1, 1, 1)), volume_mm3=volume_before)
    result = dict(box_cm("t1", "Plate", Box(0, 0, 0, 1, 1, 1)), volume_cm3=volume_after / 1000.0)
    return context(make_bundle, kind, faces, [result], bodies=bodies, session=FakeSession({"Plate": before}))


def test_box_record_matches_the_schema():
    assert against({"faces": box_faces((0, 0, 0), (1, 1, 1))}, "box_properties") == []
    assert against({"faces": [{"surface": "Plane"}]}, "box_properties") != []


def test_a_new_box(make_bundle):
    p = one_step(context(make_bundle, "Box", box_faces((0, 0, 0), (2, 3, 4)), NEW), "Box", "solid.box")
    assert p == {"name": "Box1", "corner": [0.0, 0.0, 0.0], "length": "20 mm", "width": "30 mm", "height": "40 mm",
                 "operation": "new", "body_name": "Body1"}


def test_box_sizes_follow_the_parameters(make_bundle):
    params = [user_param("wall", "20 mm", 2.0, "mm"), model_param("d1", "wall", 2.0, "mm", (1, "DistanceY")),
              model_param("d2", "wall * 2", 3.0, "mm", (1, "DistanceX"))]
    p = one_step(context(make_bundle, "Box", box_faces((0, 0, 0), (2, 3, 4)), NEW, params=params), "Box", "solid.box")
    assert (p["length"], p["width"], p["height"]) == ("wall", "wall * 2", "40 mm")


def test_two_parameters_of_one_value_give_the_number(make_bundle):
    params = [user_param("a", "20 mm", 2.0, "mm"), user_param("b", "20 mm", 2.0, "mm"),
              model_param("d1", "a", 2.0, "mm", (1, "DistanceX")), model_param("d2", "b", 2.0, "mm", (1, "DistanceY"))]
    ctx = context(make_bundle, "Box", box_faces((0, 0, 0), (2, 2, 4)), NEW, params=params)
    p = one_step(ctx, "Box", "solid.box")
    assert p["length"] == p["width"] == "20 mm"
    assert any("20 mm" in w for w in ctx.warnings)


def test_a_cut_box_has_inward_faces_and_an_open_side(make_bundle):
    faces = box_faces((0, 0, 0), (2, 3, 4), inward=True, skip=[(2, 1)])
    p = one_step(joined(make_bundle, "Box", faces, 100000.0, 76000.0), "Box", "solid.box")
    assert p["operation"] == "cut" and p["targets"] == ["Plate"] and p["height"] == "40 mm"


@pytest.mark.parametrize("after, op", [(130000.0, "join"), (20000.0, "intersect")])
def test_outward_faces_on_a_known_body_join_or_intersect(make_bundle, after, op):
    ctx = joined(make_bundle, "Box", box_faces((0, 0, 0), (2, 3, 4)), 100000.0, after)
    assert one_step(ctx, "Box", "solid.box")["operation"] == op


@pytest.mark.parametrize("faces, word", [
    ([face("Plane", (0, 0, 0), (0.6, 0.8, 0), (0, 0, 0, 1, 1, 0))], "tilted"),
    ([face("Cylinder", (0, 0, 0), (1, 0, 0))], "Cylinder"),
    ([], "face"),
    (box_faces((0, 0, 0), (1, 1, 1), skip=[(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)]), "size"),
])
def test_a_box_that_solid_box_cannot_make_falls_back(make_bundle, faces, word):
    with pytest.raises(NotMapped) as err:
        steps_of(context(make_bundle, "Box", faces, NEW), "Box", [])
    assert word in err.value.reason


def test_a_record_with_read_errors_falls_back(make_bundle):
    ctx = context(make_bundle, "Box", props={"faces": None, "read_errors": ["faces: RuntimeError"]}, result=NEW)
    with pytest.raises(NotMapped):
        steps_of(ctx, "Box", [])


def side(radius=1.0, axis=(0, 0, 1), low=(0, 0, 0), high=(0, 0, 2), inward=False):
    point = [low[0] + radius, low[1], (low[2] + high[2]) / 2]
    return face("Cylinder", point, (-1 if inward else 1, 0, 0), circles=[(low, radius), (high, radius)],
                origin_cm=list(low), axis=list(axis), radius_cm=radius)


def test_a_new_cylinder(make_bundle):
    p = one_step(context(make_bundle, "Cylinder", [side()], NEW), "Cylinder", "solid.cylinder")
    assert p == {"name": "Cylinder1", "base": [0.0, 0.0, 0.0], "axis": "Z", "diameter": "20 mm", "height": "20 mm",
                 "operation": "new", "body_name": "Body1"}


def test_the_axis_sign_of_the_face_does_not_matter(make_bundle):
    p = one_step(context(make_bundle, "Cylinder", [side(axis=(0, 0, -1))], NEW), "Cylinder", "solid.cylinder")
    assert p["axis"] == "Z" and p["base"] == [0.0, 0.0, 0.0]


def test_a_cylinder_on_a_slanted_axis_takes_a_vector(make_bundle):
    d = (0.0, 0.6, 0.8)
    f = face("Cylinder", (1, 0.6, 0.8), (1, 0, 0), circles=[((0, 0, 0), 1.0), ((0, 1.2, 1.6), 1.0)], origin_cm=[0, 0, 0],
             axis=list(d), radius_cm=1.0)
    p = one_step(context(make_bundle, "Cylinder", [f], NEW), "Cylinder", "solid.cylinder")
    assert p["axis"] == pytest.approx(list(d)) and p["height"] == "20 mm"


def test_diameter_and_height_follow_their_parameters(make_bundle):
    params = [user_param("d", "20 mm", 2.0, "mm"), model_param("d1", "d", 2.0, "mm", (1, "Diameter")),
              user_param("h", "20 mm", 2.0, "mm"), model_param("d2", "d", 2.0, "mm", (1, "Height"))]
    p = one_step(context(make_bundle, "Cylinder", [side()], NEW, params=params), "Cylinder", "solid.cylinder")
    assert p["diameter"] == "d" and p["height"] == "d"


def test_a_cylinder_hole_is_a_cut(make_bundle):
    ctx = joined(make_bundle, "Cylinder", [side(inward=True)], 100000.0, 90000.0)
    assert one_step(ctx, "Cylinder", "solid.cylinder")["operation"] == "cut"


def test_a_cylinder_without_two_ends_falls_back(make_bundle):
    f = side()
    f["circles"] = f["circles"][:1]
    with pytest.raises(NotMapped):
        steps_of(context(make_bundle, "Cylinder", [f], NEW), "Cylinder", [])


def ball(inward=False):
    return face("Sphere", (1.5, 2, 3), (-1 if inward else 1, 0, 0), origin_cm=[0.5, 2, 3], radius_cm=1.0)


def test_a_sphere(make_bundle):
    params = [user_param("ball", "20 mm", 2.0, "mm"), model_param("d1", "ball", 2.0, "mm", (1, "Diameter"))]
    p = one_step(context(make_bundle, "Sphere", [ball()], NEW, params=params), "Sphere", "solid.sphere")
    assert p == {"name": "Sphere1", "center": [5.0, 20.0, 30.0], "diameter": "ball", "operation": "new",
                 "body_name": "Body1"}


def ring(axis=(0, 0, 1), inward=False):
    return face("Torus", (6, 0, 0), (-1 if inward else 1, 0, 0), origin_cm=[0, 0, 0], axis=list(axis), radius_cm=5.0,
                minor_radius_cm=1.0)


def test_a_torus(make_bundle):
    params = [user_param("ring", "100 mm", 10.0, "mm"), model_param("d1", "ring", 10.0, "mm", (1, "MajorDiameter")),
              user_param("tube", "20 mm", 2.0, "mm"), model_param("d2", "tube", 2.0, "mm", (1, "MinorDiameter"))]
    p = one_step(context(make_bundle, "Torus", [ring()], NEW, params=params), "Torus", "solid.torus")
    assert p == {"name": "Torus1", "center": [0.0, 0.0, 0.0], "major": "(ring) / 2", "minor": "(tube) / 2",
                 "operation": "new", "body_name": "Body1"}


def test_a_tilted_torus_falls_back(make_bundle):
    with pytest.raises(NotMapped) as err:
        steps_of(context(make_bundle, "Torus", [ring(axis=(1, 0, 0))], NEW), "Torus", [])
    assert "torus" in err.value.reason

def test_the_ring_of_a_torus_does_not_follow_the_tube_parameter(make_bundle):
    params = [user_param("ring", "40 mm", 4.0, "mm"), model_param("d1", "ring", 4.0, "mm", (1, "MajorDiameter")),
              user_param("tube", "20 mm", 2.0, "mm"), model_param("d2", "tube", 2.0, "mm", (1, "MinorDiameter"))]
    f = face("Torus", (3, 0, 0), (1, 0, 0), origin_cm=[0, 0, 0], axis=[0, 0, 1], radius_cm=2.0, minor_radius_cm=1.0)
    p = one_step(context(make_bundle, "Torus", [f], NEW, params=params), "Torus", "solid.torus")
    assert (p["major"], p["minor"]) == ("(ring) / 2", "(tube) / 2")


def test_a_hole_as_long_as_it_is_wide_keeps_its_height_a_number(make_bundle):
    params = [user_param("d", "20 mm", 2.0, "mm"), model_param("d1", "d", 2.0, "mm", (1, "Diameter")),
              model_param("d2", "50 mm", 5.0, "mm", (1, "Height"))]
    ctx = joined(make_bundle, "Cylinder", [side(inward=True)], 100000.0, 90000.0)
    ctx = context(make_bundle, "Cylinder", [side(inward=True)], ctx.result_bodies(), params=params, bodies=ctx.bodies,
                  session=ctx.session)
    p = one_step(ctx, "Cylinder", "solid.cylinder")
    assert (p["diameter"], p["height"]) == ("d", "20 mm")
    assert any("height" in w for w in ctx.warnings)


def test_the_open_axis_of_a_box_is_not_linked(make_bundle):
    params = [user_param("w", "40 mm", 4.0, "mm"), model_param("d1", "w", 4.0, "mm", (1, "DistanceZ"))]
    faces = box_faces((0, 0, 0), (2, 3, 4), inward=True, skip=[(2, 1)])
    ctx = joined(make_bundle, "Box", faces, 100000.0, 76000.0)
    ctx = context(make_bundle, "Box", faces, ctx.result_bodies(), params=params, bodies=ctx.bodies, session=ctx.session)
    assert one_step(ctx, "Box", "solid.box")["height"] == "40 mm"
    assert any("height" in w for w in ctx.warnings)


def test_a_cut_also_targets_the_body_that_it_removes_and_no_other(make_bundle):
    ctx = cut_that_removes(make_bundle, "Box", box_faces((0, 0, 0), (2, 3, 4), inward=True, skip=[(2, 1)]),
                           Box(1, 1, 1, 6, 6, 6))
    assert one_step(ctx, "Box", "solid.box")["targets"] == ["Plate", "Chip"]


def cut_that_removes(make_bundle, kind, faces, chip):
    """A cut of the body "Plate" after which Fusion no longer has the body "Chip" (token t2, its box in mm)."""
    before = joined(make_bundle, kind, faces, 100000.0, 76000.0)
    before.bodies.bind("t2", "Chip")
    before.bodies.bind("t3", "Bystander")
    ctx = context(make_bundle, kind, faces, before.result_bodies(), earlier=[box_cm("t2", "Chip", chip)],
                  bodies=before.bodies, session=before.session)
    ctx.bundle.body_gone_after = lambda token, index: token == "t2"
    return ctx


@pytest.mark.parametrize("kind, faces, chip", [
    ("Box", box_faces((0, 0, 0), (2, 3, 4), inward=True, skip=[(2, 1)]), Box(100, 0, 0, 105, 5, 5)),
    ("Cylinder", [side(inward=True)], Box(1, 1, 1, 6, 6, 6)),
])
def test_a_cut_that_would_leave_a_removed_body_falls_back(make_bundle, kind, faces, chip):
    ctx = cut_that_removes(make_bundle, kind, faces, chip)
    with pytest.raises(NotMapped) as err:
        steps_of(ctx, kind, [])
    assert "Chip" in err.value.reason and ctx.used_up == ["t2"]


def test_the_fallback_removes_the_body_that_the_cut_removes(make_bundle):
    ctx = cut_that_removes(make_bundle, "Cylinder", [side(inward=True)], Box(1, 1, 1, 6, 6, 6))
    ctx.session.bodies.update({"Chip": box_mm(Box(1, 1, 1, 6, 6, 6))})
    ctx.used_up.append("t2")
    ctx.session.checkpoint("before")
    ctx.bodies.checkpoint("before")
    ctx.bundle.result = lambda index: None
    apply_fallback(ctx, "before", Loss("fusion/feature.not-supported", 1, "not mapped", None))
    assert "Chip" not in ctx.session.body_names() and "Chip" in ctx.losses[0].message
