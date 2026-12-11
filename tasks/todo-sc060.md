# SolidCraft 0.60.1 converter changes: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move police "Body" fallbacks to converted items with the commands of SolidCraft 0.60.1, and prove all 43 bodies
equal in the final compare.

**Architecture:** A new shape compare uses `inspect.compare` (surface deviation, no boolean) in the per-feature check and
in the final compare. The sketch mapper draws elliptical arcs as exact rational quadratic splines and fixes three
mapping bugs. The Split Body mapper splits by any sketch curve through the sketch feature id.

**Tech stack:** Python 3, pytest, SolidCraft 0.60.1 headless CLI (`solidcraft-cli`).

**Spec:** `docs/specs/2026-12-09-fusion-bundle-design.md` (sections Check, Final compare, Sketches, Constraints).

**Evidence:** `.superpowers/sdd/todo/sc059-report.md` (probe of 0.60.1, with the item numbers) and the probe scripts in
`C:\source\personal\fusion2solidcraft-acceptance\probe059\`.

**Branch:** `feature/sc060` from `feature/v1`, worktree `C:\source\personal\fusion2solidcraft-wt\sc060`. Each task works
in its own worktree under `C:\source\personal\fusion2solidcraft-wt\` on a branch `sc060/<task>`, and the controller
merges it into `feature/sc060`.

## Global constraints

- SolidCraft 0.60.1 is the floor. The converter refuses an older `solidcraft-cli --version` with a clear message.
- Shape tolerance: 0.01 mm maximum surface deviation, both ways. The volume, area and bounding box limits stay as they
  are in `check.py` (volume relative 1e-4, area relative 1e-3, bounding box 0.01 mm).
- Face and edge counts never fail a check. They are report notes only.
- Subagents use only the headless CLI or `SolidCraftSession`. They never use the SolidCraft MCP tools or the Fusion
  MCP tools, because those connect to the user's running apps.
- Never open, save or change a Fusion design.
- Docs: lines under 140 characters, plain technical English, no history narrative. Do not edit `docs/prompts/` or
  `docs/reports/`.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Tests: `python -m pytest -q` from the worktree root, run in PowerShell. Tests that need SolidCraft ("Live" below) carry
  `@pytest.mark.solidcraft`.

## Review focus

1. Two bodies that pair by volume, area and bounding box but have a different shape (a mirrored notch). The compare must
   fail them. Test: `test_shape_compare_fails_mirrored_notch` (Task 1, live).
2. The per-feature compare imports Fusion's result bodies. After the compare the design must hold the same bodies as
   before. Test: `test_feature_compare_leaves_no_bodies` (Task 1).
3. An elliptical arc whose angles pass 2 pi (start 5.96 rad, end 7.42 rad, as in sketch 37 curve c9). The spline must
   start and end at the recorded `start` and `end` points within 1e-6 mm. Test: `test_elliptical_arc_wraps_two_pi`
   (Task 2).
4. A full ellipse (sweep 2 pi) gives a closed spline. Test: `test_full_ellipse_is_closed` (Task 2).
5. Two Fusion sketches with the same name, where the new name could hit a third sketch's name. Every SolidCraft sketch
   name must be unique, and later features still find their sketch. Test: `test_duplicate_sketch_names_stay_unique`
   (Task 3).

## Status

| Task | Model | Depends on | Status |
| --- | --- | --- | --- |
| 1. Shape compare with `inspect.compare` | sonnet | none | Completed |
| 2. Elliptical arcs | sonnet | none | Completed |
| 3. Sketch mapping bugs | sonnet | Task 2 (same file `sketches.py`) | Completed |
| 3b. Fallback import names | sonnet | Task 3 (it stopped the police run at item 153) | Completed |
| 4. Split Body by a sketch curve | sonnet | Task 1 (`convert.py`), Task 3 (`sketches.py`) | Completed |
| 5. Acceptance on 0.60.1 and docs | sonnet | Tasks 1 to 4 | Completed |
| Final review fix wave | sonnet | Tasks 1 to 5 | Completed |

Tasks 1 and 2 run in parallel: their files do not overlap.

Out of scope, with the reason:
- Sketch text: 1 item, and it needs the Fusion font on the machine.
- Rational degree 5 splines: SolidCraft 0.60.1 allows weights only at degree 2.
- The 37 kernel refusals and the 30 unresolved picks: no 0.60.1 command changes them.

---

### Task 1: Shape compare with `inspect.compare`

**Files:**
- Create: `converter/fusion2solidcraft/shape.py`
- Modify: `converter/fusion2solidcraft/session.py` (version floor, `compare`), `parity.py`, `convert.py` (`_check`)
- Modify: `docs/specs/2026-12-09-fusion-bundle-design.md` (Check, Final compare, Constraints)
- Test: `tests/converter/test_shape.py`, `tests/converter/test_parity.py`, `tests/converter/test_convert.py`

**Interfaces:**
- Produces: `SolidCraftSession.compare(a: str, b: str, tolerance_mm: float) -> dict`, the raw `inspect.compare` reply.
- Produces: `shape.Deviation(max_mm: float, identical: bool)` and `shape.deviation(session, a, b) -> Deviation`. Raises
  `shape.Undecided` when the reply has no number.
- Produces: `shape.TOLERANCE_MM = 0.01`.
- `parity.final_check(session, ours, theirs)` keeps its signature and reply shape. `judge` uses `deviation`. The cut in
  a checkpoint (`only_in`, `_measure_cut`, `_thickness`, `ParityStopped` for the cut) goes away. Pair fields:
  `max_deviation_mm` is set, `only_in_solidcraft_mm3` and `only_in_fusion_mm3` are removed.

- [ ] **Step 1:** Call `inspect.compare` once on two boxes with `solidcraft-cli run` and record the reply. Pin the field
  names (`max_mm`, `identical`) in a fixture `tests/converter/fixtures/inspect_compare_reply.json`.
- [ ] **Step 2:** Write the failing tests:
  - `test_deviation_reads_reply`: fixture reply gives `Deviation(max_mm=..., identical=...)`.
  - `test_deviation_undecided_without_number`: a reply without `max_mm` raises `Undecided`.
  - `test_judge_passes_within_tolerance` and `test_judge_fails_over_tolerance`, with a fake session.
  - `test_session_refuses_old_version`: version text `solidcraft-cli 0.59.0` raises an error that names 0.60.1.
  - `test_feature_check_counts_only_uses_compare`: a fake check with count reasons only, and a deviation of 0.001 mm,
    converts the item and keeps the count text as a note.
  - `test_feature_compare_leaves_no_bodies`: the body names after `_check` equal the names before.
  - Live: `test_shape_compare_fails_mirrored_notch` and `test_shape_compare_passes_same_box`.
- [ ] **Step 3:** Run them and see them fail.
- [ ] **Step 4:** Implement. In `_check`: when the only reasons are face or edge counts, import `results/<index>.step`
  inside a checkpoint at the same placement as the fallback uses, run `deviation` on each pair, and restore. Pass when
  every pair has `max_mm <= TOLERANCE_MM`. Record the count differences as notes.
- [ ] **Step 5:** Run the full suite. Expected: all pass.
- [ ] **Step 6:** Update the spec sections Check and Final compare (the rule above) and Constraints (the version floor).
- [ ] **Step 7:** Commit.

**Prompt (model: sonnet):**

> You work on fusion2solidcraft, a converter that rebuilds Fusion designs in SolidCraft. Repo worktree:
> `C:\source\personal\fusion2solidcraft-wt\sc060-shape`, branch `sc060/shape`, made from `feature/sc060`.
> Read `tasks/todo-sc060.md` in full first: do Task 1 and obey the Global constraints. Read the spec sections Check and
> Final compare, and `.superpowers/sdd/todo/sc059-report.md` rows 3, 4 and 9. Follow TDD. Use only the headless CLI or
> `SolidCraftSession`, never MCP tools. Do not dispatch subagents. Write your report to
> `.superpowers/sdd/sc060/task-1-report.md` and reply with status, commits and a one-line test summary.

### Task 2: Elliptical arcs

**Files:**
- Modify: `converter/fusion2solidcraft/sketches.py` (`_curve_kind`, `_draw`)
- Modify: `docs/specs/2026-12-09-fusion-bundle-design.md` (Sketches)
- Test: `tests/converter/test_sketches.py`

**Interfaces:**
- Consumes: the bundle record `SketchEllipticalArc` with `geometry` {`center`, `normal`, `major_axis`, `major_radius`,
  `minor_radius`, `start_angle`, `end_angle`, `start`, `end`} in cm, as in `designs/root/sketches/37.json`.
- Produces: one `sketch.spline.control_knots` step per arc: degree 2, weights, and one curve id per Fusion curve, so
  the constraints keep their references.

- [ ] **Step 1:** Write the failing tests:
  - `test_elliptical_arc_is_rational_quadratic`: a 90 degree arc gives degree 2, 3 control points, weights
    `[1, cos(pi/4), 1]`.
  - `test_elliptical_arc_spans_at_most_90_degrees`: a 200 degree arc gives 3 spans with double inner knots.
  - `test_elliptical_arc_wraps_two_pi` (Review focus 3) and `test_full_ellipse_is_closed` (Review focus 4).
  - Live: sketch 37 of the police bundle builds with no `not-supported` loss for its 38 elliptical arcs.
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement. Map the arc to the unit circle with the major and minor axes, split the sweep into spans
  of at most 90 degrees, and give each span the circle's quadratic control points and the middle weight
  `cos(span / 2)`. Then scale the points by the radii and place them in the sketch frame with the existing `_xy`.
- [ ] **Step 4:** Run the full suite. Expected: all pass.
- [ ] **Step 5:** Add one line for elliptical arcs to the spec section Sketches.
- [ ] **Step 6:** Commit.

**Prompt (model: sonnet):**

> You work on fusion2solidcraft, a converter that rebuilds Fusion designs in SolidCraft. Repo worktree:
> `C:\source\personal\fusion2solidcraft-wt\sc060-ellipse`, branch `sc060/ellipse`, made from `feature/sc060`.
> Read `tasks/todo-sc060.md` in full first: do Task 2 and obey the Global constraints. Read the spec section Sketches,
> the "elliptical arcs" row of `.superpowers/sdd/todo/sc059-report.md`, and probe `p7b.json` in
> `C:\source\personal\fusion2solidcraft-acceptance\probe059\`. The bundle is
> `C:\source\personal\fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle` (read only). Follow TDD. Use only
> the headless CLI or `SolidCraftSession`, never MCP tools. Do not dispatch subagents. Write your report to
> `.superpowers/sdd/sc060/task-2-report.md` and reply with status, commits and a one-line test summary.

### Task 3: Sketch mapping bugs

Blocked by Task 2: both edit `sketches.py`. Start from `feature/sc060` after Task 2 is merged.

**Files:**
- Modify: `converter/fusion2solidcraft/sketches.py`, `converter/fusion2solidcraft/convert.py` (`_sketch`, only if the
  sketch name map lives there)
- Test: `tests/converter/test_sketches.py`, `tests/converter/test_convert.py`

**The three causes** (item numbers from the probe report):
1. A Fusion Offset constraint becomes `sketch.dimension` with an empty `entities` list: items 28, 29, 32, 35, 78, 80,
   81, 83, 110, 146 and 147. Find the root cause first (superpowers:systematic-debugging). Then map the offset with
   `sketch.offset`, or drop only that constraint with a `constraint-dropped` loss. Never send an empty `entities` list.
2. Two Fusion sketches have the same name, and `sketch.create` refuses the second: item 87. Give the second sketch a
   unique name (`<name> (2)`, then `(3)`, and so on, skipping names that any sketch of the bundle uses). Record a
   rename note in the report. Features that use the sketch must find it under the new name.
3. `sketch.project` needs `body` when the edge lies on two bodies: item 167. Pass `body` from `projected_from.body`
   through the body map.

- [ ] **Step 1:** Write one failing test per cause, plus `test_duplicate_sketch_names_stay_unique` (Review focus 5).
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement the three fixes.
- [ ] **Step 4:** Run the full suite. Expected: all pass.
- [ ] **Step 5:** Commit.

**Prompt (model: sonnet):**

> You work on fusion2solidcraft, a converter that rebuilds Fusion designs in SolidCraft. Repo worktree:
> `C:\source\personal\fusion2solidcraft-wt\sc060-sketchbugs`, branch `sc060/sketchbugs`, made from `feature/sc060`
> after Task 2 is merged. Read `tasks/todo-sc060.md` in full first: do Task 3 and obey the Global constraints. Read the
> section "Converter-side causes" of `.superpowers/sdd/todo/sc059-report.md`, and the losses of the listed items in
> `C:\source\personal\fusion2solidcraft-acceptance\rerun7-sc0601-timed\police-body.report.json`. Use
> superpowers:systematic-debugging for cause 1 before you change code. Follow TDD. Use only the headless CLI or
> `SolidCraftSession`, never MCP tools. Do not dispatch subagents. Write your report to
> `.superpowers/sdd/sc060/task-3-report.md` and reply with status, commits and a one-line test summary.

### Task 4: Split Body by a sketch curve

Blocked by Task 1 (`convert.py`) and Task 3 (`sketches.py`). Start from `feature/sc060` after both are merged.

**Files:**
- Modify: `converter/fusion2solidcraft/sketches.py` (return the Fusion curve id to SolidCraft curve id map),
  `convert.py` (keep, per sketch timeline index, the sketch feature id from the `sketch.create` reply and the curve
  map), `context.py` (expose them to mappers), `mappers/body_ops.py` (`map_split_body`)
- Test: `tests/converter/test_body_ops.py`, `tests/converter/test_sketches.py`

**Interfaces:**
- Produces: `FeatureContext.sketch_ref(sketch_index: int, curve_id: str) -> Optional[Tuple[int, str]]`, the SolidCraft
  sketch feature id (an integer) and curve id (`a1`, `c1`, `s1`, ...), or None when the sketch did not build.
- `map_split_body` sends `solid.split_body {sketch: <feature id>, line: <curve id>}` for any sketch curve tool. A curve
  of a sketch that did not build raises `NotMapped`.

- [ ] **Step 1:** Write the failing tests:
  - `test_sketch_steps_return_curve_map`: Fusion ids map to SolidCraft ids in creation order.
  - `test_split_by_arc_uses_sketch_feature_id`: the step holds the integer feature id, not the sketch name.
  - `test_split_by_curve_of_unbuilt_sketch_not_mapped`.
  - Live: a box split by an arc gives two bodies (as probe `p6.json`).
- [ ] **Step 2:** Run them and see them fail.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the full suite. Expected: all pass.
- [ ] **Step 5:** Commit.

**Prompt (model: sonnet):**

> You work on fusion2solidcraft, a converter that rebuilds Fusion designs in SolidCraft. Repo worktree:
> `C:\source\personal\fusion2solidcraft-wt\sc060-split`, branch `sc060/split`, made from `feature/sc060` after Tasks 1
> and 3 are merged. Read `tasks/todo-sc060.md` in full first: do Task 4 and obey the Global constraints. Read row 6 of
> `.superpowers/sdd/todo/sc059-report.md` and probe `p6.json` in
> `C:\source\personal\fusion2solidcraft-acceptance\probe059\`. Follow TDD. Use only the headless CLI or
> `SolidCraftSession`, never MCP tools. Do not dispatch subagents. Write your report to
> `.superpowers/sdd/sc060/task-4-report.md` and reply with status, commits and a one-line test summary.

### Task 5: Acceptance on 0.60.1 and docs

Blocked by Tasks 1 to 4: it measures their combined result.

**Files:**
- Modify: `docs/acceptance-v1.md` (result table, losses, fallback reasons, run times, SolidCraft version), `README.md`
  (SolidCraft 0.60.1 or later)
- Output, never committed: `C:\source\personal\fusion2solidcraft-acceptance\rerun8-sc060\`

- [ ] **Step 1:** Convert the kept bundle `rerun2\police-body.fusion-bundle` on 0.60.1, alone on the machine, with the
  timestamped log as in `rerun7-sc0601-timed`.
- [ ] **Step 2:** Compare item by item with `rerun7-sc0601-timed\police-body.report.json`: list each item that moved and
  each item that got worse. An item that got worse is a finding for the controller, not something to fix here.
- [ ] **Step 3:** Update `docs/acceptance-v1.md` and `README.md` with the measured numbers only.
- [ ] **Step 4:** Commit.

Done when: the final compare passes 43 of 43, no item got worse, and the doc numbers trace to the rerun8 report.

**Prompt (model: sonnet):**

> You work on fusion2solidcraft, a converter that rebuilds Fusion designs in SolidCraft. Repo worktree:
> `C:\source\personal\fusion2solidcraft-wt\sc060`, branch `feature/sc060`, after Tasks 1 to 4 are merged. Read
> `tasks/todo-sc060.md` in full first: do Task 5 and obey the Global constraints. Run the conversion in the background
> and nothing else that uses SolidCraft at the same time. Do not open Fusion. Do not dispatch subagents. Write your
> report to `.superpowers/sdd/sc060/task-5-report.md` and reply with status, commits, the before and after counts, and
> the final compare result.

## Expected result

The probe estimates 47 to 55 of the 126 fallbacks can move. This is an upper bound: one item can have two causes, and a
moved item can hit a kernel refusal further down the timeline. Task 5 measures the real number.

## Review

(Filled in when the work is done.)
