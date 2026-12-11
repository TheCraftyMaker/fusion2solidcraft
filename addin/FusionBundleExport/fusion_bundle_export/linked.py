"""Linked features: a feature that Fusion mirrors from another component.

On the side where the marker reads it, such an item reports health state 4 and cannot read its operation or its picks.
The linked feature in the other component is the real one."""
from .common import READ_ERRORS, iterate, log


def linked_features(entity):
    """The features that the entity links to, or an empty list when it has none or Fusion cannot read them."""
    try:
        return iterate(getattr(entity, "linkedFeatures", None))
    except READ_ERRORS:
        log.warning("linkedFeatures cannot be read, so the item is treated as having none", exc_info=True)
        return []


def describe(feature):
    """The name of a linked feature and the name of its component."""
    return {"name": feature.name, "component": feature.parentComponent.name}


def marker_index(feature, default):
    """The timeline index of the feature, or `default` when Fusion gives none."""
    try:
        return feature.timelineObject.index
    except READ_ERRORS:
        log.warning("timelineObject cannot be read, so the item index is used for the marker", exc_info=True)
        return default


def linked_objects(items, held):
    """Index to linked feature objects, for the timeline items that took their health from linked features."""
    return {item["index"]: linked_features(held[item["index"]]) for item in items if item.get("linked_features")}
