"""Sketch texts that are raised: a centered bold text with extra letter spacing in a turned box, a flipped text, a text in a box that
is drawn downwards, texts above and below an arc and on a line that is drawn from right to left, a text of two lines and the same
text flipped, and a text on a vertical plane."""
import _runner as r
import _sketch as k
import _support as s
from _support import adsk

NAME = "sketch_text"
Across = adsk.core.HorizontalAlignments
Down = adsk.core.VerticalAlignments
Style = adsk.fusion.TextStyles


def _raise_text(design, text):
    s.extrude(design.rootComponent, text, k.NEW_BODY, "one", "thick")


def _input(sk, content, height=0.6):
    text = sk.sketchTexts.createInput2(content, height)
    text.fontName = "Arial"
    return text


def _box(design):
    sk = k.new_sketch(design, "Box")
    inp = _input(sk, "TIL")
    inp.textStyle = Style.TextStyleBold
    inp.setAsMultiLine(s.pt(0, 0), s.pt(4, 1.5), Across.CenterHorizontalAlignment, Down.MiddleVerticalAlignment, 20)
    text = sk.sketchTexts.add(inp)
    text.definition.rotate(0.2, adsk.fusion.TextBoxKeyPoints.MiddleTextBoxKeyPoint)
    _raise_text(design, text)


def _flipped(design):
    sk = k.new_sketch(design, "Flipped")
    inp = _input(sk, "FLE")
    inp.isHorizontalFlip = True
    inp.setAsMultiLine(s.pt(6, 0), s.pt(10, 1.5), Across.LeftHorizontalAlignment, Down.TopVerticalAlignment, 0)
    _raise_text(design, sk.sketchTexts.add(inp))


def _downwards(design):
    sk = k.new_sketch(design, "Downwards")
    inp = _input(sk, "FEL")
    inp.setAsMultiLine(s.pt(12, 1.5), s.pt(16, 0), Across.LeftHorizontalAlignment, Down.TopVerticalAlignment, 0)
    _raise_text(design, sk.sketchTexts.add(inp))


def _lines(design, name, x, flip):
    sk = k.new_sketch(design, name)
    inp = _input(sk, "I\nLONG")
    inp.isHorizontalFlip = flip
    inp.setAsMultiLine(s.pt(x, 8), s.pt(x + 5, 11), Across.LeftHorizontalAlignment, Down.TopVerticalAlignment, 0)
    _raise_text(design, sk.sketchTexts.add(inp))


def _upright(design):
    sk = k.new_sketch(design, "Upright", design.rootComponent.xZConstructionPlane)
    inp = _input(sk, "SIDE")
    inp.setAsMultiLine(s.pt(2, 3), s.pt(6, 4.5), Across.LeftHorizontalAlignment, Down.TopVerticalAlignment, 0)
    _raise_text(design, sk.sketchTexts.add(inp))


def _on_path(design, name, content, path, above):
    sk = k.new_sketch(design, name)
    curve = path(sk.sketchCurves)
    curve.isConstruction = True
    inp = _input(sk, content)
    inp.setAsAlongPath(curve, above, Across.CenterHorizontalAlignment, 0)
    _raise_text(design, sk.sketchTexts.add(inp))


def _arc(x, rise):
    return lambda curves: curves.sketchArcs.addByThreePoints(s.pt(x, 4), s.pt(x + 3, 4 + rise), s.pt(x + 6, 4))


def build(design):
    s.user_parameter(design, "thick", "1 mm")
    _box(design)
    _flipped(design)
    _downwards(design)
    _on_path(design, "Above", "ALONG", _arc(0, 1.5), True)
    _on_path(design, "Below", "HILF", _arc(8, 0.4), False)
    _on_path(design, "Backwards", "LEFT", lambda curves: curves.sketchLines.addByTwoPoints(s.pt(22, 4), s.pt(16, 4)), True)
    _lines(design, "Lines", 0, False)
    _lines(design, "FlippedLines", 8, True)
    _upright(design)


def run(_context):
    print(r.run_fixture(NAME, build))
