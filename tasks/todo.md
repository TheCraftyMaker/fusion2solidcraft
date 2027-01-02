# Full-featured converter: plan

**Goal:** `fusion2solidcraft` converts any Fusion design that SolidCraft can carry, with its history and parameters,
and is ready to publish or contribute. The Minipolis designs stay the main acceptance test.

**Baseline:** main at a0ff0c9. Police "Body" run 21 (`rerun21-final`): 111 converted, 77 fallback, 48 sketches. Final
compare 43 of 43. Suite: 808 passed, 3 skipped. Run 21 used SolidCraft 0.61.0.
The installed SolidCraft is 0.68.0. A police run of main on 0.63.0 gives the same status for all 236 items.

**Inputs:** `docs/coverage.md` (what converts today, 178 rows), `docs/test-corpus.md` (the test designs),
`tasks/upstream-drafts.md` (SolidCraft gaps, not sent). Earlier plans: `tasks/todo-v1.md`, `tasks/todo-v2.md`.

**Status of this plan:** approved by the user on 2026-12-13. Phase 1 is in progress. Each task branch waits for the
user's merge.

## Rules for every task

- Work in a git worktree at `C:\source\personal\fusion2solidcraft-wt\<task>` on branch `cov/<task>`, cut from main.
  Do not merge and do not push. The user approves each merge.
- Do not open Fusion. A task that needs a new export gives the user a script to run and stops at that gate.
- Do not send anything outside the computer. Do not download anything without the user's approval.
- Write the tests first and watch them fail. The converter uses only the Python standard library at run time.
- A change must not make a police item worse. A task that touches the converter ends with an item-by-item compare.

### Common preface (start every task prompt with it)

```text
Repository: C:\source\personal\fusion2solidcraft (main). Work in your own worktree
C:\source\personal\fusion2solidcraft-wt\<task> on branch cov/<task>. Read C:\Users\chris\.claude\CLAUDE.md, README.md,
docs/coverage.md, docs/test-corpus.md and tasks/todo.md in full first.
Write the tests first and watch them fail. Use only the Python standard library at run time. Keep comments few.
Keep doc lines under 140 characters. Do not merge, push, open Fusion, download or send anything.
Before a mapper uses a SolidCraft command, run find_commands with detail: true and read all its parameters (SolidCraft 0.63.0).
After the change: run `python -m pytest` and have a fresh reviewer subagent review the diff against the same files.
Update the rows of docs/coverage.md that the task changes. Report the rows that changed status, with the test as proof.
```

## Overview

Models: sonnet by default, haiku for read-only lookups, opus for design work and hard debugging.
"Gate F" means: the user runs the fixture scripts in Fusion and puts the bundles in `tests/fixtures/bundles/`.

