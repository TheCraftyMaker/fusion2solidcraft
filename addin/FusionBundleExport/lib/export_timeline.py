"""Timeline items and their health."""
from contextlib import contextmanager

from .common import short_type

# FeatureHealthStates: 0 healthy, 1 warning, 3 suppressed. Every other state (2 error, 4 rolled back,
# 5 unknown) blocks the export, because Fusion shows a broken feature such as Extrude42 as state 4.
_HEALTH = {0: "ok", 1: "warning", 3: "ok"}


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
        items.append({
            "index": i,
            "name": item.name,
            "type": item_type(item),
            "health": _HEALTH.get(int(item.healthState), "error"),
            "health_message": item.errorOrWarningMessage or "",
            "suppressed": bool(item.isSuppressed),
            "group": group.name if group else None,
        })
    return items
