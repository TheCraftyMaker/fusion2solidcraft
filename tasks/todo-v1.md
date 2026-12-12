# fusion2solidcraft version 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Fusion add-in exports a design to a `fusion-bundle/1` file, and a Python converter builds it in SolidCraft
with editable history, a check per feature and a fallback per feature.

**Architecture:** The add-in (Python inside Fusion) reads the timeline, sketches, parameters, picks and the bodies after
each feature, and writes a ZIP bundle. The converter (Python 3.9, standard library only) reads the bundle, starts
`solidcraft-cli mcp --headless`, and for each timeline item runs one `batch`, checks the result against the bundle, and
on failure restores the checkpoint and imports Fusion's bodies for that item.

**Tech Stack:** Python 3.9 (standard library at run time, pytest for tests), Fusion API (`adsk.core`, `adsk.fusion`),
SolidCraft 0.58 MCP server over stdio JSON-RPC.

**Spec:** `docs/specs/2026-12-09-fusion-bundle-design.md`. Task 0 copies the spec, this plan and the research report
into the repository. From Task 1 on, the repository copy of `tasks/todo.md` is the one that tracks status.
Executors read the spec and this plan in full.

## Global Constraints

- Repository: `C:\source\personal\fusion2solidcraft`, MIT license, feature branch `feature/v1`, one git worktree per
  task under `C:\source\personal\fusion2solidcraft-wt\<task>` on branch `v1/<task>`.
- Run-time code uses only the Python standard library. The add-in runs in Fusion's own Python.
- Bundle format name `fusion-bundle/1`. Extensions `.fusion-bundle` and `.fusionbundle`.
- Bundle units are Fusion API units (centimeters, radians). The converter writes millimeters and degrees.
- Bundle limits: a member over 32 MiB, more than 256 MiB expanded or more than 4,096 members is refused.
- Check tolerances: volume relative 1e-4, area relative 1e-3, bounding box 0.01 mm, same body count, same face and
  edge count per body.
- Loss codes, exactly: `fusion/feature.not-supported`, `fusion/feature.geometry-differs`, `fusion/selection.unresolved`,
  `fusion/sketch.constraint-dropped`, `fusion/derive.base-body`, `fusion/bundle.incomplete`, `fusion/bundle.unhealthy`.
- Never save a Fusion design. Put the timeline marker back after each rollback. Close designs without saving.
- No data leaves the machine. No issue, pull request or push to a remote without the user's approval.
- Comments: few, and only to say what the code does or why. Docs and comments go through the humanizer and ste skills.
  No line over 140 characters in docs.
- SolidCraft: before the first SolidCraft command, run `solidcraft-cli skill solidcraft-modeling` and read its
  `SKILL.md` and `reference.md` in full.
- Tests: `python -m pytest` from the worktree root. `pyproject.toml` sets the pytest `pythonpath` to `converter` and
  `addin/FusionBundleExport`, so tests import the worktree's own code. Never run `pip install -e .`.
  Tests that need Fusion or SolidCraft carry the markers `fusion` or
  `solidcraft` and are skipped when the tool is not available.

## Review Focus

1. **The export fails or the user stops it after a rollback.** The user expects the timeline marker back at its first
   position and the design not saved. Test: `test_rollback_guard_restores_marker_on_exception` (Task 4).
2. **Two bodies with the same name** (Fusion allows `Body1` in two components). The user expects both to convert, each
   with its own SolidCraft body. Test: `test_body_map_unique_names_for_same_fusion_name` (Task 7).
3. **Parameter expressions that use other parameters and units** (`-detail_depth`, `body_wall_thickness * 2`,
   `10 mm + 0.5 in`, a unitless count). The user expects the same value in SolidCraft and a live link.
   Test: `test_expression_conversion_table` (Task 6).
4. **The SolidCraft server stops or hangs during a conversion.** The user expects an error that names the timeline
   item, a nonzero exit code and no file at the output path. Test: `test_server_exit_mid_conversion` (Task 7).
5. **A pick point snaps to the wrong face or edge** (a point near a boundary). The user expects a
   `fusion/selection.unresolved` loss and the fallback, not a wrong feature. Test: `test_face_pick_type_mismatch`
   (Task 7).

## Task overview and status

| Task | Model | Depends on | Status |
|---|---|---|---|
| 0 Repository and scaffold | sonnet | design approval | Completed |
| 1 Fusion spike (gate) | sonnet | 0, user OK given | Completed |
| 2 Bundle schema, writer and reader | sonnet | 1 | Completed |
| 3 Add-in: health, timeline, sketches, parameters, components, UI | sonnet | 2 | Completed |
| 4 Add-in: rollback, picks, results, derived | sonnet | 2, 3 | Completed |
| 5 Converter: MCP client and SolidCraft session | sonnet | 0 | Completed |
| 6 Converter: units, parameters, sketches | sonnet | 2, 5 | Completed |
| 7 Converter: loop, picks, check, fallback, report, CLI, extrude | opus | 6 | Completed |
| 8 Test fixtures from scripts | sonnet | 3, 4 | Completed |
| 9 Converter: body operations | sonnet | 7, 8 | Completed |
| 10 Converter: face operations | sonnet | 7, 8 | Completed |
| 11 Converter: Emboss, Derive, components, plane | sonnet | 7, 8 | Completed |
| 12 Acceptance on the police station "Body" | sonnet | 9, 10, 11, linked-feature fix | Completed |