| # | Task | Model | Depends on | Runs with | Status |
| --- | --- | --- | --- | --- | --- |
| 1.1 | Pick resolver study (group E, 30 items) | haiku, then sonnet | none | 1.2 to 1.6 | Completed |
| 1.2 | Construction geometry in the add-in and the mapper | sonnet | Gate F for its test | 1.1, 1.3 to 1.6 | Completed |
| 1.3 | Derive with several bodies; Move of a hidden body | sonnet | none | 1.1, 1.2, 1.4 to 1.6 | Completed |
| 1.4 | Text extrudes (items 209 and 210) | sonnet | none | 1.1 to 1.3, 1.5, 1.6 | Completed |
| 1.5 | Parameter links (formula dimensions, rerun of the change test) | sonnet | none | 1.1 to 1.4, 1.6 | Completed |
| 1.6 | Suppressed items built and suppressed | sonnet | Gate F for its test | 1.1 to 1.5 | Completed |
| 1.7 | The other Minipolis designs | haiku, then sonnet | the user's exports | 1.1 to 1.6 | Completed for 2 of 5 designs |
| 1.8 | Minipolis integration run and docs | sonnet | 1.1 to 1.7 | none | Completed |
| 2.0 | One module for each feature type (add-in, schema) | sonnet | none | 2.1 | Completed |
| 2.1 | Corpus harness and coverage count | sonnet | none | 2.0 | Completed |
| 2.2 | Revolve | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.3 | Hole | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.4 | Thread | sonnet | 2.3 | other 2.x | Completed |
| 2.5 | Chamfer | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.6 | Patterns and mirror | opus | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.7 | Extrude options | sonnet | 2.0, 2.1, 1.2, Gate F | other 2.x | Completed |
| 2.8 | Sweep | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.9 | Loft | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.10 | Primitives, coil, pipe | sonnet | 2.0, 2.1, Gate F | other 2.x | Not Started |
| 2.11 | Rib, web, boss | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed, boss without a mapper |
| 2.12 | Draft, scale, split face, replace face | sonnet | 2.0, 2.1, Gate F | other 2.x | Not Started |
| 2.13 | Body operation options (combine, split, move) | sonnet | 2.0, 2.1, Gate F | other 2.x | Not Started |
| 2.14 | Fillet and shell options; fillet type names | sonnet | 2.0, 2.1, Gate F | other 2.x | Completed |
| 2.15 | Surface features | sonnet | 2.0, 2.1, Gate F | other 2.x | Not Started |
| 2.16 | Sheet metal | opus, then sonnet | 2.0, 2.1, Gate F | other 2.x | Not Started |
| 2.17 | Sketch entities, constraints and dimensions | sonnet | 2.1, Gate F | other 2.x | Completed |
| 2.18 | Chassis fallbacks: cone picks and SMLib-invalid bodies | sonnet | 1.1, 1.8 | other 2.x | Completed |
| 2.19 | Add-in hang on Box Sketch26 (index 82) | sonnet | 1.2 | other 2.x | Not Started |
| 2.20 | Edge sets that export no edges (Chassis Chamfer3) | sonnet | 2.5, Gate F | other 2.x | Completed |
| 2.21 | Fixture runner: always the add-in of its own worktree | sonnet | none | other 2.x | Completed |
| 2.22 | Shape comparison in the step check of every feature type | sonnet | 2.5, 2.6, 2.14 | other 2.x | Completed |
| 3.1 | Parameters: comments, text, names | sonnet | 1.5, 2.1 | 3.2, 3.6, 3.7 | Not Started |
| 3.2 | Timeline groups and the marker | sonnet | 1.6, 2.1 | 3.1, 3.3 | Not Started |
| 3.3 | Nested components and new-component operations | sonnet | 2.1 | 3.1, 3.2, 3.6 | Not Started |
| 3.4 | Joints, joint origins, rigid groups | opus, then sonnet | 3.3 | 3.6, 3.7 | Not Started |
| 3.5 | Linked components and direct designs | sonnet | 3.3 | 3.6, 3.7 | Not Started |
| 3.6 | Appearances and materials | sonnet | 2.1 | 3.1 to 3.5 | Not Started |
| 3.7 | Configurations | opus, then sonnet | 3.1, 3.2 | 3.4 to 3.6 | Not Started |
| 4.1 | Licence and terms check | sonnet | none | any task | Completed |
| 4.2 | Packaging | sonnet | 4.1 | 4.3 to 4.6 | Not Started |
| 4.3 | Add-in install package | sonnet | 4.1 | 4.2, 4.4 to 4.6 | Not Started |
| 4.4 | CLI | sonnet | 2.1 | 4.2, 4.3, 4.5, 4.6 | Not Started |
| 4.5 | Docs for users and contributors | sonnet | 4.2 to 4.4 | 4.6 | Not Started |
| 4.6 | CI without Fusion | sonnet | 2.1, 4.1 | 4.2 to 4.5 | Completed |
| 4.7 | Release review | opus | all others | none | Not Started |

### Parallel groups and gates

