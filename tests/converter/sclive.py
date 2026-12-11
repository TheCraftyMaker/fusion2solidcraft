"""Helpers that build STEP data with a live SolidCraft."""

from fusion2solidcraft.launch import open_session


def live_step(cli, folder, boxes):
    """STEP bytes of the joined boxes ([length, width, height, corner] in mm), written by SolidCraft itself."""
    session = open_session(cli=cli, allow_paths=[str(folder)])
    try:
        steps = []
        for i, (length, width, height, corner) in enumerate(boxes):
            params = {"length": length, "width": width, "height": height, "corner": corner, "body_name": "B"}
            if i:
                params.update(operation="join", targets=["B"])
            steps.append({"command": "solid.box", "params": params})
        session.batch(steps)
        path = folder / ("export%d.step" % len(list(folder.glob("export*.step"))))
        session._command("file.export_step", {"path": str(path)})
        return path.read_bytes()
    finally:
        session.close()


HOLED_BOX = [{"command": "solid.box", "params": {"length": 40, "width": 40, "height": 10, "body_name": "Plate"}}]


def holed_box_steps(hole_x):
    """A 40 x 40 x 10 mm plate named Plate with a 6 mm hole through it at (hole_x, 20)."""
    return HOLED_BOX + [
        {"command": "solid.cylinder", "params": {"radius": 3, "height": 10, "base": [hole_x, 20, 0], "body_name": "Pin"}},
        {"command": "solid.combine", "params": {"target": "Plate", "tools": ["Pin"], "operation": "cut"}},
    ]


def holed_box_step(cli, folder, hole_x):
    """STEP bytes of the holed plate, written by SolidCraft itself."""
    session = open_session(cli=cli, allow_paths=[str(folder)])
    try:
        session.batch(holed_box_steps(hole_x))
        path = folder / ("holed%d.step" % len(list(folder.glob("holed*.step"))))
        session._command("file.export_step", {"path": str(path)})
        return path.read_bytes()
    finally:
        session.close()
