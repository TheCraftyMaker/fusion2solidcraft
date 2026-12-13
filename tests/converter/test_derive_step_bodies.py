"""A derive source whose STEP holds more bodies than the Derive record lists (police item 0: 5 bodies, one derived)."""

import pytest

from fusion2solidcraft.context import NotMapped
from fusion2solidcraft.mappers import MAPPERS
from fusion2solidcraft.mappers.derive import step_body_names
from scfakes import FakeSession
from scshapes import Box, box_mm
from derive_support import context, derive_bundle

FIVE = (b"ISO-10303-21;\n#10=MANIFOLD_SOLID_BREP('Front Wheels',#11);\n#20=MANIFOLD_SOLID_BREP('Back Wheels',#21);\n"
        b"#30=MANIFOLD_SOLID_BREP('Chassis',#31);\n#40=MANIFOLD_SOLID_BREP('Body33',#41);\n"
        b"#50=MANIFOLD_SOLID_BREP('Body34',#51);\nENDSEC;")


def five_body_session(data=FIVE):
    session = FakeSession()
    session.step_bodies[data] = [box_mm(Box(i, 0, 0, 1, 1, 1)) for i in range(5)]
    return session


def test_step_body_names_lists_the_solids_in_file_order():
    assert step_body_names(FIVE) == ["Front Wheels", "Back Wheels", "Chassis", "Body33", "Body34"]
    assert step_body_names(b"STEP-CHASSIS") == []
    assert step_body_names(b"#1=BREP_WITH_VOIDS('Hollow',#2,(#3));#4=MANIFOLD_SOLID_BREP('Solid',#5);") == ["Hollow", "Solid"]


def test_derive_imports_only_the_recorded_body_of_a_larger_step(tmp_path):
    session = five_body_session()
    ctx = context(derive_bundle(tmp_path, step=FIVE), session)
    assert MAPPERS["Derive"](ctx) == []
    assert session.calls("import_step") == [("import_step", FIVE, ["Chassis"], {"body_index": 2})]
    assert session.body_names() == ["Chassis"]
    assert ctx.bodies.sc_name("tk") == "Chassis"
    assert [loss.code for loss in ctx.losses] == ["fusion/derive.base-body"]


def test_derive_with_the_recorded_name_twice_in_the_step_does_not_map(tmp_path):
    data = FIVE.replace(b"'Body33'", b"'Chassis'")
    ctx = context(derive_bundle(tmp_path, step=data), five_body_session(data))
    with pytest.raises(NotMapped, match="5 bodies.*2 of them are named 'Chassis'"):
        MAPPERS["Derive"](ctx)
    assert not ctx.bodies.has("tk")


def test_derive_with_the_recorded_name_missing_from_the_step_does_not_map(tmp_path):
    data = FIVE.replace(b"'Chassis'", b"'Other'")
    ctx = context(derive_bundle(tmp_path, step=data), five_body_session(data))
    with pytest.raises(NotMapped, match="5 bodies.*no body named 'Chassis'"):
        MAPPERS["Derive"](ctx)


def test_derive_with_unreadable_step_names_keeps_the_count_message(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 1, 1, 1))] * 2
    ctx = context(derive_bundle(tmp_path), session)
    with pytest.raises(NotMapped, match="holds 2 bodies but 1 names"):
        MAPPERS["Derive"](ctx)


def test_derive_of_a_single_body_step_still_imports_it_whole(tmp_path):
    session = FakeSession()
    session.step_bodies[b"STEP-CHASSIS"] = [box_mm(Box(0, 0, 0, 20, 10, 10))]
    MAPPERS["Derive"](context(derive_bundle(tmp_path), session))
    assert session.calls("import_step") == [("import_step", b"STEP-CHASSIS", ["Chassis"])]
