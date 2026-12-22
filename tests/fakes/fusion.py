"""Fake Fusion API objects for tests. They carry only the attributes that the add-in reads."""
import itertools

_tokens = itertools.count(1)


class Raises:
    """An attribute value that raises RuntimeError when it is read, as Fusion does for a property it cannot give."""

    def __init__(self, message="2 : InternalValidationError : fusionText"):
        self.message = message

    def read(self, _obj):
        raise RuntimeError(self.message)


class Sequence:
    """A read-only sequence with no count or item, like a SketchCurveVector."""

    def __init__(self, items=()):
        self._items = list(items)

    def __iter__(self):
        return iter(self._items)

    def __len__(self):
        return len(self._items)


class Obj:
    """An object with an objectType, an entityToken and any attributes given as keyword arguments.

    An attribute given as Raises() raises when it is read."""

    def __init__(self, object_type, **attrs):
        self.objectType = "adsk::fusion::" + object_type
        self.entityToken = attrs.pop("entityToken", "tok%d" % next(_tokens))
        raising = {k: v for k, v in attrs.items() if isinstance(v, Raises)}
        for k in raising:
            del attrs[k]
        self.__dict__.update(attrs)
        if raising:
            self.__class__ = type("Obj", (Obj,), {k: property(v.read) for k, v in raising.items()})


class Coll:
    def __init__(self, items=()):
        self._items = list(items)
        self.count = len(self._items)

    def item(self, i):
        return self._items[i]


class P:
    def __init__(self, x, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class Matrix:
    def __init__(self, tx=0.0, ty=0.0, tz=0.0):
        self._t = (tx, ty, tz)

    def asArray(self):
        return (1, 0, 0, self._t[0], 0, 1, 0, self._t[1], 0, 0, 1, self._t[2], 0, 0, 0, 1)


class Param(Obj):
    """A model parameter. `createdBy` and `role` default to None."""

    object_type = "ModelParameter"

    def __init__(self, name, expression, value, unit="cm", **attrs):
        attrs = {"createdBy": None, "role": None, **attrs}
        super().__init__(self.object_type, name=name, expression=expression, value=value, unit=unit, **attrs)


class UserParam(Param):
    object_type = "UserParameter"


def timeline_item(name, entity=None, state=0, message="", **attrs):
    """A timeline item. `isSuppressed` and `parentGroup` default to False and None."""
    attrs = {"isSuppressed": False, "parentGroup": None, **attrs}
    return Obj("TimelineObject", name=name, entity=entity, healthState=state, errorOrWarningMessage=message, **attrs)


class FakeDesign:
    def __init__(self, items, params=(), components=(), occurrences=(), name="Body"):
        self.timeline = Coll(items)
        self.timeline.markerPosition = len(items)
        self.allParameters = Coll(params)
        self.allComponents = Coll(components)
        self.rootComponent = Obj("Component", allOccurrences=Coll(occurrences))
        self.parentDocument = Obj("Document", name=name, dataFile=None)
        self.changes = []
        self.exportManager = FakeExportManager()

    def snapshot(self):
        return (self.timeline.markerPosition, list(self.changes))


class FakeWriter:
    def __init__(self):
        self.members = {}
        self.finished = None
        self.aborted = False

    def add_json(self, member, obj):
        self.members[member] = obj

    def add_bytes(self, member, data):
        self.members[member] = data

    def finish(self, complete, fields):
        self.finished = (complete, fields)
        return "path"

    def abort(self):
        self.aborted = True


def bounding_box(low, high):
    return Obj("BoundingBox3D", minPoint=P(*low), maxPoint=P(*high))


def body(name="Body1", component="Body", faces=6, edges=12, **attrs):
    """A BRepBody with `faces` faces and `edges` edges. `volume`, `area` and `boundingBox` default to 1.0, 6.0 and
    the unit cube."""
    attrs = {"volume": 1.0, "area": 6.0, "boundingBox": bounding_box((0, 0, 0), (1, 1, 1)), **attrs}
    return Obj("BRepBody", name=name, parentComponent=Obj("Component", name=component), faces=Coll([None] * faces),
               edges=Coll([None] * edges), **attrs)


def extrude(**attrs):
    """An ExtrudeFeature. Like Fusion's, it has participantBodies (empty unless given) and its extentOne, extentTwo and
    startExtent attributes."""
    attrs.setdefault("participantBodies", Coll([]))
    for name in ("extentOne", "extentTwo", "startExtent"):
        attrs.setdefault(name, None)
    return Obj("ExtrudeFeature", **attrs)


def face(owner, point=(0, 0, 0), area=2.0, surface="Plane"):
    return Obj("BRepFace", body=owner, pointOnFace=P(*point), area=area, geometry=Obj(surface))


def edge(owner, start=0.0, end=2.0, length=2.0, curve="Line3D"):
    evaluator = Obj("CurveEvaluator3D", getParameterExtents=lambda: (True, start, end),
                    getPointAtParameter=lambda t: (True, P(t, 0.0, 0.0)))
    return Obj("BRepEdge", body=owner, length=length, geometry=Obj(curve), evaluator=evaluator)


class FakeStepExporter:
    """Stands in for the scratch-document STEP export. Its bytes name the bodies that it got."""

    def __init__(self):
        self.closed = False
        self.calls = []

    def export(self, bodies):
        self.calls.append([b.name for b in bodies])
        return ("STEP:" + ",".join(b.name for b in bodies)).encode()

    def close(self):
        self.closed = True


class FakeExportManager:
    def __init__(self, data=b"SOURCE-STEP"):
        self._data = data

    def createSTEPExportOptions(self, path, component):
        return Obj("STEPExportOptions", filename=path)

    def execute(self, options):
        with open(options.filename, "wb") as fh:
            fh.write(self._data)
        return True


