"""Fake Fusion timeline objects for the rollback tests: items whose entities read only at some marker positions."""

from fusion import Coll, FakeDesign, Obj, Raises, extrude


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
