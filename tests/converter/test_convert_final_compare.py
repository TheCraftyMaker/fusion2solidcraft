import pytest

from fusion2solidcraft.convert import ConversionError
from scshapes import Box, box_mm
from convert_support import PLATE, TALLER, _failing, fake, plate_bundle, run


def test_final_compare_with_export_step(make_bundle):
    session = fake()
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is True, report.final_check
    assert session.calls("insert_step")[-1:] == [("insert_step", b"STEP-ALL")]
    assert session.calls("measure")[-1] == ("measure", ["step:1"])
    assert session.log[-1] == ("restore", "final-compare")
    assert list(session.bodies) == ["Body1"]


def test_final_compare_reports_a_difference(make_bundle):
    session = fake()
    session.step_bodies[b"STEP-ALL"] = [box_mm(Box(0, 0, 0, 20, 10, 9))]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert report.final_check["reasons"]


def test_final_compare_body_count_mismatch(make_bundle):
    session = fake()
    session.step_bodies[b"STEP-ALL"] = [box_mm(TALLER), box_mm(PLATE)]
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert "body count" in report.final_check["reasons"][0]
    assert list(session.bodies) == ["Body1"]


def test_final_compare_body_count_mismatch_names_the_bodies(make_bundle):
    """As in the police station design: SolidCraft has the body Chassis, and export.step leaves it out."""
    export = b"#10=MANIFOLD_SOLID_BREP('Body1',#11);\n#20=MANIFOLD_SOLID_BREP('Fusion''s body',#21);\n"
    session = fake()
    session.step_bodies[export] = [box_mm(TALLER), box_mm(PLATE)]
    session.bodies["Chassis"] = box_mm(PLATE)
    session.bodies["Extra"] = box_mm(PLATE)
    report, _ = run(plate_bundle(make_bundle, second="Extrude", export=export), session)
    assert report.final_check == {"ok": False, "reasons": [
        "body count 3 in SolidCraft, 2 in export.step; only in SolidCraft: Chassis, Extra; "
        "only in export.step: Fusion's body"]}


def test_final_compare_fails_when_solidcraft_leaves_out_a_body_of_export_step(make_bundle):
    """The design lacks the same body, so the counts agree."""
    export = b"#10=MANIFOLD_SOLID_BREP('Body1',#11);\n#20=MANIFOLD_SOLID_BREP('Ring',#21);\n"
    session = fake()
    session.step_bodies[export] = [box_mm(TALLER)]
    report, _ = run(plate_bundle(make_bundle, second="Extrude", export=export), session)
    assert report.final_check == {"ok": False, "reasons": [
        "SolidCraft imported 1 of the 2 bodies in export.step (Body1, Ring), so not every body is compared"]}


def test_final_restore_error_does_not_hide_the_first_error(make_bundle):
    from fusion2solidcraft.mcp_client import McpServerExited

    session = fake()
    path = plate_bundle(make_bundle)
    session.import_error = McpServerExited("the MCP server exited during the import")

    def restore_fails(name, original=session.restore):
        if name == "final-compare":
            raise RuntimeError("restore failed too")
        return original(name)

    session.restore = restore_fails
    with pytest.raises(ConversionError) as err:
        run(path, session)
    assert "during the import" in str(err.value)


@pytest.mark.parametrize("where", ["measure-all", "checkpoint", "measure-created"])
def test_a_solidcraft_error_in_the_final_compare_keeps_the_conversion(make_bundle, where):
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    if where == "measure-all":
        _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is None)
    elif where == "checkpoint":
        _failing(session, "checkpoint", McpError("boom"), lambda name: name == "final-compare")
    else:
        _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is not None and bodies[0].startswith("step:"))
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check == {"ok": False, "reasons": ["the final compare could not run: boom"]}
    assert [i["status"] for i in report.items] == ["sketch", "converted", "converted"]
    assert list(session.bodies) == ["Body1"]


def test_bad_measure_data_in_the_final_compare_keeps_the_conversion_and_restores(make_bundle):
    session = fake()
    original = session.measure

    def measure(bodies=None):
        reply = original(bodies)
        if bodies and bodies[0].startswith("step:"):
            reply["bodies"][0]["bbox"] = [0, 0, 0]
        return reply

    session.measure = measure
    report, _ = run(plate_bundle(make_bundle, second="Extrude"), session)
    assert report.final_check["ok"] is False
    assert report.final_check["reasons"][0].startswith("the final compare could not run: ValueError")
    assert session.log[-1] == ("restore", "final-compare")
    assert list(session.bodies) == ["Body1"]


@pytest.mark.parametrize("error_name", ["McpTimeout", "McpServerExited"])
def test_a_timeout_or_exit_in_the_final_compare_stays_fatal(make_bundle, error_name):
    from fusion2solidcraft import mcp_client

    session = fake()
    _failing(session, "measure", getattr(mcp_client, error_name)("gone"), lambda bodies=None: bodies is None)
    with pytest.raises(ConversionError):
        run(plate_bundle(make_bundle, second="Extrude"), session)


def test_a_failed_restore_after_a_final_compare_error_stops_the_conversion(make_bundle):
    """The design may still hold the bodies of export.step, so it cannot be saved as it is."""
    from fusion2solidcraft.mcp_client import McpError

    session = fake()
    _failing(session, "measure", McpError("boom"), lambda bodies=None: bodies is not None and bodies[0].startswith("step:"))
    _failing(session, "restore", McpError("no restore"), lambda name: name == "final-compare")
    with pytest.raises(ConversionError, match="no restore"):
        run(plate_bundle(make_bundle, second="Extrude"), session)
