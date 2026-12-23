"""The import of a fallback: Fusion's bodies from results/<index>.step take the Fusion names."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace
from typing import List, Optional, Set, Tuple

from .context import sc_component
from .item_component import expected_in_world
from .mappers.derive import step_body_names
from .result_match import identify
from .session import ImportRefused

# SolidCraft's warning about a solid that did not come in whole: its name, or its STEP id when it has no name, and then
# what happened to it. The name can hold any text, so the pattern reads the words after it.
_NOT_WHOLE = re.compile(r"solid (?:'.*'|#\d+): (not imported|imported as surfaces|left out): ")
_SKIPPED = "not imported"


class NothingCertain(Exception):
    """No imported body is certainly a body of the Fusion result."""


def note_fallback(ctx, reason: str) -> None:
    """Add `reason` to the fallback loss, which is the last loss, and to the warnings."""
    ctx.losses[-1] = replace(ctx.losses[-1], message=f"{ctx.losses[-1].message}; {reason}")
    ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature.get('name')}): {reason}")


def import_results(ctx, result_bodies: List[dict], found: List[Tuple[str, str]]) -> None:
    """Import results/<index>.step with the Fusion names and bind the Fusion tokens to the imported bodies. A body that
    cannot be identified stays out, and the loss says so."""
    copies = Counter(b["token"] for b in result_bodies)
    listed = list({b["token"]: b for b in result_bodies}.values())
    data = ctx.bundle.result_step(ctx.index)
    if data is None:
        _nothing_imported(ctx, listed, found, f"the bundle has no results/{ctx.index}.step")
        return
    used = set(ctx.session.body_names())
    names = [ctx.bodies.bind(b["token"], b["name"], b.get("component"), used) for b in listed]
    match = _Match(ctx, listed, names, [copies[b["token"]] for b in listed], data)
    try:
        # results/<index>.step holds the bodies in the frame of their component, so they go into that component.
        final = ctx.session.import_step(data, names, sc_component(ctx.session, listed[0].get("component")),
                                        feature_name=ctx.feature.get("name"), pick=match.pick)
    except NothingCertain as err:
        _nothing_imported(ctx, listed, found, str(err))
    except ImportRefused as err:
        _nothing_imported(ctx, listed, found, f"SolidCraft refused the import: {err}")
    except ValueError as err:
        _nothing_imported(ctx, listed, found, f"Fusion's bodies could not be imported: {err}")
    else:
        if match.pieces is None:
            _bind_in_order(ctx, listed, names, final)
            if match.not_whole:
                note_fallback(ctx, "; ".join(match.not_whole))
        else:
            _bind_identified(ctx, listed, match, final)


class _Match:
    """Decides which imported body is which listed body. `pieces` stays None when the order of the import says it."""

    def __init__(self, ctx, listed: List[dict], names: List[str], copies: List[int], data: bytes):
        self.ctx, self.listed, self.names, self.copies = ctx, listed, names, copies
        self.solids = len(step_body_names(data))
        self.pieces: Optional[List[List[str]]] = None
        self.not_whole: List[str] = []
        self.created: List[str] = []

    def pick(self, created: List[str], warnings: List[str]) -> Optional[List[Optional[str]]]:
        """The name of each imported body, or None for a body to remove. None for all of it when one body came in for
        each listed body, no solid was skipped and the STEP holds no more solids than the result lists."""
        self.created = list(created)
        self.not_whole = [w for w in warnings if _NOT_WHOLE.match(w)]
        skipped = any(_NOT_WHOLE.match(w).group(1) == _SKIPPED for w in self.not_whole)
        if not skipped and len(created) == len(self.listed) == sum(self.copies) and self.solids <= len(created):
            return None
        measured = self.ctx.session.measure(created)["bodies"] if created else []
        # measure reports world coordinates, and the boxes of the result are in the frame of their component.
        world = expected_in_world(self.ctx.bundle, self.ctx.index, {"bodies": self.listed})["bodies"]
        self.pieces = identify(world, self.copies, measured)
        if not any(self.pieces):
            raise NothingCertain("; ".join([f"SolidCraft made {len(created)} bodies for the {len(self.listed)} of "
                                            "Fusion's result, and none of them is certainly one of those", *self.not_whole]))
        wanted = {}
        used = set(self.ctx.session.body_names()) | set(self.names)
        for name, pieces in zip(self.names, self.pieces):
            for i, piece in enumerate(pieces):
                wanted[piece] = name if i == 0 else _free(name, used)
                used.add(wanted[piece])
        return [wanted.get(c) for c in created]


def _free(name: str, used: Set[str]) -> str:
    n = 2
    while f"{name} ({n})" in used:
        n += 1
    return f"{name} ({n})"


def _bind_in_order(ctx, listed: List[dict], names: List[str], final: List[str]) -> None:
    for b, wanted, name in zip(listed, names, final):
        if name != wanted:
            _bind_renamed(ctx, b, wanted, name)


def _bind_renamed(ctx, body: dict, wanted: str, name: str) -> None:
    """Point the token of `body` at `name`, with a warning when that is not the name `wanted`."""
    ctx.bodies.assign(body["token"], name, body["name"], body.get("component"))
    if name != wanted:
        ctx.warnings.append(f"timeline item {ctx.index} ({ctx.feature.get('name')}): the imported body "
                            f"{body['name']!r} is named {name!r} in SolidCraft, because SolidCraft refused the "
                            f"name {wanted!r}")


def _bind_identified(ctx, listed: List[dict], match: _Match, final: List[Optional[str]]) -> None:
    """Bind the tokens to the bodies that `match` identified and add what it left out to the loss."""
    named = dict(zip(match.created, final))
    notes, unknown = [], []
    for b, wanted, pieces in zip(listed, match.names, match.pieces):
        if not pieces:
            ctx.bodies.drop(b["token"])
            unknown.append(f"{b['name']} (token {b['token']})")
            continue
        got = [named[p] for p in pieces]
        _bind_renamed(ctx, b, wanted, got[0])
        ctx.bodies.set_lumps(b["token"], got[1:])
        if len(got) > 1:
            notes.append(f"Fusion's body {b['name']} has {len(got)} lumps, which are the bodies {', '.join(got)} "
                         "in SolidCraft")
    if unknown:
        notes.append("not imported, because no SolidCraft body is certainly it: " + ", ".join(unknown))
    removed = final.count(None)
    if removed:
        notes.append(f"removed {removed} imported {'body' if removed == 1 else 'bodies'} that could not be identified "
                     "as a body of Fusion's result")
    notes += match.not_whole
    if notes:
        note_fallback(ctx, "; ".join(notes))


def _nothing_imported(ctx, listed: List[dict], found: List[Tuple[str, str]], cause: str) -> None:
    """The import changed nothing, but the bodies that this feature changed or used up are already removed, so the run
    goes on without them and without Fusion's bodies of this item."""
    for b in listed:
        ctx.bodies.drop(b["token"])
    reason = f"the fallback imported nothing: {cause}; Fusion's bodies that are missing: " + ", ".join(
        f"{b['name']} (token {b['token']})" for b in listed)
    if found:
        reason += "; the bodies that the feature changed or used up were removed: " + ", ".join(
            f"{n} (token {t})" for t, n in found)
    note_fallback(ctx, reason)
