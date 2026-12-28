"""Pipes along a sketch path: solid, hollow, and a cut through a box.

One run makes three bundles: primitives_pipe, primitives_pipe_hollow and primitives_pipe_cut. The Fusion API builds a
pipe but no box, cylinder, sphere, torus or coil, so this script makes pipes only. The bundle primitives_solids comes
from the other five, drawn with their Fusion commands in one unsaved document."""
import adsk.core
import adsk.fusion

import _runner as r
import _support as s

OPERATIONS = adsk.fusion.FeatureOperations


def _path(design, start, end):
    """A path of one sketch line on the XY plane, between two points in cm."""
    root = design.rootComponent
    sketch = root.sketches.add(root.xYConstructionPlane)
    line = sketch.sketchCurves.sketchLines.addByTwoPoints(s.pt(*start), s.pt(*end))
    return root.features.createPath(line)


def _pipe(design, path, operation, wall=None):
    pipes = design.rootComponent.features.pipeFeatures
    inp = pipes.createInput(path, operation)
    inp.sectionSize = s.expr("pipe_d")
    if wall:
        inp.isHollow = True
        inp.sectionThickness = s.expr(wall)
    return pipes.add(inp)


def build_solid(design):
    s.user_parameter(design, "pipe_d", "6")
    _pipe(design, _path(design, (0, 0), (4, 0)), OPERATIONS.NewBodyFeatureOperation)


def build_hollow(design):
    s.user_parameter(design, "pipe_d", "6")
    s.user_parameter(design, "pipe_wall", "1")
    _pipe(design, _path(design, (0, 0), (4, 0)), OPERATIONS.NewBodyFeatureOperation, "pipe_wall")


def build_cut(design):
    s.standard_parameters(design)
    s.user_parameter(design, "pipe_d", "4")
    s.block(design, anchor=True)
    _pipe(design, _path(design, (0, 0.5), (2, 0.5)), OPERATIONS.CutFeatureOperation)


def run(_context):
    for name, build in (("primitives_pipe", build_solid), ("primitives_pipe_hollow", build_hollow),
                        ("primitives_pipe_cut", build_cut)):
        print(r.run_fixture(name, build))