**Parallel groups and gates:**

- After Task 0: Task 1 and Task 5 run in parallel. Task 5 needs no Fusion data.
- Task 1 is a gate. If the rollback and capture of all 96 picked items takes more than 30 minutes, or entity tokens
  change when the marker moves, stop and re-plan with the user. The bundle layout depends on these numbers.
- After Task 2: Task 3 and Task 6 run in parallel (Task 6 also needs Task 5). They touch separate folders.
  Task 4 runs after Task 3, because it fills in Task 3's `lib/hooks.py` and uses its fake Fusion objects.
- Task 7 blocks Tasks 9 to 11, because they plug mappers into its loop and use its pick and check functions.
- After Task 7 and Task 8: Tasks 9, 10 and 11 run in parallel. Each owns its own mapper file and test file.
- Task 12 needs no repair: Extrude42 is a linked feature, and the add-in reads it through Extrude16 in Window.
- Each task ends with a review by a fresh reviewer subagent, given the spec, this plan and the task's diff.

## File structure

```text
LICENSE                                   MIT
README.md                                 install, export, convert
pyproject.toml                            package fusion2solidcraft, console script, pytest markers
docs/specs/2026-12-09-fusion-bundle-design.md
docs/spike.md                             Task 1 results
addin/FusionBundleExport/
  FusionBundleExport.py, FusionBundleExport.manifest   entry point (run, stop)
  lib/ui.py                               command, file dialog, progress, stop
  lib/health.py                           broken items and the message to the user
  lib/zipwriter.py                        BundleWriter
  lib/export_timeline.py, export_sketches.py, export_params.py, export_components.py
  lib/rollback.py                         RollbackGuard
  lib/export_features.py, export_picks.py, export_results.py, export_derived.py
converter/fusion2solidcraft/
  bundle.py                               load_bundle, Bundle, BundleRefused
  schema/*.schema.json                    one JSON schema per bundle member (package data)
  mcp_client.py, session.py               MCP stdio client, SolidCraftSession
  units.py, params.py, sketches.py
  convert.py, context.py, picks.py, check.py, fallback.py, report.py, cli.py
  mappers/extrude.py, body_ops.py, face_ops.py, emboss.py, derive.py, plane.py, components.py
tests/addin/, tests/converter/            pytest
tests/fakes/                              fake Fusion objects, fake MCP server
tests/fixtures/scripts/                   Fusion scripts that build the test designs
tests/fixtures/bundles/                   exported test bundles
tests/golden/broken_message.txt           the text both tools show for a broken item
spike/                                    Task 1 scripts
```

---

### Task 0: Repository and scaffold

**Files:**
- Create: `LICENSE`, `README.md`, `pyproject.toml`, `.gitignore`, `docs/specs/2026-12-09-fusion-bundle-design.md`,
  `docs/research/2026-12-09-fusion-to-solidcraft-options.md`, `tasks/todo.md`, `tasks/lessons.md`,
  `converter/fusion2solidcraft/__init__.py`, `tests/conftest.py`, `tests/test_smoke.py`

**Interfaces:**
- Produces: pytest markers `fusion` and `solidcraft`. Fixtures `solidcraft_cli` (path or skip) and `fusion_available`
  (skip unless the env var `F2S_FUSION=1`). Console script `fusion2solidcraft = fusion2solidcraft.cli:main`.

- [ ] **Step 1:** `git init` in `C:\source\personal\fusion2solidcraft`, commit the license and an empty README on
  `main`, then create branch `feature/v1`.
- [ ] **Step 2:** Write `tests/test_smoke.py::test_package_imports` (`import fusion2solidcraft`, version string is
  `"0.1.0"`).
- [ ] **Step 3:** Run `python -m pytest tests/test_smoke.py -v`. Expected: FAIL (no package).
- [ ] **Step 4:** Add `pyproject.toml` (setuptools, `package-dir = {"" = "converter"}`, `requires-python = ">=3.9"`),
  `__init__.py` with `__version__ = "0.1.0"`, `conftest.py` with the markers and fixtures above. Copy the spec in.
- [ ] **Step 5:** Run `python -m pip install -e . pytest` then `python -m pytest -v`. Expected: 1 passed.
- [ ] **Step 6:** Commit `chore: scaffold repository`.

**Model:** sonnet

**Prompt:**

```text
Create the repository for fusion2solidcraft. The source folder is
C:\Users\chris\AppData\Roaming\Claude\scratch-workspaces\d8b9d389-5e20-45f6-992b-e14f29d4ab56\
e11fa0c9-1c57-409a-90a9-7d6b00142e28\scratch-2026-12-08-70b165
(one path, written on two lines; call it SRC). Read in full: SRC\docs\specs\2026-12-09-fusion-bundle-design.md, and
Task 0 plus "Global Constraints" in SRC\tasks\todo.md.
Do Task 0 exactly. Copy SRC\tasks\todo.md and SRC\tasks\lessons.md to tasks\ and
SRC\docs\reports\2026-12-09-fusion-to-solidcraft-options.md to docs\research\ in the repository.
The repository is C:\source\personal\fusion2solidcraft (it does not exist yet). MIT license with
the copyright holder the user's git user.name. Work on branch feature/v1. Do not add a remote and do not push.
Report: the commit ids and the pytest output.
```

