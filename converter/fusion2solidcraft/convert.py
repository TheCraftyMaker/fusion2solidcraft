"""The conversion loop: each timeline item in order, checked against Fusion, with the fallback where it differs."""

from __future__ import annotations

import logging
from typing import Callable, List, Optional, Set

from .check import CheckOutcome, check_result
from .context import FeatureContext, type_key
from .conversion_state import ConversionState
from .cut_overshoot import lengthened_note, longer_cut_steps
from .face_offset import offset_note, offset_steps
from .fallback import apply_fallback
from .feature_steps import FeatureFailed, feature_ids, mapped_steps, run_steps, suggestion
from .item_component import enter_component, expected_in_world
from .mcp_client import McpError, McpServerExited, McpTimeout
from .parity import FATAL_ERRORS, compare_in_checkpoint, hidden_names, hide_in_design
from .params import write_parameters
from .report import CONVERTED, FALLBACK, FEATURE_GEOMETRY_DIFFERS, FEATURE_NOT_SUPPORTED, SKETCH, Loss, Report
from .shape_check import check_shape
from .sketch_run import replay_sketch
from .suppressed import convert_suppressed, suppress_sketches
from .topology import seam_count

log = logging.getLogger(__name__)
Progress = Callable[[int, int, str], None]
# Other steps for a feature that SolidCraft refused, in the order to try them, each with its note for the report.
RETRIES = ((longer_cut_steps, lengthened_note), (offset_steps, offset_note))
GONE_RULE_OFF = ("components.json does not list the bodies of each component, so the fallback does not remove "
                 "picked bodies that Fusion no longer has: that rule is off")


class ConversionError(Exception):
    """The conversion cannot go on. `index` is the timeline index of the item it stopped at, or None."""

    def __init__(self, index: Optional[int], name: Optional[str], cause: object):
        where = f"timeline item {index} ({name})" if index is not None else "conversion"
        super().__init__(f"{where}: {cause}")
        self.index = index


def convert(bundle, session, report: Report, progress: Progress) -> None:
    """Build the bundle's design in the session, one timeline item at a time, then compare it with export.step.

    Each item goes into `report`. `progress(index, total, label)` is called once per timeline item.
    Raises ConversionError when the SolidCraft server stops or hangs, or SolidCraft fails a command that the
    conversion cannot go on without.
    """
    try:
        params = write_parameters(bundle, session)
    except Exception as err:
        raise ConversionError(None, None, f"the user parameters could not be written: {err}") from err
    if not bundle.lists_bodies():
        report.warnings.append(GONE_RULE_OFF)
    state = ConversionState(bundle, session, params, report.warnings)
    total = len(bundle.timeline)
    for item in bundle.timeline:
        try:
            status, losses = _convert_item(state, item)
        except McpError as err:
            raise ConversionError(item.index, item.name, err) from err
        except Exception as err:
            raise ConversionError(item.index, item.name, f"{type(err).__name__}: {err}") from err
        report.item(item.index, item.name, status, losses)
        progress(item.index, total, f"{item.name}: {status}")
    try:
        suppress_sketches(state)
        hidden = hidden_names(bundle, state.bodies, session)
        report.final_check = _final_compare(bundle, session, hidden)
        if hidden:
            hide_in_design(session, hidden, report.final_check)
    except FATAL_ERRORS as err:
        raise ConversionError(None, None, f"the final compare with export.step stopped: {err}") from err


def _convert_item(state: ConversionState, item):
    if item.suppressed:
        return convert_suppressed(state, item)
    if state.has_components:
        enter_component(state, item)
    if type_key(item.type) == "Sketch":
        return SKETCH, replay_sketch(state, item)
    return _feature(state, item)


def _feature(state: ConversionState, item):
    """Build one feature and check it against Fusion's result. A feature that does not convert falls back."""
    try:
        feature = state.bundle.feature(item.index)
    except KeyError:
        feature = {"index": item.index, "name": item.name, "type": item.type, "properties": {}, "picks": []}
    ctx = state.context(item.index, feature)
    checkpoint = f"item-{item.index}"
    state.session.checkpoint(checkpoint)
    state.bodies.checkpoint(checkpoint)
    try:
        ids = _build_and_check(ctx, item)
    except FeatureFailed as failed:
        apply_fallback(ctx, checkpoint, Loss(failed.code, item.index, failed.message, failed.suggestion))
        return FALLBACK, ctx.losses
    except (McpServerExited, McpTimeout):
        raise
    except Exception as err:  # pylint: disable=broad-exception-caught
        # A mapper or check that breaks on unexpected data: this feature falls back, the conversion goes on, and the
        # traceback goes to the log.
        log.exception("timeline item %d (%s): the converter failed on this feature", item.index, item.name)
        message = f"the converter failed on this feature: {type(err).__name__}: {err}"
        apply_fallback(ctx, checkpoint, Loss(FEATURE_NOT_SUPPORTED, item.index, message, None))
        return FALLBACK, ctx.losses
    state.session.forget(checkpoint)
    state.built[item.index] = ids
    return CONVERTED, ctx.losses


