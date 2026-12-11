"""The conversion loop: each timeline item in order, checked against Fusion, with the fallback where it differs."""

from __future__ import annotations

import copy
import re
from collections import Counter
from typing import Callable, Dict, List, Optional, Set, Tuple

from .check import CheckOutcome, check_result, count_differences, fusion_body, sc_body
from .context import BodyMap, FeatureContext, NotMapped, sc_component, type_key
from .fallback import FallbackError, apply_fallback
from .mappers import mapper_for
from .mappers.components import moved_placement
from .mcp_client import McpError, McpServerExited, McpTimeout
from .parity import ParityStopped, final_check
from .params import ParamMap, write_parameters
from .picks import Unresolved
from .report import (
    CONVERTED,
    FALLBACK,
    FEATURE_GEOMETRY_DIFFERS,
    FEATURE_NOT_SUPPORTED,
    SELECTION_UNRESOLVED,
    SKETCH,
    SKETCH_CONSTRAINT_DROPPED,
    Loss,
    Report,
)
from .session import StepFailed
from .shape import TOLERANCE_MM, Undecided, deviation
from .sketch_offsets import OffsetKey, offset_key
from .sketches import sketch_build
from .topology import edge_at, is_seam
from .units import point_mm

SHAPE_CHECKPOINT = "shape"
Progress = Callable[[int, int, str], None]
GONE_RULE_OFF = ("components.json does not list the bodies of each component, so the fallback does not remove "
                 "picked bodies that Fusion no longer has: that rule is off")


class ConversionError(Exception):
    """The conversion cannot go on. `index` is the timeline index of the item it stopped at, or None."""

    def __init__(self, index: Optional[int], name: Optional[str], cause: object):
        where = f"timeline item {index} ({name})" if index is not None else "conversion"
        super().__init__(f"{where}: {cause}")
        self.index = index


class _Failed(Exception):
    """A feature that did not convert, with the loss to record."""

    def __init__(self, code: str, message: str, suggestion: Optional[str] = None):
        super().__init__(message)
        self.code, self.message, self.suggestion = code, message, suggestion


class _State:
    def __init__(self, bundle, session, params: ParamMap, warnings: Optional[List[str]] = None):
        self.bundle = bundle
        self.warnings = [] if warnings is None else warnings
        self.session = session
        self.params = params
        self.bodies = BodyMap()
        self.sketches: Dict[int, Optional[str]] = {}
        self.sketch_refs: Dict[int, Tuple[int, Dict[str, str]]] = {}
        self.sketch_names: Set[str] = set()
        self.bundle_sketch_names = {i.name for i in bundle.timeline if type_key(i.type) == "Sketch"}
        self.has_components = bool(bundle.components()["occurrences"])
        self.sketch_components = _sketch_components(bundle) if self.has_components else {}

    def context(self, index: int, feature: dict) -> FeatureContext:
        return FeatureContext(bundle=self.bundle, index=index, feature=feature, bodies=self.bodies, params=self.params,
                              session=self.session, sketches=self.sketches, sketch_refs=self.sketch_refs, warnings=self.warnings)


def _result_component(bundle, index: int) -> Optional[str]:
    result = bundle.result(index)
    bodies = result["bodies"] if result else []
    return bodies[0].get("component") if bodies else None


def _sketch_components(bundle) -> Dict[int, str]:
    """The Fusion component of each sketch: the component of the first feature with a result that uses the sketch."""
    found: Dict[int, str] = {}
    for item in bundle.timeline:
        if type_key(item.type) == "Sketch":
            continue
        try:
            picks = bundle.feature(item.index).get("picks", [])
        except KeyError:
            continue
        component = _result_component(bundle, item.index)
        for pick in picks:
            if component and pick.get("kind") == "profile" and pick.get("sketch_index") not in found:
                found[pick["sketch_index"]] = component
    return found