---

### Task 1: Fusion spike (gate)

**Files:**
- Create: `spike/rollback_cost.py`, `spike/token_stability.py`, `spike/result_step_cost.py`, `docs/spike.md`

**Interfaces:**
- Produces: `docs/spike.md` with these numbers, which Task 2 and Task 4 use: rollback time per feature type (median,
  maximum, total for the 96 items), capture time per state, whether `BRepBody.entityToken`, `BRepFace.entityToken` and
  `BRepEdge.entityToken` stay the same for one entity at two marker positions, STEP export time and size for the
  bodies after one feature, whether the 15 unread extrude profiles read after a rollback, whether the "Body" design
  has bodies in sub-components, and Fusion's peak private memory.

- [ ] **Step 1:** Write the three scripts as Fusion scripts run through the Fusion MCP server. Each one records the
  marker position at the start and puts it back in a `finally` block. None saves.
- [ ] **Step 2:** Open the police station "Body" design. Run `rollback_cost.py` over each item of type Split Body,
  Remove, Combine, Fillet, Shell, Delete Face, Move, Offset Faces and over the 15 extrudes.
- [ ] **Step 3:** Run `token_stability.py` on 10 bodies, 10 faces and 10 edges at the end and at 3 earlier positions.
- [ ] **Step 4:** Run `result_step_cost.py` on 10 body-changing features of different types.
- [ ] **Step 5:** Check `design.isModified` and the marker position. Close the design without saving.
- [ ] **Step 6:** Write `docs/spike.md` with a table per measurement and a verdict on the gate in "Parallel groups and
  gates". Commit `docs: add Fusion spike results`.

**Model:** sonnet

**Prompt:**

```text
Run the Fusion spike, Task 1 of C:\source\personal\fusion2solidcraft\tasks\todo.md.
Read in full first: that task, "Global Constraints", the spec
C:\source\personal\fusion2solidcraft\docs\specs\2026-12-09-fusion-bundle-design.md (sections "Constraints",
"Selections", "Check", "Fallback"), and docs\research\2026-12-09-fusion-to-solidcraft-options.md (M4, M5).
Use the Fusion MCP tools (fusion_mcp_execute). The user allowed you to move the timeline marker. You must NEVER save a
design. Put the marker back in a finally block and close the design without saving. Write files only in your
worktree. Report: the gate verdict first, then the numbers.
```

---

### Task 2: Bundle schema, writer and reader

**Files:**
- Create: `converter/fusion2solidcraft/schema/manifest.schema.json`,
  `timeline`, `feature`, `sketch`, `parameters`, `components`, `result` schemas,
  `addin/FusionBundleExport/lib/zipwriter.py`, `addin/FusionBundleExport/lib/health.py`,
  `converter/fusion2solidcraft/bundle.py`, `tests/golden/broken_message.txt`,
  `tests/addin/test_zipwriter.py`, `tests/addin/test_health.py`, `tests/converter/test_bundle.py`

**Interfaces:**
- Consumes: `docs/spike.md` (Task 1).
- Produces (add-in): `BundleWriter(path: str)` with `add_json(member: str, obj) -> None`,
  `add_bytes(member: str, data: bytes) -> None`, `finish(complete: bool, manifest_fields: dict) -> str` (returns the
  final path). `BrokenItem(index: int, name: str, health: str, message: str)`.
  `broken_items(items: list[dict]) -> list[BrokenItem]`, `broken_message(items: list[BrokenItem]) -> str`.
- Produces (converter): `load_bundle(path: str) -> Bundle`. `BundleRefused(Exception)` with `code: str`,
  `message: str`, `items: list[BrokenItem]`. `Bundle` with `manifest: dict`, `design_id: str`,
  `timeline: list[TimelineItem]`, `feature(index: int) -> dict`, `sketch(index: int) -> dict`,
  `parameters() -> list[dict]`, `components() -> dict`, `result(index: int) -> dict | None`,
  `result_step(index: int) -> bytes | None`, `export_step() -> bytes`, `derived_step(design_id: str) -> bytes`.
  `TimelineItem(index, name, type, health, health_message, suppressed, group)`. The converter has its own
  `BrokenItem` and `broken_message` in `bundle.py`, with the same fields and the same text.

- [ ] **Step 1:** Write the schemas from the spec layout and the spike results. Write `tests/golden/broken_message.txt`:

  ```text
  The design has timeline items with errors or warnings. Repair them in Fusion, then export the design again.
    187  Extrude42  error  Profile sketch is missing
  ```

  The tests build the item `BrokenItem(187, "Extrude42", "error", "Profile sketch is missing")`.

- [ ] **Step 2:** Write the failing tests:
  - `test_finish_writes_temp_then_renames`: no file at the final path before `finish`, the file is there after.
  - `test_manifest_has_sha256_per_member`: each member's SHA-256 in the manifest matches its bytes.
  - `test_incomplete_flag`: `finish(complete=False, ...)` gives `manifest["complete"] is False`.
  - `test_broken_items_lists_error_and_warning`: items with health `error` and `warning` come back, `ok` does not.
  - `test_broken_message_matches_golden` (add-in and converter, one test each).
  - `test_load_refuses_incomplete`: `BundleRefused.code == "fusion/bundle.incomplete"`.
  - `test_load_refuses_unhealthy`: code `fusion/bundle.unhealthy`, `items[0].index == 187`, message equals golden.
  - `test_load_refuses_limits`: a 33 MiB member, 4,097 members, 257 MiB expanded, each refused.
  - `test_load_refuses_bad_sha` and `test_load_refuses_wrong_format` (`fusion-bundle/2`).
  - `test_load_accepts_both_extensions`.
