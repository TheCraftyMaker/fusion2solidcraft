"""The thread data of a tapped hole or of a thread feature, as one record.

The record is `thread_record` in schema/features/hole.schema.json."""
from ..feature_reading import expr

_INFO = (("thread_type", "threadType"), ("designation", "threadDesignation"), ("class", "threadClass"),
         ("size", "threadSize"), ("is_internal", "isInternal"), ("is_tapered", "isTapered"),
         ("angle", "threadAngle"), ("pitch_cm", "threadPitch"), ("major_diameter_cm", "majorDiameter"),
         ("minor_diameter_cm", "minorDiameter"), ("pitch_diameter_cm", "pitchDiameter"))


def thread_record(reader, info, feature=None):
    """`info` is a ThreadInfo. `feature` is the ThreadFeature that holds the modeled and length settings, or None. The
    handedness comes from the feature when it has one."""
    record = {key: reader.get(info, attr) for key, attr in _INFO}
    record["is_right_handed"] = reader.get(feature or info, "isRightHanded", bool)
    record["is_modeled"] = reader.get(feature, "isModeled", bool) if feature is not None else None
    record["is_full_length"] = reader.get(feature, "isFullLength", bool) if feature is not None else None
    limited = record["is_full_length"] is False
    record["length"] = reader.get(feature, "threadLength", expr) if limited else None
    record["offset"] = reader.get(feature, "threadOffset", expr) if limited else None
    return record
