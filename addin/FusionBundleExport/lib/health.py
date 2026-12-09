"""Timeline health: which items block an export, and the message that names them."""
from collections import namedtuple

BrokenItem = namedtuple("BrokenItem", ["index", "name", "health", "message"])

_BROKEN_STATES = ("error", "warning", "unknown")
_HEADER = "The design has timeline items with errors or warnings. Repair them in Fusion, then export the design again."
_NO_MESSAGE = "(no message from Fusion)"


def broken_items(items):
    return [
        BrokenItem(i["index"], i["name"], i["health"], i.get("health_message", ""))
        for i in items
        if i["health"] in _BROKEN_STATES
    ]


def broken_message(items):
    lines = [_HEADER]
    for item in items:
        lines.append("  %d  %s  %s  %s" % (item.index, item.name, item.health, item.message or _NO_MESSAGE))
    return "\n".join(lines)