- [ ] **Step 3:** Run `python -m pytest tests/addin/test_zipwriter.py tests/addin/test_health.py
  tests/converter/test_bundle.py -v`. Expected: FAIL.
- [ ] **Step 4:** Implement the add-in side and the converter side. The reader uses `zipfile` in memory and checks
  each member against its schema with a small validator for the schema subset that the schema files use (type, required,
  properties, items, enum).
- [ ] **Step 5:** Run the same command. Expected: all pass.
- [ ] **Step 6:** Commit `feat: bundle schema, writer and reader`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 2 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 2, "Global Constraints", "Review Focus", the spec in docs\specs\ (section "Bundle format"
and "Losses"), and docs\spike.md. Use TDD as the steps say. Standard library only at run time.
Report: the files changed, the pytest output and any schema choice the spike forced.
```

---

### Task 3: Add-in: health, timeline, sketches, parameters, components, UI

**Files:**
- Create: `addin/FusionBundleExport/FusionBundleExport.py`, `FusionBundleExport.manifest`, `lib/ui.py`,
  `lib/export.py`, `lib/hooks.py`,
  `lib/export_timeline.py`, `lib/export_sketches.py`, `lib/export_params.py`, `lib/export_components.py`,
  `tests/fakes/fusion.py`, `tests/addin/test_export_*.py`

**Interfaces:**
- Consumes: `BundleWriter`, `broken_items`, `broken_message` (Task 2).
- Produces: `export_design(design, writer: BundleWriter, progress: Callable[[int, int, str], bool]) -> bool` in
  `lib/export.py`. `progress(done, total, label)` returns `False` when the user stopped. The function returns `True`
  when complete. It calls the hooks `export_features(design, writer, progress)` and
  `export_results(design, writer, progress)` that Task 4 fills in (Task 3 ships them as no-ops in `lib/hooks.py`).

- [ ] **Step 1:** Write the failing tests with fake Fusion objects:
  - `test_health_gate_writes_nothing`: one item with health `error`, no file written, the message shown equals the
    golden text, the fake design has no change.
  - `test_timeline_json`: index, name, type, health, health message, suppressed, group for 3 items.
  - `test_sketch_curves_and_flags`: line, arc, circle, ellipse arc, spline, text, construction and reference flags,
    projected curve with its solved geometry.
  - `test_sketch_constraints_and_dimension_expressions`: a symmetry constraint names its 3 entities, a dimension
    records `expression == "body_wall_thickness * 2"`.
  - `test_parameters_owner_and_role`: a model parameter records owner feature index and role `AlongDistance`.
  - `test_components_transforms`: 2 occurrences with their 4x4 transforms.
  - `test_stop_marks_incomplete`: `progress` returns `False` at item 3, `manifest["complete"] is False`.
- [ ] **Step 2:** Run `python -m pytest tests/addin -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. The UI command is **Export Fusion bundle**, with a file dialog that defaults to the
  design name plus `.fusion-bundle` in the last folder used, and a progress dialog with a cancel button.
- [ ] **Step 4:** Run `python -m pytest tests/addin -v`. Expected: all pass.
- [ ] **Step 5:** In Fusion, run the add-in on a small design that a script made. Confirm the bundle loads with
  `load_bundle` and the design shows `isModified == False`.
- [ ] **Step 6:** Commit `feat(addin): export timeline, sketches, parameters and components`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 3 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 3, "Global Constraints", "Review Focus", the spec in docs\specs\ (sections "Bundle format",
"Sketches", "Parameters", "Components", "Add-in behavior") and docs\spike.md. Use TDD with the fake Fusion objects.
For the live check in Fusion, use a new design that a script makes, never a user design, and never save.
Report: files changed, pytest output, and the live check result.
```

---

### Task 4: Add-in: rollback, picks, results, derived

**Files:**
- Create: `lib/rollback.py`, `lib/export_features.py`, `lib/export_picks.py`, `lib/export_results.py`,
  `lib/export_derived.py`; modify `lib/hooks.py`; tests `tests/addin/test_rollback.py`, `test_features.py`,
  `test_picks.py`, `test_results.py`

**Interfaces:**
- Consumes: `BundleWriter` (Task 2), the hook names in `lib/hooks.py` (Task 3), `docs/spike.md`.
- Produces: `RollbackGuard(timeline)` context manager: `.roll_before(index: int)`. On exit it puts the marker at the
  start position, also after an exception. Pick records: face `{"kind": "face", "token", "body_token", "point_cm":
  [x,y,z], "surface": str, "area_cm2": float}`, edge `{"kind": "edge", "token", "body_token", "point_cm", "curve": str,
  "length_cm": float}`, body `{"kind": "body", "token", "name"}`. Result record per body: `{"token", "name",
  "faces": int, "edges": int, "volume_cm3", "area_cm2", "bbox_cm": [[x,y,z],[x,y,z]]}`.

- [ ] **Step 1:** Write the failing tests:
  - `test_rollback_guard_restores_marker_on_exception` (Review Focus 1).
  - `test_rollback_guard_restores_marker_on_stop`.
  - `test_feature_json_extrude`: operation, extent type, distances as expressions, two-sided flag, profile picks.
  - `test_feature_json_per_type`: one test per type in the inventory, with the API property names.
  - `test_face_pick_point_on_face` and `test_edge_pick_mid_point`: world point, type, area or length.
  - `test_result_written_only_for_body_features`: a sketch gets no `results/<index>.json`, an extrude does.
  - `test_result_step_has_changed_bodies_only`.
  - `test_derive_writes_final_step`: `derived/<design-id>/final.step` and the transform in the feature file.
- [ ] **Step 2:** Run `python -m pytest tests/addin -v`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement. Use the rollback method and the capture order from `docs/spike.md`.
- [ ] **Step 4:** Run `python -m pytest tests/addin -v`. Expected: all pass.
- [ ] **Step 5:** In Fusion, export the police station "Body" design. Confirm the marker is back, `isModified` is
  `False`, and the time and size agree with the spike. Close without saving.
- [ ] **Step 6:** Commit `feat(addin): picks, results and derived bodies`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 4 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 4, "Global Constraints", "Review Focus", the spec in docs\specs\ (sections "Selections",
"Check", "Fallback", "Derive and copied bodies") and docs\spike.md. Use TDD with the fake Fusion objects.
The user allowed you to move the timeline marker in the police station "Body" design. You must NEVER save it.
Report: files changed, pytest output, export time and bundle size, and isModified after the export.
```

