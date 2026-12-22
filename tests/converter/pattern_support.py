"""Records of the four pattern and mirror types, element transforms, and the context that their mappers get."""

import math

import pytest

from fusion2solidcraft.bundle import load_bundle
from fusion2solidcraft.context import BodyMap, NotMapped
from body_ops_support import mapped, one_step  # noqa: F401
from mapper_support import feature_context
from scbundles import rect_sketch, timeline_item

NAME = "Pattern1"
ROW = {"name": NAME, "bodies": ["Body1"], "dir1": [1, 0, 0], "count1": "3"}


def number(n, name="Quantity"):
    """A param record of a count."""
    return {"expression": "%g" % n, "value": float(n), "name": name}


def length(mm, name="Distance"):
    """A param record of a length. The value is in cm."""
    return {"expression": "%g mm" % mm, "value": mm / 10.0, "name": name}


def angle(degrees, name="Angle"):
    """A param record of an angle. The value is in radians."""
    return {"expression": "%g deg" % degrees, "value": math.radians(degrees), "name": name}


def element(x=0.0, y=0.0, z=0.0, suppressed=False, ident=0):
    """A pattern element that moves by x, y, z mm."""
    return {"id": ident, "suppressed": suppressed,
            "transform": [1, 0, 0, x / 10, 0, 1, 0, y / 10, 0, 0, 1, z / 10, 0, 0, 0, 1]}


def along(steps, direction=(1, 0, 0), suppressed=()):
    """Elements at `steps` (mm) along `direction`. `suppressed` lists the positions in `steps` that are suppressed."""
    return [element(*(s * c for c in direction), suppressed=i in suppressed, ident=i) for i, s in enumerate(steps)]


def grid(xs, ys, suppressed=()):
    """Elements at each x, then each y: the order of Fusion's elements. `suppressed` lists (x, y) pairs."""
    return [element(x, y, suppressed=(x, y) in suppressed, ident=n) for n, (x, y) in enumerate((x, y) for x in xs for y in ys)]


def instances(count, suppressed=()):
    """The elements of a circular pattern, which the mapper knows by their ids. `suppressed` lists ids."""
    return [element(suppressed=i in suppressed, ident=i) for i in range(count)]


def body_pick(token="t1", name="Body1", role="inputs"):
    return {"kind": "body", "token": token, "name": name, "component": "Body", "role": role}


def feature_pick(index=0, name="Extrude1"):
    return {"kind": "feature", "index": index, "name": name, "role": "inputs"}


def axis_pick(name="Z Axis"):
    return {"kind": "axis", "token": "ax", "name": name, "role": "axis"}


def record(kind, props, picks=None, name=NAME):
    return {"index": 1, "name": name, "type": kind, "properties": props, "picks": [body_pick()] if picks is None else picks}


def common(entity="Bodies", elements=None, **extra):
    return dict({"entity_type": entity, "compute_option": "Identical", "elements": elements}, **extra)


def rectangular(elements, picks=None, name=NAME, entity="Bodies", **extra):
    """A one-row pattern along X of three instances, 10 mm apart. Keywords replace a property."""
    props = common(entity, elements, direction_one=[1, 0, 0], direction_two=None, quantity_one=number(3),
                   quantity_two=None, distance_one=length(10), distance_two=None, symmetric_one=False,
                   symmetric_two=False, distance_type="Spacing")
    props.update(extra)
    return record("RectangularPattern", props, picks, name)


def circular(count=3, picks=None, axis_line=None, entity="Bodies", **extra):
    """A pattern of `count` instances about the Z axis through the origin, with a full turn."""
    line = {"origin_cm": [0, 0, 0], "direction": [0, 0, 1]} if axis_line is None else axis_line
    props = common(entity, instances(count), quantity=number(count), total_angle=angle(360), symmetric=False, axis_line=line)
    props.update(extra)
    picks = [body_pick(), axis_pick()] if picks is None else picks
    return record("CircularPattern", props, picks)


def path_curves(sketch=0, ids=("c0",)):
    return [{"kind": "sketch_curve", "sketch_index": sketch, "curve_id": i, "point": [0, 0, 0], "role": "path"} for i in ids]


def path(elements, curves=None, picks=None, entity="Bodies", **extra):
    """A pattern of three instances along the curve c0 of sketch 0, 40 mm apart in total."""
    props = common(entity, elements, quantity=number(3), distance=length(40), start_point=0.0, flip=False,
                   along_path=False, symmetric=False, distance_type="Extent", path=curves or path_curves())
    props.update(extra)
    return record("PathPattern", props, picks)


def mirror(plane=None, geometry=None, picks=None, entity="Bodies", **extra):
    """A mirror of Body1 across the plane XY."""
    plane = {"kind": "plane", "token": "p", "name": "XY", "role": "plane"} if plane is None else plane
    props = {"entity_type": entity, "compute_option": None, "elements": None, "is_combine": False, "plane_geometry": geometry}
    props.update(extra)
    picks = [body_pick(), plane] if picks is None else picks + [plane]
    return record("Mirror", props, picks, "Mirror1")


def bodymap(*tokens):
    bodies = BodyMap()
    for t in tokens:
        bodies.bind(t, "Body" + t[1:])
    return bodies


def context(make_bundle, feature, result=None, params=(), **fields):
    """The context of the feature after Sketch1. `bodies` is t1 (Body1) unless given. `params` are parameter records."""
    path_ = make_bundle([timeline_item(0, "Sketch1", "Sketch"), timeline_item(1, feature["name"], feature["type"])],
                        features={1: feature}, sketches={0: rect_sketch(0)}, parameters=tuple(params),
                        results={1: result} if result is not None else None)
    fields.setdefault("sketch_refs", {})
    fields.setdefault("bodies", bodymap("t1"))
    return feature_context(load_bundle(path_), 1, params=params, sketches={0: "Sketch1"}, **fields)


def rectangular_params(make_bundle, feature, **fields):
    """The params of the one step that the mapper returns for a rectangular pattern."""
    return one_step(context(make_bundle, feature, **fields), "RectangularPattern", "solid.pattern.rectangular")


def rectangular_refusal(make_bundle, feature, **fields):
    """The reason of the mapper to refuse a rectangular pattern."""
    with pytest.raises(NotMapped) as err:
        mapped(context(make_bundle, feature, **fields), "RectangularPattern")
    return str(err.value)