- Phase 1 starts at once. Tasks 1.1 to 1.6 touch different files: `picks.py` (1.1), the add-in plane reader and
  `mappers/plane.py` (1.2), `mappers/derive.py` and `mappers/body_ops.py` (1.3), `mappers/extrude.py` (1.4),
  `sketch_constraints.py` and `params.py` (1.5), `convert.py` (1.6). Task 1.7 waits for the user's exports.
  Task 1.8 runs last, because a police conversion takes about 6 minutes and needs all branches merged.
- Phase 2 gate: task 2.0 runs first. Today every feature type adds lines to the same dictionaries in
  `feature_properties.py`, `export_features.py` and `schema/feature.schema.json`. After task 2.0 each type has its own
  module and schema file, so the tasks 2.2 to 2.17 add new files and do not conflict. Task 2.1 runs beside 2.0.
- Gate F: the tasks 2.2 to 2.17 each write a fixture script first. The user runs the scripts in Fusion in one batch
  (`export_all.py` with `only`). Until the bundles exist, a task can finish its unit tests with fake Fusion objects and
  stops before its live test.
- Task 2.4 waits for 2.3, because a tapped hole and a thread share the thread data.
- Task 2.7 waits for 1.2, because "to object" and "from object" can name a construction plane.
- Phase 3 can start when its dependencies are done. Phase 3 does not wait for all of Phase 2.
- Phase 4: task 4.1 can run at any time. Run it early, because its answers set the limits of 4.2, 4.3 and 4.6.
- At most four tasks run at the same time, so the reviews stay readable.

## Phase 1: Minipolis first

### 1.1 Pick resolver study [haiku, then sonnet]

Why: 30 police items fall back because a face or edge pick does not resolve. It is the largest group.

```text
Part 1 (read-only, haiku): for each item of group E in tasks/todo-v2.md (23, 74, 75, 102-105, 113, 114, 123-126, 130, 131,
134-136, 138, 168, 185, 187-190, 192, 200, 221, 223, 228), convert the police bundle
(C:\source\personal\fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle) up to that item in a checkpointed
harness and write one row: the Fusion pick (surface or curve type, area or length, point), the SolidCraft faces or edges
at the point (type, area or length), and whether the point lies on an edge between two faces. Write the table to
C:\Users\chris\AppData\Roaming\Claude\side-session-notes\local_074b06bf-e94f-4566-860f-c840d4a8a6be\task-1.1-picks.md.
Part 2 (sonnet): from the table, propose resolver rules in picks.py that cannot pick the wrong face (for example: a Fusion
NurbsSurface may match a SolidCraft torus when the area and the bounding box match; when two faces fit, the pick stays
unresolved). For each rule list the items it moves. Implement only the safe rules. Tests first.
Done: the table, the rules, and the items that now convert and pass the check.
```

### 1.2 Construction geometry in the add-in and the mapper [sonnet, Gate F for the live test]

Why: item 211 and every feature or sketch that sits on a construction plane, axis or point.

```text
Goal: record each construction plane, axis and point with its definition, and map it to construct.plane.*,
construct.axis.* and construct.point.*.
1. Add-in: read the definition of ConstructionPlane, ConstructionAxis and ConstructionPoint (the definition object of
   each, for example ConstructionPlaneOffsetDefinition). Record the method, its entities as picks (face, edge, vertex,
   plane, sketch curve) and its expressions. Use fake Fusion objects in tests/addin.
2. Schema: one definition for each construction type.
3. Mapper: replace the guess in mappers/plane.py with the recorded definition. Keep the old path only for a bundle
   from the old add-in (no definition recorded).
4. Fixture script tests/fixtures/scripts/make_construction.py as in docs/test-corpus.md. Stop at Gate F for the live test.
Done: unit tests for each method; police item 211 converts once the user re-exports the police design.
```

### 1.3 Derive with several bodies; Move of a hidden body [sonnet]

