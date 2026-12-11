import pytest

from fusion2solidcraft.launch import open_session


@pytest.mark.solidcraft
def test_live_box_roundtrip(solidcraft_cli, tmp_path):
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([{"command": "solid.box", "params": {"length": 10, "width": 20, "height": 30, "body_name": "B"}}])
        box_volume = session.measure()["bodies"][0]["volume_mm3"]
        assert box_volume == pytest.approx(6000.0)
        session.checkpoint("box")
        session.batch([{"command": "solid.box", "params": {
            "length": 5, "width": 5, "height": 40, "corner": [2, 2, -5], "operation": "cut", "targets": ["B"]}}])
        assert session.measure()["bodies"][0]["volume_mm3"] < box_volume
        session.restore("box")
        assert session.measure()["bodies"][0]["volume_mm3"] == pytest.approx(box_volume)
        assert session.topology("B")["body"] == "B"
        target = tmp_path / "box.sc"
        session.save(str(target))
        assert target.stat().st_size > 0
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_import_step(solidcraft_cli, tmp_path):
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([
            {"command": "solid.box", "params": {"length": 10, "width": 20, "height": 30, "body_name": "A1"}},
            {"command": "solid.box", "params": {"length": 5, "width": 5, "height": 5, "corner": [50, 0, 0], "body_name": "A2"}},
        ])
        step = tmp_path / "a.step"
        session._command("file.export_step", {"path": str(step)})
        session.close()

        session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
        data = step.read_bytes()
        with pytest.raises(ValueError):
            session.import_step(data, ["only-one"])
        assert session.body_names() == []
        assert session.import_step(data, ["Wall", "Roof"]) == ["Wall", "Roof"]
        assert sorted(session.body_names()) == ["Roof", "Wall"]
        volumes = {b["name"]: b["volume_mm3"] for b in session.measure()["bodies"]}
        assert volumes["Wall"] == pytest.approx(6000.0) and volumes["Roof"] == pytest.approx(125.0)
    finally:
        session.close()


@pytest.mark.solidcraft
def test_live_import_step_of_a_name_that_a_removed_body_held_completes(solidcraft_cli, tmp_path):
    """Checks only that the import completes. 0.60.1 accepts this name in a small design, so the refusal and the
    `X (2)` result are proven only by the police run (rerun-3b, timeline item 153, `Body1 (2)`)."""
    session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
    try:
        session.batch([{"command": "solid.box", "params": {"length": 5, "width": 5, "height": 5, "body_name": "W"}}])
        step = tmp_path / "w.step"
        session._command("file.export_step", {"path": str(step)})
        session.close()

        session = open_session(cli=solidcraft_cli, allow_paths=[str(tmp_path)])
        session.batch([
            {"command": "solid.box", "params": {"length": 10, "width": 10, "height": 10, "body_name": "A"}},
            {"command": "solid.box", "params": {"length": 4, "width": 4, "height": 4, "corner": [3, 3, 3],
                                                "body_name": "X"}},
            {"command": "solid.remove", "params": {"bodies": ["X"], "name": "RemoveX"}},
        ])
        assert "X" not in session.body_names()
        (name,) = session.import_step(step.read_bytes(), ["X"])
        assert name in ("X", "X (2)")
        assert sorted(session.body_names()) == ["A", name]
    finally:
        session.close()