---

### Task 5: Converter: MCP client and SolidCraft session

**Files:**
- Create: `converter/fusion2solidcraft/mcp_client.py`, `session.py`, `tests/fakes/mcp_server.py`,
  `tests/converter/test_mcp_client.py`, `tests/converter/test_session.py`

**Interfaces:**
- Produces: `McpClient(argv: list[str])` with `start() -> None`, `call(tool: str, args: dict, timeout_s: float = 120)
  -> dict`, `close() -> None`. `McpError(Exception)`, `McpTimeout(McpError)`, `McpServerExited(McpError)`.
  `open_session(connect: bool = False, cli: str = "solidcraft-cli") -> SolidCraftSession`.
  `SolidCraftSession` with `batch(steps: list[dict]) -> list[dict]` (raises `StepFailed(step: int, message: str)`),
  `checkpoint(name: str) -> None`, `restore(name: str) -> None`, `measure() -> dict`, `topology(body: str) -> dict`,
  `import_step(data: bytes, names: list[str]) -> list[str]`, `remove_bodies(names: list[str]) -> None`,
  `body_names() -> list[str]`, `save(path: str) -> None`, `close() -> None`.

- [ ] **Step 1:** Write the failing tests against the fake server:
  - `test_initialize_handshake` and `test_call_returns_structured_result`.
  - `test_timeout_raises` (fake server never replies, `timeout_s=0.5`).
  - `test_server_exit_raises` (fake server exits after the first call).
  - `test_batch_failure_names_step` (`StepFailed.step == 2`).
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_mcp_client.py tests/converter/test_session.py -v`.
  Expected: FAIL.
- [ ] **Step 3:** Implement. Newline-delimited JSON-RPC 2.0 over the child's stdin and stdout, a reader thread and a
  queue per request id. Find the command names for checkpoint, restore, import, remove and save with
  `find_commands`, and write them as constants in `session.py`.
- [ ] **Step 4:** Add `test_live_box_roundtrip` (marker `solidcraft`): a box, `measure`, `checkpoint`, a cut,
  `restore`, the volume is the box volume again, `save` to a temp `.sc`.
- [ ] **Step 5:** Run `python -m pytest tests/converter -v`. Expected: all pass, the live test runs here.
- [ ] **Step 6:** Commit `feat(converter): MCP client and SolidCraft session`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 5 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 5, "Global Constraints", "Review Focus" item 4, and the spec in docs\specs\ (sections
"Constraints" and "Decisions"). Run `solidcraft-cli skill solidcraft-modeling` and read SKILL.md and reference.md in
full before you use any SolidCraft command. solidcraft-cli is in C:\Program Files\SolidCraft. Standard library only.
Report: files changed, pytest output, and the SolidCraft command ids you chose.
```

---

### Task 6: Converter: units, parameters, sketches

**Files:**
- Create: `converter/fusion2solidcraft/units.py`, `params.py`, `sketches.py`, `tests/converter/test_units.py`,
  `test_params.py`, `test_sketches.py`

**Interfaces:**
- Consumes: `Bundle` (Task 2), `SolidCraftSession` (Task 5).
- Produces: `cm_to_mm(v: float) -> float`, `point_mm(p_cm: list[float]) -> list[float]`, `rad_to_deg(v: float) ->
  float`, `expression(expr: str, unit: str) -> str`. `ParamMap` with `sc_name(fusion_name: str) -> str` and
  `expr_for(owner_index: int, role: str) -> str | None`. `write_parameters(bundle, session) -> ParamMap`.
  `sketch_steps(index: int, sketch: dict, params: ParamMap) -> tuple[list[dict], list[Loss]]`, where
  `Loss(code: str, index: int, message: str, suggestion: str | None)` lives in `report.py` (this task creates it).