```text
Goal: convert police item 0 (Derive from Chassis v26) and item 1 (Move1, moves the hidden body Chassis).
Facts: item 0 falls back with "the STEP data holds 5 bodies" and the record lists one name. Item 1 falls back with
"the body 'Chassis' is not in SolidCraft".
Steps: read mappers/derive.py and session.import_step. Find which of the 5 STEP bodies is the derived body (by volume and
bounding box against the record or results), import only it, or import all and remove the others in one step. Then item 1
can move it. Tests first. Done: items 0 and 1 convert and pass, or the reason with SolidCraft's message.
```

### 1.4 Text extrudes [sonnet]

```text
Goal: convert police items 209 and 210 (Extrude53, Extrude54). The pick is a sketch text (curve id of a SketchText).
Earlier try (not on a branch now): item 210 differed by 0.0107 mm (limit 0.01 mm); item 209 needs Body valid after item
112. Steps: map a SketchText pick to solid.extrude profiles {type: text_regions, links: [...]} after the sketch builder
draws the text (task 2.17 owns text drawing; if that is not done, draw the text here with the recorded font, height,
angle and position, and move the code to 2.17 later). Find where the 0.0107 mm comes from (font outline or position).
Do not loosen the 0.01 mm limit. Tests first. Done: 210 converts, or the cause of the deviation is proven.
```

### 1.5 Parameter links [sonnet]

```text
Goal: keep the link from sketch dimensions to parameters when the expression is a formula, and repeat the parameter test
of docs/acceptance-v1.md on today's output.
1. sketch_constraints.dimension_value writes the value when the expression is a formula. Convert the formula with
   params.convert (units, names) and send it as an expression. Keep the value only when SolidCraft refuses the expression,
   and add a loss then.
2. Run the test of docs/acceptance-v1.md ("A parameter change rebuilds without an error") on rerun21-final's .sc copy.
Tests first. Done: formula dimensions stay linked; the test result in docs/acceptance-v1.md.
```

### 1.6 Suppressed items built and suppressed [sonnet]

```text
Goal: a suppressed Fusion feature or sketch becomes the same item in SolidCraft, built and then suppressed with
timeline.suppress, so the user can turn it on later.
Fact: convert._convert_item gives a suppressed item the loss "the item is suppressed in Fusion" and builds nothing.
Problem: Fusion gives no result bodies for a suppressed feature, so the check cannot run. Build it with the marker rolled
back to its place, check nothing, suppress it, and report it with a new status note. Refuse (fallback as today) when the
mapper needs result bodies (new body names). Fixture: a suppressed extrude and a suppressed sketch in make_timeline.py.
Tests first. Done: the unit tests, and the live test after Gate F.
```

### 1.7 The other Minipolis designs [haiku, then sonnet; waits for the user]

```text
Gate: the user exports each Minipolis design with the add-in (README "Export a bundle from Fusion") into
C:\source\personal\fusion2solidcraft-acceptance\<design>\. Then:
Part 1 (haiku): convert each bundle and write a table per design: items, converted, fallback, sketches, final compare,
and the fallback reasons grouped as in tasks/todo-v2.md. Write it to the notes folder.
Part 2 (sonnet): add each new feature type or option that a design uses to docs/coverage.md (Police column becomes
"Minipolis"), and add a task to this plan for each new gap. Do not fix anything in this task.
```

Status: done, with three designs not exported. The gas station "Body" (v58) converts to 108 converted, 48 fallback and 37 sketches.
Chassis (v26) converts to 29 converted, 34 fallback and 10 sketches. Both final compares pass. The new gaps are in task 2.18.
Not exported: Box (v27), because Fusion stops responding at timeline item 83 (task 2.19), and the two scenes, because the add-in
refuses a design with a broken timeline item. Details are in the section "Minipolis designs" of `docs/coverage.md`.

### 1.8 Minipolis integration run and docs [sonnet, last in Phase 1]