def _build_and_check(ctx: FeatureContext, item) -> List[int]:
    """Map the feature, run its steps and check the result. Returns the SolidCraft feature ids that the steps made. Raises
    FeatureFailed with the loss of a feature that does not convert."""
    steps = mapped_steps(ctx, item)
    before = set(ctx.session.body_names())
    ran, results, retried = _run_or_retry(ctx, steps)
    expected = ctx.bundle.result(item.index)
    ids = feature_ids(ran, results)
    notes = []
    if expected is not None:
        outcome = _check(ctx, before, results, expected_in_world(ctx.bundle, item.index, expected))
        if not outcome.ok:
            raise FeatureFailed(FEATURE_GEOMETRY_DIFFERS, "; ".join(outcome.reasons + retried), suggestion(steps))
        notes = outcome.notes
    ctx.warnings.extend(f"timeline item {item.index} ({item.name}): {note}" for note in retried + notes)
    return ids


def _run_or_retry(ctx: FeatureContext, steps: List[dict]):
    """Run the steps, or the first of RETRIES that SolidCraft takes when it refuses them: (steps, results, notes). The steps
    are those that ran. When it refuses every one, the first refusal is raised."""
    try:
        return steps, run_steps(ctx.session, steps), []
    except FeatureFailed as failed:
        for other_steps, note in RETRIES:
            other = other_steps(ctx, steps, failed)
            if other is None:
                continue
            try:
                return other, run_steps(ctx.session, other), [note(failed)]
            except FeatureFailed:
                continue
        raise


def _check(ctx: FeatureContext, before: Set[str], results: list, expected: dict) -> CheckOutcome:
    """Check the bodies that the feature touched: the SolidCraft bodies of the Fusion tokens in the result, the new
    bodies and the bodies that the batch reports as changed. On a pass, point each token at its partner."""
    mapped = {b["token"]: ctx.bodies.sc_name(b["token"]) for b in expected["bodies"] if ctx.bodies.has(b["token"])}
    touched = set(mapped.values())
    for result in results:
        if isinstance(result, dict):
            touched.update(result.get("created_bodies") or [])
            touched.update(result.get("changed_bodies") or [])
    names = set(ctx.session.body_names())
    touched = (touched | (names - before)) & names
    measured = ctx.session.measure(sorted(touched))["bodies"] if touched else []
    subset = [dict(b, edges=b["edges"] - seam_count(ctx.session, b)) for b in measured]
    outcome = check_result({"bodies": subset}, expected, mapped)
    if not outcome.ok or not ctx.shape_proven:
        outcome = check_shape(ctx, subset, expected, mapped, outcome)
    if outcome.ok:
        fusion = {b["token"]: b for b in expected["bodies"]}
        for token, sc_name in outcome.pairs.items():
            if not ctx.bodies.has(token) or ctx.bodies.sc_name(token) != sc_name:
                ctx.bodies.assign(token, sc_name, fusion[token]["name"], fusion[token].get("component"))
        for token, sc_name in ctx.bodies.items():
            if sc_name not in names:
                ctx.bodies.drop(token)
    return outcome


def _final_compare(bundle, session, hidden=()) -> dict:
    """Compare the bodies of the design with the bodies of export.step: pair them by volume, area and bounding box, then
    prove the shape of each pair with the surface deviation (see parity.py). The bodies in `hidden` are not in
    export.step, so the compare leaves them out. A SolidCraft error or bad measure data that stops only the compare
    gives a failed compare, so the finished design is kept; the errors in FATAL_ERRORS go on."""
    try:
        return compare_in_checkpoint(bundle, session, hidden)
    except FATAL_ERRORS:
        raise
    except McpError as err:
        return {"ok": False, "reasons": [f"the final compare could not run: {err}"]}
    except (ValueError, KeyError, TypeError) as err:
        return {"ok": False, "reasons": [f"the final compare could not run: {type(err).__name__}: {err}"]}
