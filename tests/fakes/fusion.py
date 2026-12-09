"""Fake Fusion API objects for tests. They carry only the attributes that the add-in reads."""
import itertools

_tokens = itertools.count(1)


class Obj:
    """An object with an objectType, an entityToken and any attributes given as keyword arguments."""

    def __init__(self, object_type, **attrs):
        self.objectType = "adsk::fusion::" + object_type
        self.entityToken = attrs.pop("entityToken", "tok%d" % next(_tokens))
        self.__dict__.update(attrs)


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
    def __init__(self, name, expression, value, unit="cm", created_by=None, role=None, user=False):
        super().__init__("UserParameter" if user else "ModelParameter", name=name, expression=expression,
                         value=value, unit=unit, createdBy=created_by, role=role)


def timeline_item(name, entity=None, state=0, message="", suppressed=False, group=None):
    return Obj("TimelineObject", name=name, entity=entity, healthState=state, errorOrWarningMessage=message,
               isSuppressed=suppressed, parentGroup=group)


def sketch(name="Sketch1", curves=(), texts=(), points=(), constraints=(), dimensions=()):
    return Obj("Sketch", name=name, sketchCurves=Coll(curves), sketchTexts=Coll(texts), sketchPoints=Coll(points),
               geometricConstraints=Coll(constraints), sketchDimensions=Coll(dimensions),
               referencePlane=Obj("ConstructionPlane", name="XY"), transform=Matrix(1.0, 2.0, 3.0))


def curve(kind, geometry, construction=False, reference=False, referenced=None):
    return Obj(kind, geometry=geometry, isConstruction=construction, isReference=reference,
               referencedEntity=referenced)


def line(a, b, **kw):
    return curve("SketchLine", Obj("Line3D", startPoint=P(*a), endPoint=P(*b)), **kw)


class FakeDesign:
    def __init__(self, items, params=(), components=(), occurrences=(), name="Body"):
        self.timeline = Coll(items)
        self.timeline.markerPosition = len(items)
        self.allParameters = Coll(params)
        self.allComponents = Coll(components)
        self.rootComponent = Obj("Component", allOccurrences=Coll(occurrences))
        self.parentDocument = Obj("Document", name=name, dataFile=None)
        self.changes = []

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


class MarkerItem(Obj):
    """A timeline item whose health state is rolled_state while the marker is at or before it."""

    def __init__(self, name, entity, state=0, rolled_state=4, message=""):
        super().__init__("TimelineObject", name=name, entity=entity, errorOrWarningMessage=message,
                         isSuppressed=False, parentGroup=None)
        self.timeline = None
        self.index = None
        self._state, self._rolled = state, rolled_state

    @property
    def healthState(self):
        return self._rolled if self.timeline.markerPosition <= self.index else self._state


class MarkerTimeline(Coll):
    """A timeline that records every marker move."""

    def __init__(self, items, marker):
        super().__init__(items)
        self._marker = marker
        self.moves = []
        for i, item in enumerate(items):
            item.timeline, item.index = self, i

    @property
    def markerPosition(self):
        return self._marker

    @markerPosition.setter
    def markerPosition(self, value):
        self.moves.append(value)
        self._marker = value
