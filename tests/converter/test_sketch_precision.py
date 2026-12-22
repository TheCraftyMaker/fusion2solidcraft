"""SolidCraft takes two lines as parallel only within about 1e-9 rad. Lines that are parallel in Fusion must stay parallel
in the drawn sketch, or a distance dimension between them is read as an angle."""
import math

import pytest

from fusion2solidcraft.launch import open_session
from fusion2solidcraft.sketches import sketch_steps
from sketch_records import PMAP, curve, sketch

# A 0.21 mm line and the line that its Offset dimension measures it from, as Fusion recorded them (cm).
PAIR = [
    curve("long", "SketchLine", {"start": [-2.7135327740157127, 0.23533844414542857, 0.0],
                                 "end": [-2.831087707743996, 0.35156925812003464, 0.0]}),
    curve("short", "SketchLine", {"start": [-2.7764007541288382, 0.41000000000000014, 0.0],
                                  "end": [-2.791296952301853, 0.4247284098069293, 0.0]}),
]
OFFSET = {"type": "Offset", "entities": ["long", "short"], "expression": "0.80 mm", "value": 0.08000000000000002}


def direction(points):
    (x0, y0), (x1, y1) = points
    return math.atan2(y1 - y0, x1 - x0)


def test_drawn_lines_stay_as_parallel_as_fusion_recorded_them():
    steps, _ = sketch_steps(2, sketch(PAIR), PMAP)
    long, short = [direction(s["params"]["points"]) for s in steps if s["command"] == "sketch.line"]
    assert abs(math.remainder(long - short, math.pi)) < 1e-11


@pytest.mark.solidcraft
def test_live_offset_dimension_between_short_parallel_lines(solidcraft_cli):
    steps, losses = sketch_steps(2, sketch(PAIR, dimensions=[OFFSET], name="Short"), PMAP)
    session = open_session(cli=solidcraft_cli)
    try:
        results = session.batch(steps + [{"command": "sketch.solve", "params": {"sketch": "Short"}}])
    finally:
        session.close()
    assert losses == []
    assert results[-1].get("solved", True)