```text
Merge the Phase 1 branches into a branch cov/phase1 (not main). Run python -m pytest. Convert every Minipolis bundle and
compare item by item with the last accepted report: no item may go from converted to fallback, every final compare must
pass, the component trees must match. Write the SolidCraft version of the run in docs/acceptance-v1.md. Update
docs/acceptance-v1.md, README.md and docs/coverage.md. Run the humanizer and
ste skills on the docs. Report the counts per design and the branch.
```

## Phase 2: wider coverage

### 2.0 One module for each feature type [sonnet]

```text
Goal: let the Phase 2 tasks add a feature type without editing shared files.
1. Add-in: move each reader of feature_properties.py and each PICK_FIELDS entry of export_features.py into a module
   fusion_bundle_export/features/<type>.py with register(readers). The registry builds _PROPERTIES and PICK_FIELDS.
2. Schema: split schema/feature.schema.json into schema/features/<type>.schema.json, joined by json_schema.py.
3. No behaviour change: the bundles of tests/fixtures/bundles and the police bundle must give the same records and the
   same report (compare the report of the police conversion item by item).
Done: the suite passes, the police report is unchanged, and a short "add a feature type" section in README.md.
```

### 2.1 Corpus harness and coverage count [sonnet]

```text
Goal: build steps 3 and 4 of "How the corpus runs" in docs/test-corpus.md.
1. tests/corpus/expected.json: for each fixture bundle, the expected status of each timeline item and final_check.ok.
   Fill it from today's 15 bundles by running them, and review each entry by hand.
2. tests/corpus/test_corpus_live.py (marked solidcraft): converts each bundle and compares with expected.json.
3. tests/corpus/coverage_count.py: prints the count per status from docs/coverage.md and fails when a `done` row has no
   corpus item in expected.json that proves it. Give each coverage row a short id so the two files can refer to each other.
Done: both run locally; the count matches the summary of docs/coverage.md.
```

### 2.2 to 2.17: feature tasks

Each feature task has the same steps. The task prompt is the common preface, then this template, then the task's own lines.

```text
Steps for feature <family>:
1. Read the Fusion API class of the feature in the stubs (adsk/fusion.py of the installed Fusion) and list the options.
2. Read the SolidCraft commands with find_commands (detail: true). Write down each option that has no SolidCraft match; it
   gets a fallback with a clear loss and a line in tasks/upstream-drafts.md.
3. Write the fixture script tests/fixtures/scripts/make_<family>.py as in docs/test-corpus.md.
4. Add-in: a reader module fusion_bundle_export/features/<type>.py and its tests with fake Fusion objects.
5. Schema: schema/features/<type>.schema.json.
6. Mapper: converter/fusion2solidcraft/mappers/<family>.py with register(mappers), and tests with the fake MCP server.
7. Stop at Gate F if the bundle is missing. With the bundle: add it to tests/corpus/expected.json and run the live test.
Done: the coverage rows of the family are `done` or have a stated reason; no police item changes.
```

The own lines of each task:

- **2.2** Revolve: angle on one side, two sides, symmetric, full turn, to object. The axis is a sketch line, an edge, an
  origin axis or a construction axis. Map to `solid.revolve`.
- **2.3** Hole: simple, counterbore, countersink, tap types, tip angle, extents. Placement at sketch points or at a
  point. Map to `solid.hole`.
- **2.4** Thread: cosmetic or modeled, type, size, designation, class, full length or a length. Map to `solid.thread`.
  Share the thread data with 2.3.
- **2.5** Chamfer: equal distance, two distances, distance and angle, tangent chain, corner type. Map to
  `solid.chamfer`. A corner type other than "chamfer" falls back (U10).
- **2.6** Patterns and mirror of features, bodies, faces and components. A pattern of features must name the SolidCraft
  features that the earlier items built. Design that link first. Map to `solid.pattern.*`, `solid.mirror` and
  `component.mirror`.
