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
    def __init__(self, name, expression, value, unit="cm", created_by=None, role=None, user=False):
        super().__init__("UserParameter" if user else "ModelParameter", name=name, expression=expression,
                         value=value, unit=unit, createdBy=created_by, role=role)


def timeline_item(name, entity=None, state=0, message="", suppressed=False, group=None):
    return Obj("TimelineObject", name=name, entity=entity, healthState=state, errorOrWarningMessage=message,
               isSuppressed=suppressed, parentGroup=group)


def sketch(name="Sketch1", curves=(), texts=(), points=(), constraints=(), dimensions=(), plane=None):
    """Sketch points are the end and center points of the curves, the origin and the given free points."""
    origin = Obj("SketchPoint", geometry=P(0, 0, 0))
    all_points = [origin]
    for c in curves:
        for attr in ("startSketchPoint", "endSketchPoint", "centerSketchPoint"):
            if hasattr(c, attr):
                all_points.append(getattr(c, attr))
    all_points.extend(points)
    return Obj("Sketch", name=name, sketchCurves=Coll(curves), sketchTexts=Coll(texts),
               sketchPoints=Coll(all_points), originPoint=origin, geometricConstraints=Coll(constraints),
               sketchDimensions=Coll(dimensions), referencePlane=plane if plane is not None else Obj("ConstructionPlane", name="XY"),
               transform=Matrix(1.0, 2.0, 3.0))


def curve(kind, geometry, construction=False, reference=False, referenced=None, ends=None):
    """ends gives the sketch points of a curve whose geometry has no start and end point (an elliptical arc)."""
    c = Obj(kind, geometry=geometry, isConstruction=construction, isReference=reference, referencedEntity=referenced)
    if ends is not None:
        c.startSketchPoint = Obj("SketchPoint", geometry=ends[0])
        c.endSketchPoint = Obj("SketchPoint", geometry=ends[1])
    for attr, source in (("startSketchPoint", "startPoint"), ("endSketchPoint", "endPoint"),
                         ("centerSketchPoint", "center")):
        if hasattr(geometry, source):
            setattr(c, attr, Obj("SketchPoint", geometry=getattr(geometry, source)))
    return c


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


class MarkerItem(Obj):
    """A timeline item whose health state is rolled_state while the marker is at or before it."""

    def __init__(self, name, entity, state=0, rolled_state=4, message=""):
        super().__init__("TimelineObject", name=name, errorOrWarningMessage=message,
                         isSuppressed=False, parentGroup=None)
        self.timeline = None
        self.index = None
        self._state, self._rolled = state, rolled_state
        self._entity = entity

    @property
    def healthState(self):
        return self._rolled if self.timeline.markerPosition <= self.index else self._state

    @property
    def entity(self):
        """Fusion cannot read the entity of an item after the marker."""
        return None if self.timeline.markerPosition <= self.index else self._entity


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


class OpenItem(MarkerItem):
    """A timeline item whose entity reads at every marker position, as Fusion does for the item at the marker."""

    @property
    def entity(self):
        return self._entity


class RolledFeature(Obj):
    """A feature whose gated attributes raise like Fusion unless the marker is just before the item (gate 'before') or
    just after it (gate 'after'). Set .item to the OpenItem that holds the feature."""

    def __init__(self, object_type, gates=None, **attrs):
        super().__init__(object_type, **attrs)
        self._gates = gates or {}
        self.item = None

    def __getattribute__(self, name):
        gates = object.__getattribute__(self, "__dict__").get("_gates", {})
        if name in gates:
            item = object.__getattribute__(self, "item")
            pos = item.timeline.markerPosition
            if pos != (item.index if gates[name] == "before" else item.index + 1):
                raise RuntimeError("2 : InternalValidationError : marker at %d" % pos)
        return object.__getattribute__(self, name)


def open_design(entities, marker=None):
    """A design whose timeline holds OpenItems for the (name, entity) pairs. The marker starts at `marker`."""
    items = [ent if isinstance(ent, OpenItem) else OpenItem(name, ent, rolled_state=0) for name, ent in entities]
    for (_, ent), item in zip(entities, items):
        if isinstance(ent, RolledFeature):
            ent.item = item
    design = FakeDesign([])
    design.timeline = MarkerTimeline(items, len(items) if marker is None else marker)
    return design


def body(name="Body1", component="Body", faces=6, edges=12, volume=1.0, area=6.0, box=((0, 0, 0), (1, 1, 1)), **kw):
    return Obj("BRepBody", name=name, parentComponent=Obj("Component", name=component), faces=Coll([None] * faces),
               edges=Coll([None] * edges), volume=volume, area=area,
               boundingBox=Obj("BoundingBox3D", minPoint=P(*box[0]), maxPoint=P(*box[1])), **kw)


def extrude(**attrs):
    """An ExtrudeFeature. Like Fusion's, it has participantBodies (empty unless given)."""
    attrs.setdefault("participantBodies", Coll([]))
    return Obj("ExtrudeFeature", **attrs)


def linked_feature(name="Extrude16", component="Window", state=0, message="", timeline_index=None, **attrs):
    """A feature in another component, as Fusion lists it in linkedFeatures of the Body-side item."""
    feature = extrude(name=name, parentComponent=Obj("Component", name=component), healthState=state,
                      errorOrWarningMessage=message, **attrs)
    if timeline_index is not None:
        feature.timelineObject = Obj("TimelineObject", index=timeline_index)
    return feature


def linked_item(name, linked, state=4):
    """The Body-side item of a linked feature. Fusion reports state 4 for it at every marker position, and its
    operation, participantBodies and bodies do not read."""
    entity = extrude(linkedFeatures=Coll(linked), operation=Raises("InternalValidationError : dmExtrude || dcExtrude"),
                     participantBodies=Raises("Didn't roll editing feature back"), bodies=Raises("not readable"))
    return OpenItem(name, entity, state=state, rolled_state=state)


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


def nurbs(degree, control_points, knots, weights=None, periodic=False, closed=False):
    """A NurbsCurve3D. getData returns (ok, points, degree, knots, isRational, weights, isPeriodic) as in Fusion."""
    pts = [P(*p) for p in control_points]
    w = weights if weights is not None else [1.0] * len(pts)
    return Obj("NurbsCurve3D", isClosed=closed,
               getData=lambda: (True, pts, degree, tuple(knots), weights is not None, tuple(w), periodic))
