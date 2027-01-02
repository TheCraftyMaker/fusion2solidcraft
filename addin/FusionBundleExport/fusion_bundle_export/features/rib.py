"""Rib: the curves, the thickness and its side, the extent, the draft with its pull direction, and the root fillet."""
from ._rib_web import CURVES, common


def read(r, f):
    return dict(common(r, f), is_draft_direction_flipped=r.get(f, "isDraftDirectionFlipped", bool))


def register(readers):
    readers.add("Rib", read=read, picks=[CURVES, ("draftPullDirection", "pull")])