- **2.7** Extrude: to object, from object, taper, thin with its wall location, surface, new component, profiles of
  several sketches. Extend `mappers/extrude.py`.
- **2.8** Sweep: path, guide rail, orientation, twist, taper, distance. A guide surface falls back (U9).
- **2.9** Loft: sections, rails, centerline, point sections, end conditions. Map Fusion's free, direction, tangent and
  curvature ends to `continuity` and `leave`.
- **2.10** Box, cylinder, sphere, torus, coil, pipe. A spiral coil falls back (U15).
- **2.11** Rib, web, plastic boss.
- **2.12** Draft from a fixed plane, scale (uniform and non-uniform), split face, replace face. A parting-line draft
  falls back (U11), unless `solid.parting_draft` can carry it (docs/coverage.md, "Draft").
- **2.13** Combine into a new component. Split body with a tool that is not extended (sketch curve, body). Move of
  faces, sketches and components.
- **2.14** Fillet: variable, chord, setback, G2. Record the radii of each set type. Shell with both thicknesses. Confirm
  the `FilletFeatureTypes` numbers with the fixture and fix `_FILLET_TYPE` (docs/coverage.md, "Known defects" 1). Old
  bundles must stay readable.
- **2.15** The surface features of `docs/coverage.md` section 2, thicken and boundary fill. Check the perpendicular
  extend mode (U18).
- **2.16** Sheet metal. Opus first writes a design note: rules, flanges, hems, unfold, flat pattern, and how a Fusion
  rule maps to `sheet.manage_rules`. Then sonnet does the work in steps.
- **2.17** Sketch: periodic splines, fit points of fitted splines, conics, sketch text, 3D sketch curves. Pattern,
  polygon and points constraints. Ellipse, concentric and tangent dimensions. Driven dimensions (`isDriving`).
- **2.18** Two Chassis (v26) fallback groups that no other task covers. First, 4 picks (items 14, 15, 19, 20) resolve to a plane
  where Fusion has a cone: make the resolver tell a cone from a plane. Second, six items
  (10, 22, 51, 52, 57, 61) fail because the body Chassis already fails SMLib's check before the feature: this is Group A of
  `tasks/todo-v2.md`. Find the item that first makes the body invalid and try a native build of it. Prove each fix with the
  Chassis bundle (`minipolis-chassis\chassis.fusion-bundle`) and an item-by-item compare.
- **2.19** The add-in stops Fusion at Sketch26 of Box (v27), timeline index 82 (the progress dialog shows 83 of 93),
  and no bundle is written. Find what the sketch holds
  (curve count, spline type, text, projected geometry) with read-only scripts, and find the call in `export_sketches.py`
  or `sketch_curves.py` that does not return. Fix it in the add-in, add a fixture that holds the same entity, and export
  Box. Until then the bundle for Box does not exist. A read-only look at Sketch26 found 2405 sketch lines, 2394 of them
  projected geometry, 2412 points, 769 profiles, 23 constraints, no dimensions and no text. Counting the curve types alone
  takes 7 s. A read-only script that took the entity token, the end points and `curve_record` of the first 100, 400 and
  1000 curves kept Fusion busy for more than 40 minutes (CPU time still rising, no answer). So the cost grows much
  faster than the curve count, and the likely cause is a very slow read of thousands of projected lines, not an endless
  loop. Time one step at a time on 50 curves first: `curves.item(i)`, `entityToken`, `end_points`, `curve_record`.
- **2.20** The export of Chassis (v26) item 43, Chamfer3, has two edge sets and no edge picks, and `unreadable_picks` is empty.
  Find what `edgeSet.edges` returns with the marker before the item (a read-only script). Record the edges or faces. If Fusion
  gives none, the add-in must report the feature as incomplete.
- **2.21** `_runner.py` can come from the scripts folder of another worktree that is still on `sys.path` in Fusion, and it then
  exports with the add-in of that worktree. Load the runner and the add-in by path in `export_all.py`, and stop when one of
  them comes from another folder.