- [ ] **Step 1:** Write the failing tests:
  - `test_expression_conversion_table` (Review Focus 3): `-detail_depth`, `body_wall_thickness * 2`,
    `10 mm + 0.5 in`, `2.5` with unit `cm`, a unitless count `4`, an angle `30 deg`. Each gives the same value in
    SolidCraft and keeps the parameter names.
  - `test_user_parameters_first`: user parameters come before model parameters that use them.
  - `test_sketch_curve_types`: each curve type gives one step with millimeter values.
  - `test_offset_constraint_maps_to_sketch_offset`.
  - `test_unmapped_constraint_is_loss`: code `fusion/sketch.constraint-dropped`, the sketch still maps.
  - `test_projected_curve_fixed_when_source_unresolved`.
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_units.py tests/converter/test_params.py
  tests/converter/test_sketches.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Add `test_live_sketch_dof` (marker `solidcraft`): a fully constrained test sketch gives `dof == 0`
  from `sketch.solve`.
- [ ] **Step 5:** Run `python -m pytest tests/converter -v`. Expected: all pass.
- [ ] **Step 6:** Commit `feat(converter): units, parameters and sketches`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 6 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 6, "Global Constraints", "Review Focus" item 3, and the spec in docs\specs\ (sections
"Sketches", "Parameters", "Feature inventory"). Run `solidcraft-cli skill solidcraft-modeling` and read SKILL.md and
reference.md in full. Use TDD. Report: files changed, pytest output, and every constraint type that became a loss.
```

---

### Task 7: Converter: loop, picks, check, fallback, report, CLI, extrude

**Files:**
- Create: `converter/fusion2solidcraft/convert.py`, `context.py`, `picks.py`, `check.py`, `fallback.py`, `report.py`
  (extend), `cli.py`, `mappers/__init__.py`, `mappers/extrude.py`, tests `tests/converter/test_convert.py`,
  `test_picks.py`, `test_check.py`, `test_fallback.py`, `test_report.py`, `test_cli.py`, `test_extrude.py`

**Interfaces:**
- Consumes: Tasks 2, 5 and 6.
- Produces:
  - `MAPPERS: dict[str, Callable[[FeatureContext], list[dict]]]` in `mappers/__init__.py`, keyed by the Fusion
    timeline type. Task 7 also creates `mappers/body_ops.py`, `face_ops.py`, `emboss.py`, `derive.py`,
    `components.py` and `plane.py`, each with an empty `register(mappers: dict) -> None`, and `mappers/__init__.py`
    calls each `register`. Tasks 9 to 11 then edit only their own mapper files.
    A mapper returns batch steps or raises `NotMapped(reason: str, suggestion: str | None)`.
  - `FeatureContext` with `bundle`, `index: int`, `feature: dict`, `bodies: BodyMap`, `params: ParamMap`,
    `session: SolidCraftSession`.
  - `BodyMap` with `sc_name(token: str) -> str`, `bind(token: str, fusion_name: str) -> str` (returns a SolidCraft
    name that is unique), `drop(token: str) -> None`.
  - `resolve_face(ctx, pick: dict) -> list[float]`, `resolve_edge(ctx, pick: dict) -> list[float]` (points in mm),
    `resolve_body(ctx, pick: dict) -> str`. Each raises `Unresolved(reason: str)`.
  - `check_result(measured: dict, expected: dict) -> CheckOutcome(ok: bool, reasons: list[str])`.
  - `apply_fallback(ctx, checkpoint: str, loss: Loss) -> None`.
  - `Report` with `item(index, name, status, losses)`, `efficiency() -> float`, `write(path: str)`. Status values:
    `converted`, `fallback`, `sketch`.
  - `convert(bundle: Bundle, session: SolidCraftSession, report: Report, progress) -> None`.
  - `main(argv: list[str]) -> int` for `fusion2solidcraft convert <bundle> <out.sc> [--connect] [--report <file>]`:
    0 done, 2 bundle refused, 1 other error. `--connect` uses the running SolidCraft app. The `.sc` goes to a temp
    name, then is renamed. The report defaults to `<out>.report.json`. Progress prints one line per timeline index.

- [ ] **Step 1:** Write the failing tests:
  - `test_loop_checkpoint_per_item` (fake session records `checkpoint` before each batch).
  - `test_not_mapped_goes_to_fallback`: an unknown type gives status `fallback` and loss
    `fusion/feature.not-supported`.
  - `test_check_failure_goes_to_fallback`: volume off by 1e-3 relative gives `fusion/feature.geometry-differs`.
  - `test_check_tolerances`: volume 0.9 of the limit passes, 1.1 fails, same for area and bounding box.
  - `test_fallback_removes_then_imports_and_binds`: the consumed bodies are removed, the STEP bodies are imported
    with the Fusion names, `BodyMap` points the tokens at them.
  - `test_body_map_unique_names_for_same_fusion_name` (Review Focus 2).
  - `test_face_pick_type_mismatch` (Review Focus 5): topology gives a cylinder where the pick says plane, so
    `Unresolved`, then loss `fusion/selection.unresolved` and fallback.
  - `test_server_exit_mid_conversion` (Review Focus 4): exit code 1, the message names the timeline index, no file at
    the output path.
  - `test_cli_refused_bundle_exit_2_and_message`: the message equals the golden text.
  - `test_report_counts_and_efficiency`.
  - `test_cli_default_report_path` and `test_cli_connect_flag_passed_to_session`.
  - `test_extrude_one_sided_join`, `test_extrude_two_sided_cut`, `test_extrude_new_body_binds_token`,
    `test_extrude_distance_uses_parameter_expression`.
  - `test_final_compare_with_export_step`.
- [ ] **Step 2:** Run `python -m pytest tests/converter -v`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement. The loop per item: sketch items map through `sketch_steps` with no check. For other
  items: `checkpoint`, resolve picks, `batch`, `measure` plus `topology`, `check_result`; keep it on success, else
  `restore` and `apply_fallback`. After the last item, compare with `export_step()`.
- [ ] **Step 4:** Run `python -m pytest tests/converter -v`. Expected: all pass.
- [ ] **Step 5:** Add `test_live_extrude_fixture` (marker `solidcraft`) on a hand-written bundle with a sketch and two
  extrudes. Run it. Expected: both items `converted`.
- [ ] **Step 6:** Commit `feat(converter): conversion loop, check, fallback and extrude`.

**Model:** opus

**Prompt:**

```text
Design and implement Task 7 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
This task sets the interfaces that Tasks 9 to 11 plug into, so keep them exactly as the Interfaces block says.
Read in full first: Task 7, "Global Constraints", "Review Focus", the whole spec in docs\specs\, and the code from
Tasks 2, 5 and 6. Run `solidcraft-cli skill solidcraft-modeling` and read SKILL.md and reference.md in full.
Use TDD. Report: files changed, pytest output, and any interface you had to change, with the reason.
```

---

### Task 8: Test fixtures from scripts

**Files:**
- Create: `tests/fixtures/scripts/make_<type>.py` (one per feature type in the inventory, plus `make_broken.py` with
  an extrude whose profile sketch was deleted), `tests/fixtures/export_all.py`, `tests/fixtures/bundles/*.fusion-bundle`,
  `tests/converter/test_fixtures_load.py`

**Interfaces:**
- Consumes: the add-in (Tasks 3 and 4).
- Produces: one bundle per feature type, named `<type>.fusion-bundle`, and `broken.fusion-bundle` made with the
  health gate turned off by a test-only flag `F2S_ALLOW_BROKEN=1` that the add-in reads only in fixture runs.
  Task 8 adds the flag check to `addin/FusionBundleExport/lib/export.py`.
  Each script makes a new design and closes it without saving.

- [ ] **Step 1:** Write `test_fixtures_load`: each bundle in `tests/fixtures/bundles` except `broken` loads, and
  `broken` is refused with `fusion/bundle.unhealthy`.
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_fixtures_load.py -v`. Expected: FAIL (no bundles).
- [ ] **Step 3:** Write the scripts and `export_all.py`. Run `export_all.py` in Fusion.
- [ ] **Step 4:** In Fusion, run the add-in on the broken design without the flag. Confirm that the message names the
  item and gives the Fusion error text, and that no file is written.
- [ ] **Step 5:** Run `python -m pytest tests/converter/test_fixtures_load.py -v`. Expected: all pass.
- [ ] **Step 6:** Commit `test: fixture bundles from scripts`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 8 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 8, "Global Constraints", and the spec in docs\specs\ (sections "Decisions", "Add-in
behavior"). Every fixture design comes from a script in a new, unsaved design. Never open or change a user design.
Report: the list of bundles with their sizes, and the text of the add-in's message on the broken design.
```

---

### Task 9: Converter: body operations

**Files:**
- Create: `converter/fusion2solidcraft/mappers/body_ops.py`, `tests/converter/test_body_ops.py`

**Interfaces:**
- Consumes: `MAPPERS`, `FeatureContext`, `resolve_body`, `NotMapped`, `BodyMap` (Task 7); fixtures (Task 8).
- Produces: mappers for Remove, Split Body, Combine (join, cut), Move and Copy/Paste Body.

- [ ] **Step 1:** Write the failing tests, one per type with a fake session, plus `test_live_<type>` (marker
  `solidcraft`) on each fixture bundle: status `converted`. Also `test_split_by_curved_face` and
  `test_combine_keep_tools`.
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_body_ops.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement. Field values use `ParamMap.expr_for` when the bundle has a parameter for them.
- [ ] **Step 4:** Run `python -m pytest tests/converter/test_body_ops.py -v`. Expected: all pass.
- [ ] **Step 5:** Commit `feat(converter): body operations`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 9 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 9, "Global Constraints", the spec in docs\specs\ (sections "Selections", "Check",
"Fallback"), and the Task 7 code in converter\fusion2solidcraft (convert.py, context.py, picks.py, mappers\).
Run `solidcraft-cli skill solidcraft-modeling` and read SKILL.md and reference.md in full. Touch only body_ops.py and
its test file. Report: files changed, pytest output, and each option that became a loss.
```

---

### Task 10: Converter: face operations

**Files:**
- Create: `converter/fusion2solidcraft/mappers/face_ops.py`, `tests/converter/test_face_ops.py`

**Interfaces:**
- Consumes: `MAPPERS`, `FeatureContext`, `resolve_face`, `resolve_edge`, `NotMapped` (Task 7); fixtures (Task 8).
- Produces: mappers for Offset Faces (Press Pull), Delete Face, Fillet and Shell.

- [ ] **Step 1:** Write the failing tests, one per type with a fake session, plus `test_live_<type>` on each fixture
  bundle. Also `test_fillet_radius_expression` and `test_delete_face_heal`.
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_face_ops.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `python -m pytest tests/converter/test_face_ops.py -v`. Expected: all pass.
- [ ] **Step 5:** Commit `feat(converter): face operations`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 10 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 10, "Global Constraints", "Review Focus" item 5, the spec in docs\specs\ (sections
"Selections", "Check", "Fallback"), and the Task 7 code. Run `solidcraft-cli skill solidcraft-modeling` and read
SKILL.md and reference.md in full. Touch only face_ops.py and its test file.
Report: files changed, pytest output, and each option that became a loss.
```

---

### Task 11: Converter: Emboss, Derive, components, plane

**Files:**
- Create: `converter/fusion2solidcraft/mappers/emboss.py`, `derive.py`, `components.py`, `plane.py`,
  `tests/converter/test_emboss.py`, `test_derive.py`, `test_components.py`, `test_plane.py`

**Interfaces:**
- Consumes: Task 7 interfaces; fixtures (Task 8).
- Produces: mappers for Emboss, Derive, Occurrence and Construction Plane.

- [ ] **Step 1:** Write the failing tests:
  - `test_emboss_flat`, `test_emboss_on_cylinder`, `test_deboss`, each with a fake session and a live fixture test.
  - `test_derive_imports_with_transform_and_loss`: loss `fusion/derive.base-body`, body at the Fusion transform.
  - `test_occurrence_places_component`.
  - `test_offset_plane`.
- [ ] **Step 2:** Run `python -m pytest tests/converter/test_emboss.py tests/converter/test_derive.py
  tests/converter/test_components.py tests/converter/test_plane.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run the same command. Expected: all pass.
- [ ] **Step 5:** Commit `feat(converter): emboss, derive, components and planes`.

**Model:** sonnet

**Prompt:**

```text
Implement Task 11 of tasks\todo.md in your worktree of C:\source\personal\fusion2solidcraft.
Read in full first: Task 11, "Global Constraints", the spec in docs\specs\ (sections "Derive and copied bodies",
"Components", "Check", "Fallback"), and the Task 7 code. Run `solidcraft-cli skill solidcraft-modeling` and read
SKILL.md and reference.md in full. Touch only the four mapper files and their tests.
Report: files changed, pytest output, and each option that became a loss.
```

---

### Task 12: Acceptance on the police station "Body"

**Blocked:** none. Extrude42 is a linked feature; the add-in reads it through Extrude16 in Window.

**Files:**
- Create: `docs/acceptance-v1.md`

- [ ] **Step 1:** The police station "Body" design is open and active. Confirm no timeline item has an error or a warning.
- [ ] **Step 2:** Export it with the add-in. Record time, bundle size and Fusion's peak memory. Confirm the marker is
  back and `isModified` is `False`. Close without saving.
- [ ] **Step 3:** Run `fusion2solidcraft convert police-body.fusion-bundle police-body.sc --report
  police-body.report.json`. Record time and peak memory of the converter and of SolidCraft.
- [ ] **Step 4:** Check the report: 236 items, each `converted`, `fallback` or `sketch`, each loss named, final
  compare with `export.step` passed.
- [ ] **Step 5:** In SolidCraft, change `body_wall_thickness` and `detail_depth` with `coalesce_parameters: true`.
  Confirm the rebuild has no error. Set them back.
- [ ] **Step 6:** Write `docs/acceptance-v1.md`: each acceptance line of the spec with its evidence, the efficiency
  next to Dutchman 0.5.1 (2 of 188 solid items), and the losses by code. Commit `docs: v1 acceptance`.

**Model:** sonnet

**Prompt:**

```text
Run the acceptance, Task 12 of tasks\todo.md, in C:\source\personal\fusion2solidcraft on branch feature/v1
after all task branches are merged. Read in full first: Task 12, "Global Constraints", and the spec section
"Acceptance". The user allowed you to move the timeline marker. NEVER save the design. Keep the bundle and the .sc
outside the repository; do not commit the Minipolis design or its bundle.
Report: each acceptance line as pass or fail with its evidence, then the efficiency and the losses by code.
```

---

## Review

- All tasks are complete. The suite gives 653 passed and 3 skipped. The skipped tests need Fusion.
- Each task had its own review. A final review of the whole branch found 4 Important items. One fix wave fixed them, and a
  scoped re-review found no new Critical or Important item.
- Acceptance on the police station "Body" design is partial. See `docs/acceptance-v1.md`.
  - 62 items convert, 126 fall back and 48 are sketches. That is 33% of the solid items, against 1.1% for Dutchman 0.5.1.
  - The final compare proves 42 of 43 bodies equal to `export.step`. One pair is undecided, because a SolidCraft boolean
    fails on two coincident edges.
  - `body_wall_thickness` and `detail_depth` do not drive the converted geometry.
- Extrude42 is a linked feature, not a broken item. The add-in reads it through Extrude16 in the component Window.
- Open items:
  - Use the shape-parity rule in the check after each feature too. 15 fallbacks differ only in the edge count.
  - Parked minor items: one token lookup helper, body names that collide on import, a sketch error that stops the run,
    test-only add-in code and repeated Derive losses.
  - Fitted splines fall back.
  - A Move loses its link to a parameter.
  - A candidate upstream issue: in SolidCraft 0.58, an intersect with all_bodies_touched consumes untouched bodies. It is
    filed only with the user's approval.