def _target_component(state: "_State", index: int) -> Optional[str]:
    """The Fusion component that the timeline item works in, or None when the item does not say (it then runs where it
    is): a sketch works in the component of the feature that uses it, a feature in the component of its result body."""
    item = next(i for i in state.bundle.timeline if i.index == index)
    kind = type_key(item.type)
    if kind in ("Occurrence", "ConstructionPlane", "Derive"):
        return None
    if kind == "Sketch":
        return state.sketch_components.get(index)
    return _result_component(state.bundle, index)


def _enter_component(state: "_State", item) -> None:
    """Activate the component that the item belongs to (the root for a root feature), so that it does not run in the
    component that the last Occurrence left active."""
    component = _target_component(state, item.index)
    if component is not None:
        state.session.activate(sc_component(state.session, component))


def _expected_in_world(bundle, index: int, expected: dict) -> dict:
    """Fusion's result boxes are in the frame of the body's component. SolidCraft measures in the world, so the box of a
    body in a component that has moved goes through the placement of that component."""
    bodies = []
    for body in expected["bodies"]:
        matrix = moved_placement(bundle, index, body.get("component"))
        if matrix is not None:
            lo, hi = body["bbox_cm"][:3], body["bbox_cm"][3:]
            corners = [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
            moved = [[sum(matrix[4 * r + c] * p[c] for c in range(3)) + matrix[4 * r + 3] for r in range(3)] for p in corners]
            body = dict(body, bbox_cm=[min(m[a] for m in moved) for a in range(3)] + [max(m[a] for m in moved) for a in range(3)])
        bodies.append(body)
    return dict(expected, bodies=bodies)


def convert(bundle, session, report: Report, progress: Progress) -> None:
    """Build the bundle's design in the session, one timeline item at a time, then compare it with export.step.

    Each item goes into `report`. `progress(index, total, label)` is called once per timeline item.
    Raises ConversionError when the SolidCraft server stops or hangs, or a fallback cannot import Fusion's bodies.
    """
    try:
        params = write_parameters(bundle, session)
    except Exception as err:
        raise ConversionError(None, None, f"the user parameters could not be written: {err}") from err
    if not bundle.lists_bodies():
        report.warnings.append(GONE_RULE_OFF)
    state = _State(bundle, session, params, report.warnings)
    total = len(bundle.timeline)
    for item in bundle.timeline:
        try:
            status, losses = _convert_item(state, item)
        except (McpError, FallbackError) as err:
            raise ConversionError(item.index, item.name, err) from err
        except Exception as err:
            raise ConversionError(item.index, item.name, f"{type(err).__name__}: {err}") from err
        report.item(item.index, item.name, status, losses)
        progress(item.index, total, f"{item.name}: {status}")
    try:
        hidden = _hidden_names(state, session)
        report.final_check = _final_compare(bundle, session, hidden)
        if hidden:
            _hide_in_design(session, hidden, report.final_check)
    except FATAL_ERRORS as err:
        raise ConversionError(None, None, f"the final compare with export.step stopped: {err}") from err


def _convert_item(state: _State, item):
    if state.has_components and not item.suppressed:
        _enter_component(state, item)
    if type_key(item.type) == "Sketch":
        if item.suppressed:
            state.sketches[item.index] = None
            return SKETCH, [Loss(FEATURE_NOT_SUPPORTED, item.index, "the sketch is suppressed in Fusion", None)]
        return SKETCH, _sketch(state, item)
    if item.suppressed:
        loss = Loss(FEATURE_NOT_SUPPORTED, item.index, "the item is suppressed in Fusion, so it changes nothing", None)
        return FALLBACK, [loss]
    return _feature(state, item)


def _sketch(state: _State, item) -> List[Loss]:
    run = _SketchRun(state, item)
    while True:
        try:
            run.build()
        except Exception as err:
            return run.failed(f"{type(err).__name__}: {err}")
        try:
            results = run.run_steps()
        except _SketchRefused as err:
            return run.failed(err.reason)
        if results is not None:
            return run.finish(results)


class _SketchRefused(Exception):
    """SolidCraft refused a sketch step that no retry can fix."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class _SketchRun:
    """One sketch item replayed in SolidCraft: its steps, and what changes in them after SolidCraft refuses a step."""

    def __init__(self, state: _State, item):
        self.state, self.item = state, item
        self.sketch = _resolved_sketch(state, item)
        self.fusion_name = self.sketch["name"]
        self.name = self.sketch["name"] = _free_sketch_name(state, self.fusion_name)
        self.refused: Dict[OffsetKey, str] = {}  # each offset step that is drawn as recorded, and why
        self.counts: Dict[OffsetKey, int] = {}  # the number of curves that Fusion recorded for each offset step
        self.dropped_steps: List[dict] = []
        self.curve_ids: Dict[str, str] = {}
        self.steps: List[dict] = []
        self.built: List[Loss] = []  # what the mapper itself leaves out
        self.extra: List[Loss] = []  # what SolidCraft refused, on top of that
        self.dropped = False
        self.renames = 0

    def _body(self, token: str) -> Optional[str]:
        bodies = self.state.bodies
        return bodies.sc_name(token) if bodies.has(token) else None

    def build(self) -> None:
        """Map the sketch again with what SolidCraft refused so far. Nothing changes when the mapper raises."""
        self.sketch["name"] = self.name
        self.counts.clear()
        built, built_losses, ids = sketch_build(self.item.index, self.sketch, self.state.params, self._body,
                                                self.refused, self.counts)
        self.curve_ids.clear()
        self.curve_ids.update(ids)
        built = [s for s in built if s not in self.dropped_steps]
        self.steps = built + [{"command": "sketch.solve", "params": {"sketch": self.name}}]
        self.built = built_losses

    def failed(self, why: str) -> List[Loss]:
        return _sketch_failed(self.state, self.item, self.built + self.extra, self.name, why)

    def run_steps(self) -> Optional[list]:
        """Run the steps until SolidCraft takes them. Returns the results, or None when the steps must be built
        again. Raises _SketchRefused when no retry can help."""
        while True:
            try:
                results, wrong = _batch_checked(self.state.session, self.steps, self.counts)
            except StepFailed as err:
                step = self.steps[err.step] if 0 <= err.step < len(self.steps) else None
                command = step["command"] if step else "?"
                if self._rename(command, err) or self._refuse_offset(command, step, err):
                    return None
                if self._drop_constraint(command, step, err):
                    continue  # the same steps without the refused one: no new build
                raise _SketchRefused(f"step {command}: {err.message}") from err
            except (McpServerExited, McpTimeout):
                raise
            except McpError as err:
                raise _SketchRefused(str(err)) from err
            if wrong is None:
                return results
            key, made = wrong
            self.refused[key] = f"SolidCraft made {made} curves where Fusion recorded {self.counts[key]}"
            return None

    def _rename(self, command: str, err: StepFailed) -> bool:
        """SolidCraft already has a feature of this name, such as the sketch that it made for an extrude of a body
        face: take the next free name."""
        if command != "sketch.create" or "is called" not in err.message or self.renames >= MAX_SKETCH_RENAMES:
            return False
        self.state.sketch_names.add(self.name)
        self.renames += 1
        self.name = _free_sketch_name(self.state, self.fusion_name)
        return True

    def _refuse_offset(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """SolidCraft cannot make this offset (its curves would cross): draw the curves as Fusion has them."""
        if command != "sketch.offset" or offset_key(step["params"]) in self.refused:
            return False
        self.refused[offset_key(step["params"])] = f"SolidCraft refused sketch.offset: {err.message}"
        return True

    def _drop_constraint(self, command: str, step: Optional[dict], err: StepFailed) -> bool:
        """Leave out the first constraint or dimension that SolidCraft refuses, and record the loss."""
        if self.dropped or not (command.startswith("sketch.constraint.") or command == "sketch.dimension"):
            return False
        self.dropped = True
        self.extra.append(Loss(SKETCH_CONSTRAINT_DROPPED, self.item.index,
                               f"SolidCraft refused {command} {step['params']}: {err.message}",
                               "Add the constraint in SolidCraft if the sketch must stay constrained."))
        self.dropped_steps.append(step)
        self.steps = self.steps[: err.step] + self.steps[err.step + 1:]
        return True

    def finish(self, results: list) -> List[Loss]:
        """Record the built sketch in the state and return its losses."""
        state, index, name = self.state, self.item.index, self.name
        losses = self.built + self.extra
        state.sketches[index] = name
        state.sketch_names.add(name)
        feature_id = results[0].get("sketch") if results and isinstance(results[0], dict) else None
        if isinstance(feature_id, int) and not isinstance(feature_id, bool):
            state.sketch_refs[index] = (feature_id, dict(self.curve_ids))
        if name != self.fusion_name:
            state.warnings.append(f"timeline item {index} ({self.fusion_name}): the sketch is called {name} in "
                                  "SolidCraft, because SolidCraft or an earlier sketch already uses its name")
        solved = results[-1] if results and isinstance(results[-1], dict) else {}
        dof = solved.get("dof")
        if isinstance(dof, (int, float)) and dof > 0:
            losses.append(Loss(SKETCH_CONSTRAINT_DROPPED, index,
                               f"the sketch {name} has {dof:g} degrees of freedom left in SolidCraft",
                               "Add constraints or dimensions in SolidCraft if the sketch must be fully constrained."))
        return losses


def _resolved_sketch(state: _State, item) -> dict:
    """A copy of the sketch record in which each curve projected from an edge that SolidCraft cannot find is a
    reference curve."""
    sketch = copy.deepcopy(state.bundle.sketch(item.index))
    ctx = state.context(item.index, {})
    for curve in sketch["curves"]:
        source = curve.get("projected_from")
        if isinstance(source, dict) and source.get("kind") == "edge" and not _source_resolves(ctx, source):
            curve["projected_from"] = None
            curve["reference"] = True
    return sketch


MAX_SKETCH_RENAMES = 50
SKETCH_GUARD = "sketch-offset-guard"


def _made_curves(reply) -> Optional[int]:
    """The number of curves that a sketch.offset reply says it made, or None when the reply does not say."""
    if not isinstance(reply, dict):
        return None
    created = reply.get("created")
    curves = created.get("curves") if isinstance(created, dict) else reply.get("curves")
    if curves is None and isinstance(reply.get("sides"), list):
        curves = [c for side in reply["sides"] if isinstance(side, dict) for c in side.get("curves") or []]
    return len(curves) if isinstance(curves, list) else None


def _batch_checked(session, steps: List[dict], counts: Dict[OffsetKey, int]):
    """Run the sketch steps. When an offset made another number of curves than Fusion recorded for it, SolidCraft has
    offset more or fewer curves than Fusion did, so the sketch is taken back and the key of that offset step is
    returned with the number made. The result is (results, None) otherwise. A sketch without an offset needs no checkpoint."""
    if not any(step["command"] == "sketch.offset" for step in steps):
        return session.batch(steps), None
    session.checkpoint(SKETCH_GUARD)
    try:
        results = session.batch(steps)
    except (McpServerExited, McpTimeout):
        raise
    except Exception:
        # A batch is all or nothing, but the restore makes sure that no part of a refused batch stays.
        session.restore(SKETCH_GUARD)
        raise
    for step, reply in zip(steps, results):
        if step["command"] != "sketch.offset":
            continue
        key, made = offset_key(step["params"]), _made_curves(reply)
        if made is not None and key in counts and made != counts[key]:
            session.restore(SKETCH_GUARD)
            return results, (key, made)
    session.forget(SKETCH_GUARD)
    return results, None


def _free_sketch_name(state: _State, base: str) -> str:
    """The sketch name itself when no sketch has it yet, else `base (2)`, `base (3)` and so on. The numbered names skip the
    names of every sketch in the bundle, so a sketch that comes later still gets its own name."""
    if base not in state.sketch_names:
        return base
    name, n = f"{base} (2)", 2
    while name in state.sketch_names or name in state.bundle_sketch_names:
        n += 1
        name = f"{base} ({n})"
    return name


def _sketch_failed(state: _State, item, losses: List[Loss], name: str, why: str) -> List[Loss]:
    state.sketches[item.index] = None
    state.sketch_refs.pop(item.index, None)
    losses.append(Loss(FEATURE_NOT_SUPPORTED, item.index, f"the sketch {name} could not be built: {why}",
                       "The features that use this sketch fall back."))
    return losses


def _source_resolves(ctx: FeatureContext, source: dict) -> bool:
    token = source.get("body")
    point = source.get("point")
    if not token or not ctx.bodies.has(token) or not isinstance(point, list) or len(point) != 3:
        return False
    return edge_at(ctx, ctx.bodies.sc_name(token), point_mm(point))


def _feature(state: _State, item):
    session = state.session
    try:
        feature = state.bundle.feature(item.index)
    except KeyError:
        feature = {"index": item.index, "name": item.name, "type": item.type, "properties": {}, "picks": []}
    ctx = state.context(item.index, feature)
    checkpoint = f"item-{item.index}"
    session.checkpoint(checkpoint)
    state.bodies.checkpoint(checkpoint)
    try:
        mapper = mapper_for(item.type)
        if mapper is None:
            raise _Failed(FEATURE_NOT_SUPPORTED, f"the timeline type {item.type} has no mapping")
        try:
            linked = feature.get("linked_from")
            if isinstance(linked, list):
                raise NotMapped(f"linked feature in {len(linked)} components")
            steps = mapper(ctx)
        except NotMapped as err:
            raise _Failed(FEATURE_NOT_SUPPORTED, err.reason, err.suggestion)
        except Unresolved as err:
            raise _Failed(SELECTION_UNRESOLVED, err.reason, "Pick the face, edge or body again in SolidCraft.")
        before = set(session.body_names())
        try:
            results = session.batch(steps) if steps else []
        except StepFailed as err:
            raise _Failed(FEATURE_NOT_SUPPORTED, f"SolidCraft refused step {err.step}: {err.message}",
                          _suggestion(steps))
        except (McpServerExited, McpTimeout):
            raise
        except McpError as err:
            raise _Failed(FEATURE_NOT_SUPPORTED, f"SolidCraft refused the steps: {err}", _suggestion(steps))
        expected = state.bundle.result(item.index)
        if expected is not None:
            expected = _expected_in_world(state.bundle, item.index, expected)
            outcome = _check(ctx, before, results, expected)
            if not outcome.ok:
                raise _Failed(FEATURE_GEOMETRY_DIFFERS, "; ".join(outcome.reasons), _suggestion(steps))
            ctx.warnings.extend(f"timeline item {item.index} ({item.name}): {note}" for note in outcome.notes)
    except _Failed as failed:
        apply_fallback(ctx, checkpoint, Loss(failed.code, item.index, failed.message, failed.suggestion))
        return FALLBACK, ctx.losses
    except (McpServerExited, McpTimeout):
        raise
    except Exception as err:
        # A mapper or check that breaks on unexpected data: this feature falls back, the conversion goes on.
        message = f"the converter failed on this feature: {type(err).__name__}: {err}"
        apply_fallback(ctx, checkpoint, Loss(FEATURE_NOT_SUPPORTED, item.index, message, None))
        return FALLBACK, ctx.losses
    session.forget(checkpoint)
    return CONVERTED, ctx.losses


def _suggestion(steps) -> Optional[str]:
    """The SolidCraft commands that the mapper tried: the nearest commands to build the feature by hand."""
    commands = sorted({s["command"] for s in steps})
    return ", ".join(commands) if commands else None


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
    subset = [dict(b, edges=b["edges"] - _seams(ctx.session, b)) for b in measured]
    outcome = check_result({"bodies": subset}, expected, mapped)
    if not outcome.ok:
        outcome = _check_shape(ctx, subset, expected, mapped, outcome)
    if outcome.ok:
        fusion = {b["token"]: b for b in expected["bodies"]}
        for token, sc_name in outcome.pairs.items():
            if not ctx.bodies.has(token) or ctx.bodies.sc_name(token) != sc_name:
                ctx.bodies.assign(token, sc_name, fusion[token]["name"], fusion[token].get("component"))
        for token, sc_name in ctx.bodies.items():
            if sc_name not in names:
                ctx.bodies.drop(token)
    return outcome


def _check_shape(ctx: FeatureContext, subset: List[dict], expected: dict, hints: Dict[str, str],
                 counted: CheckOutcome) -> CheckOutcome:
    """The check again for a feature that failed on the face or edge counts alone: the bodies must agree in volume,
    area and bounding box, and each SolidCraft body must lie within TOLERANCE_MM of Fusion's body from
    results/<index>.step. The count differences go into `notes`. Any other outcome is `counted` with the reasons
    that the shape compare adds. A SolidCraft error in the compare is one of those reasons."""
    geometry = check_result({"bodies": subset}, expected, hints, counts=False)
    data = ctx.bundle.result_step(ctx.index)
    if not geometry.ok or data is None:
        return counted
    bodies = expected["bodies"]
    session = ctx.session
    session.checkpoint(SHAPE_CHECKPOINT)
    try:
        reasons = _shape_reasons(session, data, bodies, geometry.pairs)
    except (McpServerExited, McpTimeout):
        raise  # the server cannot restore after it stopped or hung
    except McpError as err:
        session.restore(SHAPE_CHECKPOINT)
        return CheckOutcome(False, counted.reasons + [f"the shape compare with Fusion's bodies could not run: {err}"])
    except BaseException:
        session.restore(SHAPE_CHECKPOINT)
        raise
    session.restore(SHAPE_CHECKPOINT)
    if reasons is None:
        return counted
    if reasons:
        return CheckOutcome(False, counted.reasons + reasons)
    measured = {b["name"]: sc_body(b) for b in subset}
    notes = [f"{partner}: {note}" for token, partner in geometry.pairs.items()
             for note in count_differences(measured[partner], fusion_body(next(b for b in bodies if b["token"] == token)))]
    return CheckOutcome(True, [], geometry.pairs, notes)


def _shape_reasons(session, data: bytes, bodies: List[dict], pairs: Dict[str, str]) -> Optional[List[str]]:
    """Import Fusion's bodies from `data` and compare each SolidCraft partner with its Fusion body. Returns the shape
    differences, or None when the import did not give one new body for each Fusion body."""
    taken = set(session.body_names())
    created = session.insert_step(data, sc_component(session, bodies[0].get("component")))
    if len(created) != len(bodies) or taken & set(created):
        return None
    found = {b["token"]: name for b, name in zip(bodies, created)}
    reasons = []
    for token, partner in pairs.items():
        try:
            largest = deviation(session, partner, found[token]).max_mm
        except Undecided as err:
            reasons.append(f"{partner}: SolidCraft could not compare the shape with Fusion's body ({err})")
            continue
        if largest > TOLERANCE_MM:
            reasons.append(f"{partner}: shape differs from Fusion's body: the surfaces deviate by up to "
                           f"{largest:.4g} mm (limit {TOLERANCE_MM:g} mm)")
    return reasons


def _seams(session, body: dict) -> int:
    """SolidCraft's seam edges of the body. Only a closed curved face has one, so a body of planes needs no topology."""
    types = body.get("face_types")
    if isinstance(types, dict) and set(types) <= {"plane"}:
        return 0
    return sum(1 for e in session.topology(body["name"]).get("edges", []) if is_seam(e))


def _hidden_names(state: _State, session) -> List[str]:
    """The SolidCraft bodies that stand for a body that Fusion hides."""
    present = set(session.body_names())
    tokens = state.bundle.hidden_body_tokens()
    return sorted({state.bodies.sc_name(t) for t in tokens if state.bodies.has(t)} & present)


def _hide_in_design(session, names: List[str], check: dict) -> None:
    """Hide the bodies in SolidCraft, as in Fusion, and name them in the notes of the final check."""
    notes = check.setdefault("notes", [])
    notes.append("hidden in Fusion, not in export.step: " + ", ".join(names))
    try:
        session.hide_bodies(names)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        notes.append(f"SolidCraft could not hide these bodies: {', '.join(names)} ({err})")


FATAL_ERRORS = (McpServerExited, McpTimeout, ParityStopped)


def _final_compare(bundle, session, hidden=()) -> dict:
    """Compare the bodies of the design with the bodies of export.step: pair them by volume, area and bounding box, then
    prove the shape of each pair with the surface deviation (see parity.py). The bodies in `hidden` are not in
    export.step, so the compare leaves them out. A SolidCraft error or bad measure data that stops only the compare
    gives a failed compare, so the finished design is kept; the errors in FATAL_ERRORS go on."""
    try:
        return _compare_in_checkpoint(bundle, session, hidden)
    except FATAL_ERRORS:
        raise
    except McpError as err:
        return {"ok": False, "reasons": [f"the final compare could not run: {err}"]}
    except (ValueError, KeyError, TypeError) as err:
        return {"ok": False, "reasons": [f"the final compare could not run: {type(err).__name__}: {err}"]}


def _compare_in_checkpoint(bundle, session, hidden) -> dict:
    current = [b for b in session.measure()["bodies"] if b["name"] not in hidden]
    session.checkpoint("final-compare")
    try:
        outcome = _compare_with_export(bundle, session, current)
    except BaseException as first:
        try:
            session.restore("final-compare")
        except Exception as err:
            if isinstance(first, FATAL_ERRORS) or not isinstance(first, Exception):
                raise first  # the first error says more than a failed restore after it
            raise ParityStopped(f"the design may hold the bodies of export.step: {first}; "
                                f"the checkpoint could not be restored: {err}") from first
        raise
    try:
        session.restore("final-compare")
    except FATAL_ERRORS:
        raise
    except McpError as err:
        raise ParityStopped(f"the design may hold the bodies of export.step: the checkpoint could not be restored: {err}") from err
    return outcome


_STEP_BODY = re.compile(rb"(?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\s*\(\s*'((?:[^']|'')*)'")


def _step_body_names(data: bytes) -> List[str]:
    return [m.group(1).replace(b"''", b"'").decode("latin-1") for m in _STEP_BODY.finditer(data)]


def _count_reason(current: List[dict], data: bytes, imported: int) -> str:
    """The body count difference, with the names that only one side has when export.step names its bodies."""
    reason = f"body count {len(current)} in SolidCraft, {imported} in export.step"
    step_names = _step_body_names(data)
    if len(step_names) != imported:
        return reason
    ours = Counter(b["name"] for b in current)
    theirs = Counter(step_names)
    for side, names in (("SolidCraft", ours - theirs), ("export.step", theirs - ours)):
        if names:
            reason += f"; only in {side}: " + ", ".join(sorted(names.elements()))
    return reason


def _compare_with_export(bundle, session, current: List[dict]) -> dict:
    data = bundle.export_step()
    taken = set(session.body_names())
    try:
        created = session.insert_step(data)
    except (McpServerExited, McpTimeout):
        raise
    except McpError as err:
        return {"ok": False, "reasons": [f"export.step could not be imported: {err}"]}
    if taken & set(created):
        return {"ok": False, "reasons": [f"export.step bodies took names already in use: "
                                         f"{', '.join(sorted(taken & set(created)))}"]}
    if len(created) != len(current):
        return {"ok": False, "reasons": [_count_reason(current, data, len(created))]}
    imported = session.measure(created)["bodies"]
    return final_check(session, [sc_body(b) for b in current], [sc_body(b) for b in imported])
