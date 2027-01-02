"""Web: the curves, the thickness and its side, the extent, the draft, the root fillet, and whether the ends run on to the
body."""
from ._rib_web import CURVES, common


def read(r, f):
    return dict(common(r, f), is_extended=r.get(f, "isExtended", bool))


def register(readers):
    readers.add("Web", read=read, picks=[CURVES])
