"""Timeline items and their health."""
from collections import namedtuple
from contextlib import contextmanager

from .common import short_type
from .linked import describe, linked_features, linked_objects

# FeatureHealthStates: 0 healthy, 1 warning, 2 error, 3 suppressed, 4 rolled back, 5 unknown.
_HEALTH = {0: "ok", 1: "warning", 2: "error", 3: "ok"}
_STATE_NAMES = {4: "RolledBack", 5: "Unknown"}
_SEVERITY = {"ok": 0, "warning": 1, "unknown": 2, "error": 3}


def _linked_health(features):
    """The worst health of the linked features, with their messages."""
    worst, lines = "ok", []
    for feature in features:
        state = int(feature.healthState)
        health = _HEALTH.get(state, "unknown")
        if _SEVERITY[health] > _SEVERITY[worst]:
            worst = health
        if health != "ok":
            text = feature.errorOrWarningMessage or "state %d" % state
            lines.append("linked feature %s (%s): %s" % (feature.name, feature.parentComponent.name, text))
    return worst, "; ".join(lines)


def _unknown(item, state):
    return "unknown state: %s reports health state %d (%s)" % (item.name, state, _STATE_NAMES[state])


def item_health(item):
    """(health, message, linked features) of a timeline item, read with the marker at the end.

    State 4 with the marker past the item belongs to a linked feature: its health is the health of the linked
    features. Without linked features the state has no known meaning, so it is reported as unknown."""
    state = int(item.healthState)
    if state not in _STATE_NAMES:
        return _HEALTH.get(state, "unknown"), item.errorOrWarningMessage or "", []
    rolled = getattr(item, "isRolledBack", False) is True
    linked = linked_features(item.entity) if state == 4 and not rolled else []
    if not linked:
        return "unknown", _unknown(item, state), []
    health, message = _linked_health(linked)
    return health, message, [describe(f) for f in linked]


def item_type(item):
    entity = item.entity
    if entity is None:
        return "Unknown"
    name = short_type(entity)
    return name[: -len("Feature")] if name.endswith("Feature") and name != "Feature" else name


@contextmanager
def marker_at_end(timeline):
    """Fusion reports items after the marker as rolled back and cannot read their entities.

    Moves the marker to the end, and puts it back at its first position afterwards, also when a read fails."""
    start = timeline.markerPosition
    if start != timeline.count:
        timeline.markerPosition = timeline.count
    try:
        yield
    finally:
        if timeline.markerPosition != start:
            timeline.markerPosition = start


def read_timeline(design):
    timeline = design.timeline
    with marker_at_end(timeline):
        return _read_items(timeline)


def _read_items(timeline):
    items = []
    for i in range(timeline.count):
        item = timeline.item(i)
        group = item.parentGroup
        health, message, linked = item_health(item)
        record = {
            "index": i,
            "name": item.name,
            "type": item_type(item),
            "health": health,
            "health_message": message,
            "suppressed": bool(item.isSuppressed),
            "group": group.name if group else None,
        }
        if linked:
            record["linked_features"] = linked
        items.append(record)
    return items


# The timeline items as records, the entity of each item, and the linked features of the items that have them.
TimelineSnapshot = namedtuple("TimelineSnapshot", ["timeline", "items", "held", "links"])


def snapshot_timeline(design):
    """Reads the items and holds their entities, with the marker at the end, for an export that moves the marker itself."""
    timeline = design.timeline
    with marker_at_end(timeline):
        items = read_timeline(design)
        held = [timeline.item(i).entity for i in range(timeline.count)]
        return TimelineSnapshot(timeline, items, held, linked_objects(items, held))