- **2.22** The step check compares the shape only when the counts, the volume or the area differ, except for patterns and
  mirrors (`SHAPE_CHECKED`). A mirrored or swapped result can pass. Chamfer and Fillet have their own probe. Measure what a
  shape comparison of every item costs on the police design, then use it for the types that can turn or swap.

## Phase 3: parameters and project structure

### 3.1 Parameters [sonnet]

```text
Goal: record and rebuild user parameter comments and favorites, text parameters, and model parameter names.
1. Add-in: comment and isFavorite of each parameter; text parameters with their text (today they go to read_errors).
2. Converter: parameters.add with comment, favorite and text parameters. Report a loss for anything left out.
3. Model parameters: make the role table of each mapper complete, so each feature field that has a Fusion model parameter
   gets its expression. List the roles that the police bundle and the corpus use and the fields they drive.
Tests first. Done: the parameter rows of docs/coverage.md; the parameter change test of the corpus.
```

### 3.2 Timeline groups and the marker [sonnet]

```text
Goal: rebuild Fusion timeline groups (timeline.group) with their names and members, and record the marker position at
the time of the export so the converter can roll the SolidCraft timeline back to it (timeline.rollback) at the end.
The add-in moves the marker during the export and puts it back; record the start position first.
Tests first. Done: make_timeline converts with its groups and marker.
```

### 3.3 Nested components and new-component operations [sonnet]

```text
Goal: map nested occurrences (component.create with parent), the grounded flag, and the New Component operation of
extrude, combine and the other features that have it. Read mappers/components.py first: today only top-level occurrences
map. Keep the fallback component rule of `docs/conversion-rules.md` "Fallback bodies and components".
Tests first. Done: make_assembly's component tree matches Fusion.
```

### 3.4 Joints, joint origins, rigid groups [opus for the design, then sonnet]

```text
Goal: record and rebuild joints (7 types, offsets, angle, limits, values), as-built joints, joint origins, rigid groups
and motion links. Opus writes a design note first: how a Fusion joint's two geometry inputs (JointGeometry: key point,
face, edge) map to joint.create origins, and how to check a joint (the occurrence transforms after the rebuild must equal
Fusion's). Then sonnet implements it. Contact sets
need their own export and `contact.create`.
Done: make_assembly converts with its joints; each occurrence transform matches to 1e-6.
```

### 3.5 Linked components and direct designs [sonnet]

```text
Goal: (a) an external (linked) component that is not a derive comes in as a STEP import in its component, with a loss
like derive.base-body; (b) a direct design (no timeline) converts as one STEP import per component, with a clear report.
Tests first with fixture bundles.
```

### 3.6 Appearances and materials [sonnet]

```text
Goal: record the physical material and the appearance of each body, face, component and occurrence, and rebuild them with
material.assign, material.create and appearance.assign. Write a table from Fusion library names to SolidCraft library
names (appearance.library, material.list); an appearance with no match becomes a color with its opacity.
Tests first. Done: make_appearance converts with the same looks; a loss for each look with no match.
```

### 3.7 Configurations [opus for the design, then sonnet]

```text
Goal: record the configuration table (ConfigurationTopTable: rows, columns, cells) and rebuild it with config.row and
config.column. Map parameter, suppress, appearance and material columns. Other column types fall back with a loss (U16).
Opus first decides how a configured design is exported: the add-in exports the active row today; the record must say
which row was active, and the converter must build the design for that row.
```

## Phase 4: ready to contribute

### 4.1 Licence and terms check [sonnet, read-only]

