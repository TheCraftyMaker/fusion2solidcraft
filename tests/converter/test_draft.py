"""The Draft mapper."""
import pytest

from face_tools_support import context, draft_record, face_pick, plane_pick
from fusion2solidcraft.context import NotMapped
from mapper_support import against, steps_of


def test_record_matches_the_schema():
    assert against(draft_record()["properties"], "draft_properties") == []


def draft_context(make_bundle, record, fusion="P"):
    """The fake draft writes P for a positive angle and N for a negative one into the body."""
    ctx = context(make_bundle, record, fusion=fusion)

    def draft(fake, params):
        fake.bodies[params["body"]]["shape"] += "N" if params["angle"].startswith("-(") else "P"

    ctx.session.effects["solid.draft"] = draft
    return ctx


def test_fixed_plane_draft(make_bundle):
    [params] = steps_of(draft_context(make_bundle, draft_record()), "Draft", ["solid.draft"])
    assert params["name"] == "Draft1" and params["body"] == "Body1" and params["angle"] == "5.0 deg"
    assert params["neutral"] == {"origin": [0, 0, 0], "normal": [0, 0, 1]}
    assert params["faces"] == [[20, 5, 5]]


def test_draft_takes_the_sign_that_gives_fusions_shape(make_bundle):
    [params] = steps_of(draft_context(make_bundle, draft_record(), fusion="N"), "Draft", ["solid.draft"])
    assert params["angle"] == "-(5.0 deg)"


def test_draft_with_neither_sign_falls_back(make_bundle):
    with pytest.raises(NotMapped, match="shape"):
        steps_of(draft_context(make_bundle, draft_record(), fusion="X"), "Draft", [])


@pytest.mark.parametrize("over,match", [
    ({"extent": {"type": "TwoSidesAngleExtentDefinition"}}, "two"),
    ({"extent": {"type": "AngleExtentDefinition", "is_symmetric": True,
                 "angle": {"expression": "5 deg", "value": 0.0873}}}, "symmetric"),
    ({"draft_type": 7}, "draft type"),
    ({"read_errors": ["inputFaces: RuntimeError"]}, "inputFaces"),
])
def test_draft_options_that_fall_back(make_bundle, over, match):
    with pytest.raises(NotMapped, match=match):
        steps_of(draft_context(make_bundle, draft_record(**over)), "Draft", [])


def test_draft_ignores_the_read_error_of_the_parting_curves(make_bundle):
    record = draft_record(read_errors=["picks parting: RuntimeError"])
    assert steps_of(draft_context(make_bundle, record), "Draft", ["solid.draft"])


def test_moving_parting_line_draft_falls_back(make_bundle):
    record = draft_record(draft_type="PartingLine", parting_line_type="Moving",
                          picks=[face_pick("faces"), plane_pick("parting")])
    with pytest.raises(NotMapped, match="moving"):
        steps_of(draft_context(make_bundle, record), "Draft", [])


def test_parting_line_along_curves_falls_back(make_bundle):
    record = draft_record(draft_type="PartingLine", parting_line_type="Fixed",
                          picks=[face_pick("faces"), {"kind": "edge", "role": "parting"}])
    with pytest.raises(NotMapped, match="parting line"):
        steps_of(draft_context(make_bundle, record), "Draft", [])


def test_parting_line_on_a_plane_drafts_all_walls_but_the_picked_ones(make_bundle):
    record = draft_record(draft_type="PartingLine", parting_line_type="Fixed",
                          picks=[face_pick("faces"), plane_pick("parting")])
    ctx = context(make_bundle, record, fusion="M")

    def parting(fake, params):
        fake.bodies[params["body"]]["shape"] += "M" if params["method"] == "shrink" else "E"

    ctx.session.effects["solid.parting_draft"] = parting
    [params] = steps_of(ctx, "Draft", ["solid.parting_draft"])
    assert params["method"] == "shrink" and params["plane"] == {"origin": [0, 0, 0], "normal": [0, 0, 1]}
    # The walls that Fusion did not pick: -x, +y and -y. The caps lie across the parting plane.
    assert sorted(params["exclude"]) == [[0, 5, 5], [10, 0, 5], [10, 10, 5]]


def test_parting_draft_of_one_side_says_that_solidcraft_drafts_both(make_bundle):
    record = draft_record(draft_type="PartingLine", parting_line_type="Fixed",
                          picks=[face_pick("faces"), plane_pick("parting")])
    ctx = context(make_bundle, record, fusion="one side")
    with pytest.raises(NotMapped, match="both sides"):
        steps_of(ctx, "Draft", [])