```text
Goal: a note docs/licensing.md that answers, with sources:
- The repository's own licence (MIT) and the copyright holder line.
- The terms of the Fusion API and of Autodesk add-in distribution: may the add-in be published, and where?
- The terms of SolidCraft and solidcraft-cli: may a public tool drive it, may CI install it (pip install solidcraft
  downloads its CLI), may tests depend on it?
- The licence of each test design and sample; the rule for third-party designs in the corpus.
- Third-party code in the repository (none at run time today; check the tests and spike/).
Read only public pages; do not download anything. List each question the user must decide.
```

### 4.2 Packaging [sonnet]

```text
Goal: a wheel and an sdist that install the converter and its schema files, with one version number (pyproject.toml and
the add-in's ADDIN_VERSION read from one place or checked to match). Build locally with python -m build; install the wheel
in a fresh venv and run `fusion2solidcraft --version` and a fixture conversion. Do not publish.
```

### 4.3 Add-in install package [sonnet]

```text
Goal: a release folder or zip of addin/FusionBundleExport with its manifest version set, install and uninstall steps in
README.md, and a check that the add-in loads in Fusion (the user runs it; give the steps). Do not open Fusion.
```

### 4.4 CLI [sonnet]

```text
Goal: complete the command line: `convert` (as today), `check <bundle>` (schema and health, no SolidCraft), `inspect
<bundle>` (items by type and the rows of docs/coverage.md they hit), `coverage` (the count of tests/corpus/coverage_count.py)
and `--version`. Keep the exit codes of README.md. Tests first for each subcommand.
```

### 4.5 Docs for users and contributors [sonnet]

```text
Goal: README.md for users (install, export, convert, read the report), docs/bundle-format.md (from docs/specs and the
schema), docs/coverage.md linked from README, CONTRIBUTING.md (worktrees, tests first, fixture scripts, Gate F, how to add
a feature type after task 2.0), CHANGELOG.md. Run the humanizer and ste skills. Lines under 140 characters.
```

### 4.6 CI without Fusion [sonnet]

```text
Goal: a CI workflow file for the host the user chooses (the repository has no remote today; write it, do not push):
python -m pytest without the fusion and solidcraft markers on Python 3.9 and 3.12, the schema check, ruff, and
coverage_count.py. A second job runs the solidcraft tests only if task 4.1 allows it. Prove it with a local run of the same
commands.
```

### 4.7 Release review [opus]

```text
Goal: a review of the whole repository before the user publishes it: code, docs, licence, the corpus, the upstream drafts.
Use a fresh reviewer subagent with this plan and docs/coverage.md. List what blocks a release. Do not publish or send.
```

## Review

### Phase 1 (task 1.8)

The Phase 1 branches are merged in `cov/phase1`. The suite gives 1004 passed, 3 skipped. On SolidCraft 0.68.0 the police
design gives 121 converted, 67 fallback and 48 sketches (baseline 111, 77, 48). The gas station "Body" gives 108, 48 and 37,
and Chassis gives 29, 34 and 10. Every final compare agrees, no item got worse, and the component trees match.
`docs/acceptance-v1.md` lists each item that changed and its cause. Box and the two scenes are still open (tasks 2.18, 2.19).

### Task 2.17

Six Fusion bundles prove the new sketch rows. On SolidCraft 0.78.0 each timeline item of the police, gas and Chassis designs
has the same status as on `main`, and every final compare agrees. The degrees of freedom left in the sketches decrease:

| Design | `main` | Task 2.17 |
|---|---|---|
| Police station | 1630 | 557 |
| Gas station | 1519 | 518 |
| Chassis | 1072 | 474 |

The suite gives 2663 passed, 3 skipped and 3 failed. The failures are `hole_modeled`, `thread_modeled` and
`thread_modeled_bore`, which also fail on `main` with SolidCraft 0.78.0.

These parts need a new export of the design with the current add-in:

- The text c266 of the Chassis (item 47), and `Extrude4` (item 48) that uses it.
- The rectangular patterns of the Chassis (item 44) and of the gas and police designs (item 100).
- The six MidPoint constraints of `Sketch4` in the Chassis, whose curves are not in the record.
