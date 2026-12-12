# Fewer fallbacks: plan

The first plan (version 1) is in `tasks/todo-v1.md`. This plan starts from main at commit 755b03b.

**Goal:** convert more timeline items of the police station "Body" design natively, with the geometry still proven equal to Fusion's.
Each native item also removes the warning marks that its STEP import causes in SolidCraft.

**Baseline:** `rerun17-import-names`: 105 converted, 83 fallback, 48 sketches. Final compare 43 of 43, largest deviation 0.0026 mm.
SolidCraft 0.61.0. Test suite on main: 781 passed, 3 skipped.

**Status of this plan:** Phase 1 and Phase 2 are done. See the review at the end.

## Phase 1 result: the 83 fallbacks by root cause

The data are `rerun17-import-names/police-body.report.json` and the bundle `rerun2/police-body.fusion-bundle`.
The list of the 83 items with their first loss is in the notes folder (`fallback-items-rerun17.txt`).
Each item is in exactly one group (17 + 5 + 7 + 3 + 30 + 15 + 6 = 83).

- **A (17 items):** the STEP import of item 112 makes `Body` fail SMLib's check, so later features on `Body` are refused.
  Items 112, 119, 120, 122, 133, 140, 141, 193, 196, 198, 202, 203, 205, 206, 207, 214, 220.
- **B (5):** a fillet with several edge sets is built one set after the other, and Fusion blends all sets together.
  Items 22, 26, 97, 115, 194.
- **C (7):** no region of the sketch has the area of the Fusion profile. Items 107, 108, 117, 167, 199, 231, 234.
- **D (3):** the result differs by less than 0.4 % in volume, and the tolerance 1e-4 refuses it. Items 226, 229, 235.
- **E (30):** a face or edge pick does not resolve (type, area or length differs).
  Items 23, 74, 75, 102-105, 113, 114, 123-126, 130, 131, 134-136, 138, 168, 185, 187-190, 192, 200, 221, 223, 228.
- **F (15):** SolidCraft refuses the step for a reason that group A does not explain.
  Items 24, 25, 176, 85, 172, 173, 127, 129, 142, 191, 216, 222, 224, 137, 139.
- **G (6):** the converter or the export has no mapping. Items 0, 1, 73, 209, 210, 211.

### Group A: the poisoned `Body` (evidence)

I ran the conversion with a read-only probe (`fallback-poison-probe.py` in the notes folder). After each item it runs
`body.repair` on `Body` inside a checkpoint and goes back. The result:

- Items 100 to 111: "nothing to repair: SMLib takes the part, its check passes".
- Item 112 (Extrude36, a fallback): "SMLib's check fails the part: SmFace::Test #34 Face has partially Coincident Edges".
- Items 113 to 120: the same failure. `body.repair` lowers the failed tests from 5 to 1 and cannot clear test #34.

So the import of Fusion's `Body` after item 112 is the first bad body. Every later feature on `Body` is refused with
"SMLib's check fails it as it was before this feature". The direct victims are 119, 120, 122, 133, 140, 141, 193, 196, 198,
202, 203, 205, 206, 207. Items 214 and 220 fail the same way on copies of `Body` (`Body (2)`, `Body (2) (2) (1)`).
Item 112 falls back because SolidCraft refuses the join: "no radial sector of the edge takes the new edge use".
Extrude36 is a two-sided join (6.929 mm and 6.10 mm) of two profiles of Sketch25 on `Body`.
If item 112 converts, `Body` stays valid. Then up to 16 items can convert, and the items between 113 and 235 that fail
on picks (group E) may change too. This is an upper bound: each item still needs its own native build and check.

### Group B: fillets (evidence)

Fillet1 (22), Fillet5 (26), Fillet8 (97), Fillet9 (115) and Fillet12 (194) each have 2 to 4 constant-radius edge sets.
`map_fillet` builds one `solid.fillet` per set. The refusals are `trim_leaks` (22, 115) and "the fillet is larger than the
faces beside its edges allow" (26, 97, 194). Both can come from the earlier sets that already changed the faces.
`solid.fillet` in 0.61.0 has an `edge_radii` parameter (a list of radii) that the command text does not explain.
It may blend all sets in one operation. This is not confirmed. The error text also names `tangent_chain: false`.

### Group C: sketch regions (evidence and hypothesis)

Items 107 and 108 (Emboss5, Emboss6) use Sketch23. It has `OffsetCurves` and `Offset` dimensions of 0.3 mm.
The likely cause is the one the parent session gave: Fusion moves the end of an offset curve by 0.077 mm to meet a touching
curve, and SolidCraft does not. This is not confirmed. Items 117, 167, 199, 231 and 234 have the same loss text.
I did not check whether their sketches use offsets. Task 4 starts with that check.

### Group D: tiny bodies (evidence)

| Item | Difference to Fusion |
| --- | --- |
| 226 Extrude57 | volume 1.25522 mm3 against 1.2554 mm3 (1.4e-4 relative, limit 1e-4) |
| 229 Combine9 | faces 9 against 10, volume 0.339881 against 0.341144 mm3 (3.7e-3) |
| 235 Combine10 | faces 7 against 11, volume 0.34028 against 0.341364 mm3 (3.2e-3), area 3.96011 against 3.96871 mm2 |

The absolute differences are 0.0002 to 0.0013 mm3. The shape check (`shape_check.py`) runs `inspect.compare` only when the
counts alone differ. If it also ran for these small relative differences, the proof is the same one the final compare uses:
maximum surface deviation 0.01 mm. I have not run `inspect.compare` on these three, so the result is unknown.

### Group E: picks (evidence, no single cause)

The 30 items split into smaller causes. None is proven.

- Type: 102, 103 and 105 pick a Fusion `NurbsSurface`; SolidCraft's face at that point is a torus. 104, 123, 124 and 125 differ in area.
- Tiny faces: 74, 75, 134, 135, 136, 138 pick faces of 0.0087 to 0.5 mm2; SolidCraft's face at the point is larger. This looks
  like a topology difference upstream, not a resolver bug.
- Window: 168, 185, 187 to 190 and 192. The Window body already differs in face and edge counts (26 against 28 edges) after the
  converted items 174 to 186. The offset items 172 and 173 of the Window fall back (group F).
- Others: 23, 113, 114, 126, 130, 131, 200, 221, 223, 228.

### Group F: SolidCraft refusals (SolidCraft limits or bugs)

| Items | SolidCraft message | Upstream draft |
| --- | --- | --- |
| 24, 25, 176 | offset or shell: "the body built is not a manifold solid" | U4 |
| 85, 172, 173 | offset faces: "an edge tolerance over 1 mm in SMLib" | U4 |
| 127, 129, 142 | offset faces: moves too far; blend section no circle; "no certified bound" | U4 |
| 191 | boolean: "no face use of the other operand at a common edge" | U1 |
| 216 | boolean: "Edge endpoints within face domain" | U1 |
| 222, 224 | union: "edge where more than two faces meet ... not in order" | U5 |
| 137, 139 | Delete Face: "select all the round faces" | converter task 5 |

Items 137 and 139 are a converter task, not a SolidCraft limit. The others stay as fallbacks unless a workaround turns up.

### Group G: converter or export limits

- 0 (Derive): the STEP holds 5 bodies and one name was given. The fallback imports nothing. 1 (Move1) moves the hidden `Chassis`.
  Both leave no warning marks. I leave them.
- 73 (OffsetFaces1): the picks lie on more than one body. One `solid.offset_face` per body may work.
- 209, 210: the pick is a `sketch_curve` (a curve of the sketch), not a profile. The mapper reads only `profile` picks.
- 211 (Plane1): the add-in recorded no properties (`{}`). The converter cannot read the plane. This needs a change in the add-in
  and a new export from Fusion. I do not open Fusion, so this stays.

### Also in the numbers

- The report of rerun17 holds 156 losses: 71 `sketch.constraint-dropped`, 43 `feature.not-supported`, 38 `selection.unresolved` and
  3 `feature.geometry-differs` (items 226, 229, 235). The task brief said 157 and 5. `docs/acceptance-v1.md` says 3 and is right.
- The 71 `sketch.constraint-dropped` losses do not make a fallback. They are out of scope. 25 of them are "45 degrees of
  freedom left" on Sketch2.

## Phase 2 plan

Rule for each task: tests first, a review by a fresh reviewer subagent, then the full suite (baseline 781 passed, 3 skipped).
All work goes on branch `feature/fewer-fallbacks` with one worktree per task (`C:\source\personal\fusion2solidcraft-wt\<task>`,
branch `ffb/<task>`). Do not merge into main. Do not push. Every task prompt starts with the same preface (see "Common preface").

Estimated effect: 11 items with good confidence (tasks 2, 3, 5, 7), up to 17 from task 1, up to 7 from task 4.
Taken together: 105 converted today, about 120 to 145 after. The wide range exists because task 1 and task 4 are unproven.

| # | Task | Items | Effort | Model | Depends on | Status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Convert Extrude36 (item 112) so `Body` stays valid | 112 + up to 16 | medium | opus | none | Blocked (see result) |
| 2 | Blend fillet edge sets together | up to 5 | small | sonnet | none | Completed |
| 3 | Shape proof for tiny volume differences | up to 3 | small | sonnet | none | Completed |
| 4 | Offset curve ends in sketch regions | up to 7 | high | opus | none | Completed |
| 5 | Delete Face: add the whole round chain | up to 2 | small | sonnet | 2 (same file) | Completed, not merged |
| 6 | Offset Faces on several bodies | up to 1 | small | sonnet | 2, 5 (same file) | Completed, not merged |
| 7 | Extrude with a `sketch_curve` pick | up to 2 | small | sonnet | 1 (same file) | Completed, not merged |
| 8 | Pick resolver study (group E) | unknown | medium | haiku, then sonnet | 1 | Not done |
| 9 | Integration run, item-by-item compare, docs | all | small | sonnet | 1 to 8 | Completed |

### Parallel groups and gates

- Start together: tasks 1, 2, 3 and 4. They touch different files: `mappers/extrude.py` and `fallback.py` (1),
  `mappers/face_ops.py` fillet (2), `shape_check.py` (3), `sketch_*.py` and `picks.py` profile code (4).
- Gate: tasks 5 and 6 edit `mappers/face_ops.py` like task 2. Run them after task 2, in one worktree chain, to avoid a conflict.
- Gate: task 7 edits `mappers/extrude.py` like task 1. Run it after task 1.
- Gate: task 8 needs the new `Body` of task 1, because a valid `Body` changes which picks still fail. Its first part is read-only.
- Gate: task 9 runs last. A conversion takes about 6.5 minutes (387 s in rerun17).
- No task changes the component tree, the import names or the fallback logic, except task 1 where it must not.

### Common preface (put at the start of every task prompt)

```text
Repository: C:\source\personal\fusion2solidcraft (branch main at 755b03b). Work in your own git worktree on a branch cut from
feature/fewer-fallbacks. Read C:\Users\chris\.claude\CLAUDE.md, README.md, docs/acceptance-v1.md and tasks/todo.md in full first.
Write the tests first and watch them fail. Use only the Python standard library at run time. Keep comments few. Keep doc
lines under 140 characters. Do not merge, do not push, do not open Fusion, do not send anything out.
Before you rely on a SolidCraft command, run find_commands with detail: true and read its parameters. SolidCraft is 0.61.0.
After the change: run `python -m pytest` (baseline 781 passed, 3 skipped), then have a fresh reviewer subagent review your diff.
A change may not make any item worse. Report the items that now convert, with the report lines as proof.
Tool for a live probe: the script fallback-poison-probe.py in the notes folder shows how to wrap convert._convert_item.
```

### Task 1: Convert Extrude36 (item 112) [opus, no dependency]

Why: group A. One refusal makes 16 later items fall back.

Prompt:

```text
Goal: make timeline item 112 (Extrude36) of the police bundle convert natively, so that Body stays valid for SMLib.
Facts: Extrude36 is a Join, two sides (6.929 mm and -6.10 mm), two profiles of Sketch25 (47 curves, plane YZ), on Body.
Today SolidCraft refuses the join with "SMLib boolean: solidcore: no radial sector of the edge takes the new edge use".
The STEP fallback import of Fusion's Body after this item fails SMLib's check (SmFace::Test #34 Face has partially Coincident
Edges); body.repair cannot clear it. Before item 112, Body passes the check.
Steps:
1. Build a small harness that converts the bundle up to item 111, then tries item 112 variants. Use a checkpoint per try.
   Variants: two one-sided extrudes (6.929 and 6.10) in sequence; one profile at a time; each profile as operation new, then
   a combine; a join with the sides swapped; a join of the profiles in separate steps.
2. For each variant that SolidCraft accepts, run the existing check (volume 1e-4, area 1e-3, bounding box, counts, then the shape
   proof). Keep only a variant that passes, and confirm Body still passes body.repair's "nothing to repair" probe afterwards.
3. Put the winning variant into mappers/extrude.py as a rule that applies only when the plain join is refused with this
   error or when the extrude is a two-sided join of several profiles (state which in the code and test). Do not change any
   item that converts today.
4. If no variant works, stop and report each variant with SolidCraft's error text. That text goes into upstream draft U1.
Tests: a unit test with the fake MCP server for the rule and for the "plain join still used" case; a live test marked
solidcraft for item 112 if a small repro exists.
Done: item 112 converts, the probe shows Body valid after item 112, and the items 119 to 207 listed in tasks/todo.md group A
get their own try (report which convert).
```

#### Task 1 result: no variant converts (SolidCraft 0.61.0)

The cause is the sketch region, not the join. Profile 6 of Sketch25 (the profile at sketch x 7.83 mm) gives a body that
fails SMLib's check by itself: a one-sided extrude (6.929 mm) with `operation: new` is refused with 2 failures of
"SmFace::Test #34 Face has partially Coincident Edges". Profile 1 (the other profile) builds a valid body the same way.

The region boundary holds the projected spline `c40` of the bundle (SolidCraft `s4`) and the projected arc `c38`
(`f_c38`, radius 1 mm). The spline starts at the start point of the arc and has the same tangent there. It stays very near
the arc (profile 9, between the two, has an area of 0.0000087 mm2), and it ends on the arc 0.00022 mm before the start of
the line `f_c20`. So two edges of the region lie almost on top of each other.
The region has the area of the Fusion profile (3.707005 mm2 in both). Fusion's own `Body` after item 112 fails the same
SMLib test (see "Group A"). The converter builds the sketch as Fusion recorded it. So, as far as these tries show, a native
build that passes needs a region boundary that is not Fusion's.

Variants tried, each in a checkpoint on the design converted up to item 111 (the check of `Body` before them:
"nothing to repair"). Each one was refused:

| Variant | SolidCraft message |
| --- | --- |
| The mapped join (two sides, 6.929 mm and -6.10 mm, profiles 6 and 1) | no radial sector of the edge takes the new edge use |
| One side only, 6.929 mm | the same |
| Two one-sided joins (6.929 mm, then 6.10 mm with `direction: negative`) | the same, at the first join |
| Two one-sided joins (6.929 mm, then -6.10 mm) | the same, at the first join |
| One join for each profile (profile 6 first) | the same, at profile 6 |
| Sides swapped (`distance` -6.10 mm, `distance2` 6.929 mm) | the second operand fails SMLib's check: 17 failures (#28, #34, #5) |
| Sides swapped with `direction: negative` | no radial sector of the edge takes the new edge use |
| `touching: one_body` | no radial sector of the edge takes the new edge use |
| `all_bodies_touched` in place of the target | `smlib_boolean_union_all`: no radial sector of the edge takes the new edge use |
| Both profiles as `operation: new`, then `solid.combine` | the new body fails SMLib's check: 2 failures of test #34 |
| Each profile as `operation: new`, then one or two `solid.combine` | the same, at profile 6 |
| Profile 6 with the sliver regions 7, 8 and 9 of the same sketch (as one new body) | the same 2 failures of test #34 |
| Join of profiles 1, 6 and 9, or 1, 6, 7, 8 and 9 | cannot relate two edges 0.00002 mm apart, or needs vertex tolerance 0.76 mm |
| Profile by its curves without `s4`, or with `s3` | no profile of Sketch25 is bounded by these curves |
| `s4` (or `s4` and `s3`) deleted from the sketch, then the join by point | unknown profile at the point (the region opens) |

No code changed. Items 119 to 220 of group A keep their fallback, because `Body` still comes from the STEP import of item 112.
The minimal repro for upstream drafts U1 and U6 is profile 6 of Sketch25 with `operation: new`.

### Task 2: Blend fillet edge sets together [sonnet, no dependency]

Why: group B.

Prompt:

```text
Goal: convert fillets that have several constant-radius edge sets (items 22, 26, 97, 115, 194 of the police bundle).
Today map_fillet in mappers/face_ops.py emits one solid.fillet per edge set, so later sets meet faces that earlier sets changed.
Steps:
1. With find_commands (detail: true) read solid.fillet. It has edge_radii (a list of LengthExpr) that the text does not explain.
   Probe it in a headless session on a small box with two edge sets of two radii: does one call blend all edges at once?
   Check the volume against a hand calculation.
2. If edge_radii works, emit one solid.fillet with all edges of all sets and edge_radii in the order of the edges. Keep the
   parameter link: a radius that is a model parameter stays an expression (see ctx.length). Keep the one-set path unchanged.
3. If it does not work, try tangent_chain false with the explicit edges, and a retry on a trim_leaks refusal. Report what you tried.
4. Convert the police bundle up to each of the five items (use a checkpointed harness) and report which convert and pass the check.
Tests first: fake-server tests for the new step shape (one call, edge_radii order, expressions kept) and for the one-set path.
Done: the items that convert, with the check result of each. Items that still fail: SolidCraft's message, for upstream draft U3/U6.
```

### Task 3: Shape proof for tiny volume differences [sonnet, no dependency]

Why: group D.

Prompt:

```text
Goal: let a feature pass when the volume or area differs by a small relative amount but the shape proof (inspect.compare,
maximum surface deviation 0.01 mm both ways, as in the final compare) holds. Items 226, 229 and 235 of the police bundle.
Today check_shape in shape_check.py runs only when the face or edge counts alone differ.
Steps:
1. Read check.py, shape_check.py, shape.py and parity.py. Reproduce the three items: convert up to each item and run
   inspect.compare between the SolidCraft body and Fusion's body from results/<index>.step.
2. If the deviation is 0.01 mm or less, extend the check: when volume or area is outside the relative limit, still run the
   shape proof. Bound it: the bounding box must still match (0.01 mm) and the body count must match. Write the volume
   difference into the report notes, as the count differences are.
3. If the deviation is larger, report the numbers. Do not loosen anything. The item stays a fallback.
Tests first: a case that passes (small volume difference, deviation within the limit), a case that fails (deviation too large),
and a case with a different bounding box. Done: which of 226, 229, 235 convert; the numbers; no other item changes status.
```

### Task 4: Offset curve ends in sketch regions [opus, no dependency]

Why: group C. This task has the most uncertainty.

Prompt:

```text
Goal: make the regions of Sketch23, Sketch26, Sketch4 (2), Sketch35, Sketch43 and Sketch45 of the police bundle match the
areas of the Fusion profiles (items 107, 108, 117, 167, 199, 231, 234).
Facts: items 107 and 108 fail with "no region of sketch Sketch23 has the area 9.63374 mm2". Sketch23 has OffsetCurves and Offset
dimensions of 0.3 mm. Hypothesis (not confirmed): Fusion moves the end of an offset curve by 0.077 mm to meet a touching curve,
and SolidCraft does not. See sketch_offsets.py and sketch_run.py.
Steps:
1. Read-only first: for each of the six sketches, list the regions with sketch.inspect (area_mm2, centroid) and the Fusion
   profile areas from the bundle. Say which sketches have offset curves, trims or fixed splines, and by how much each wanted
   region differs. Write the table to the notes folder.
2. Find the cause per sketch. Confirm or reject the 0.077 mm hypothesis by measuring the curve ends in the bundle against the
   SolidCraft curves.
3. Fix what the converter can fix (for example: end the offset curve at the touching curve as Fusion recorded it, using the
   recorded curve geometry instead of SolidCraft's own offset). Do not guess: the region area must match within 1e-3.
4. If the cause is a SolidCraft limit, write the minimal repro for upstream draft U2 and stop for that sketch.
Tests first: a sketch fixture with an offset curve whose end Fusion moved; the region area must match after the fix.
Done: the items that convert and pass the check; the table of causes; no sketch that works today changes.
```

### Task 5: Delete Face with the whole round chain [sonnet, after task 2]

Why: items 137 and 139. SolidCraft says: "to remove a tangent chain of rounds, select all the round faces. Include face 17".

Prompt:

```text
Goal: convert items 137 (DeleteFace11) and 139 (DeleteFace13). map_delete_face in mappers/face_ops.py sends "grow": false and the
picks only. SolidCraft refuses: face 0 (a cylinder) borders face 17, a cylinder; select all the round faces.
Steps: read face.delete with find_commands (detail: true) (it may have grow, heal and chain options). Find which neighbour faces
Fusion removed (compare the Fusion result in results/<index>.json with the body before). Add the neighbour round faces to the
pick only when SolidCraft names them and the Fusion result agrees; the check must still pass. Do not grow a pick otherwise.
Tests first: fake-server test for the pick growth; a case that must not grow.
Done: which of 137 and 139 convert; the check results.
```

### Task 6: Offset Faces on several bodies [sonnet, after tasks 2 and 5]

Why: item 73 falls back with "the picks lie on more than one body".

Prompt:

```text
Goal: convert item 73 (OffsetFaces1, distance -0.05 mm, faces on more than one body). Today _faces in mappers/face_ops.py
refuses picks on more than one body. Emit one solid.offset_face step per body, with the faces of that body. Keep the feature name
unique per step. Keep the single-body path unchanged. Tests first. Done: item 73 converts and passes the check, or report why not.
```

### Task 7: Extrude with a `sketch_curve` pick [sonnet, after task 1]

Why: items 209 and 210 (Extrude53, Extrude54) record a `sketch_curve` pick (curve c4 of Sketch 208) and no profile.

Prompt:

```text
Goal: convert items 209 and 210. The picks are {kind: sketch_curve, sketch_index: 208, curve_id: c4, point}. Fusion extrudes the
closed region that the curve bounds. Read mappers/extrude.py and picks.resolve_profile. Map a sketch_curve pick to the sketch
region that is bounded by that curve (the region whose boundary holds the curve and whose area matches the Fusion result), and
refuse when more than one region fits. Tests first, including the refusal. Done: items 209 and 210 convert and pass, or report why not.
```

### Task 8: Pick resolver study (group E) [haiku for the read-only table, then sonnet]

Why: 30 items, the largest group, no single cause. The study decides which fixes are worth doing.

Prompt:

```text
Part 1 (read-only, haiku): for each of the 30 items of group E in tasks/todo.md, run the converter up to that item on the new
Body (after task 1) and write one row: the Fusion pick (surface, area, point), the SolidCraft faces at the point (type, area),
and whether the point lies on an edge between two faces. Write the table to the notes folder.
Part 2 (sonnet): from the table, propose resolver rules that are safe (for example: a Fusion NurbsSurface may match a SolidCraft
torus when the area and the bounding box match). For each rule list the items it moves. Implement only a rule that cannot pick the
wrong face: when two faces fit, the pick stays unresolved. Tests first. Done: the table, the rules, and the items that convert.
```

### Task 9: Integration run, compare, docs [sonnet, last]

Prompt:

```text
Merge the task branches into feature/fewer-fallbacks (the user approves nothing beyond that branch; do not touch main).
Run `python -m pytest`. Convert C:\source\personal\fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle into
C:\source\personal\fusion2solidcraft-acceptance\rerun18-fewer-fallbacks\ with the report and the log. Compare the report with
rerun17-import-names item by item: no item may go from converted to fallback, the final compare must be 43 of 43, the
component tree must be root 31 bodies, Supports 12, Window 1, and the fallback import names must stay. Update
docs/acceptance-v1.md (counts, loss table, "Fallbacks by reason") and README.md (new rules). Docs go through the humanizer and ste
skills. Lines stay under 140 characters. Report converted, still falling back and why, and the branch and commit.
```

## Upstream report drafts (not sent)

Each draft needs a minimal repro from Phase 2 before anyone sends it. I wrote them from the messages in the report only.

- **U1. Boolean refusals on a join and a cut.**
  Version 0.61.0. A two-sided extrude join of two profiles on a body (item 112) fails with "SMLib boolean: solidcore:
  SmApiBoolean: topology::brep::p6: no radial sector of the edge takes the new edge use; caused by topology::edge: no radial
  sector lies between the faces". Item 191 gives "boolean::merge::p2::make_faceuse: the radial sector search at a common edge
  found no face use of the other operand". Item 216 gives "SmBrep::Test #71 Point: Edge endpoints within face domain".
  Expected: the join succeeds, or the error names the feature that causes it. Needs: a repro design.
- **U2. Offset curve end in a sketch (only if task 4 confirms it).**
  Fusion moves the end of an offset curve about 0.077 mm to meet a touching curve. SolidCraft keeps the end. A sketch region then
  has a different area. Needs: the Sketch23 curves as a repro.
- **U3. Fillet regression from 0.60.1 to 0.61.0.**
  Fillet1 (item 22) built on 0.60.1 and now fails with "SMLib fillet: the blend failed (status 1001): trim_leaks". Fillet9
  (item 115) gives the same. Expected: the same result as 0.60.1. Needs: the body before item 22 as a repro.
- **U4. Offset faces and shell refusals.**
  "the body built is not a manifold solid, as its input was" (24, 25, 176), "an edge tolerance over 1 mm in SMLib" (85, 172, 173),
  "the face may move in too far" (127), "a blend on a moved face whose section is no circle" (129), "no certified bound" (142).
  These are stated limits. Ask whether any of them is a bug. Needs: one repro for each class.
- **U5. Union of two solids.**
  Items 222 and 224: "smlib_boolean_union_all: stage_failed: merging the other operand into the primary failed: an edge
  where more than two faces meet whose faces do not read in order". Needs: a repro.
- **U6. STEP import fails SMLib's check and blocks later features.**
  The STEP data that Fusion exports for `Body` after item 112 fails SmFace::Test #34 "Face has partially Coincident Edges".
  `body.repair` lowers the failed tests from 5 to 1 and cannot clear test #34. Every later operation on the body is refused
  with "SMLib's check fails it as it was before this feature". Ask for: an operation that accepts an input that fails only
  this test, or a repair for it. The same STEP data also gives the warning marks that the user sees in SolidCraft.
  Needs: the file `results/112.step` as a repro. Task 1 found the source: profile 6 of Sketch25 alone, as a new body,
  fails the same test #34 (see "Task 1 result").
- **U7. `solid.fillet` parameter `edge_radii` has no description.**
  The command text lists the parameter and does not explain it. Ask for the meaning (used by task 2).

## Review

Run 19 (`rerun19-fewer-fallbacks`): 111 converted, 77 fallback, 48 sketches (rerun17: 105, 83, 48). Final compare 43 of 43. Item by
item against rerun17: six items went from fallback to converted (22, 167, 226, 229, 231, 235), none got worse. The component tree
is unchanged (root 31, `Supports` 12, `Window` 1). The code of the fallback and its import names did not change. The suite on the
branch gives 808 passed, 3 skipped (baseline 781 passed, 3 skipped).

- Task 1: blocked. Profile 6 of Sketch25 fails SMLib's check on its own, and Fusion's own body after item 112 fails it too.
  So 16 more items stay refused. Upstream draft U6 needs the profile as a repro.
- Task 2: item 22 converts. Items 26, 97, 115 and 194 are SolidCraft limits (the fillet is larger than the faces allow).
- Task 3: items 226, 229 and 235 convert.
- Task 4: items 167 and 231 convert. The 0.077 mm hypothesis for Sketch23 is confirmed. Items 107 and 108 now resolve their
  profiles, and SolidCraft's emboss refuses them. Upstream draft U2 is not needed. Item 234 comes from the bundle's spline data.
- Tasks 5 and 6: no police item converts, so the code is not merged (branch `ffb/t56`). A Delete Face chain in SolidCraft grows
  far beyond the three faces Fusion removed (items 137, 139). A -0.05 mm offset removes ten times less volume than Fusion's
  (item 73): a candidate for upstream draft U4.
- Task 7: the pick is a sketch text, not a curve. The mapping (branch `ffb/t7`) does not convert item 210 (deviation 0.0107 mm,
  limit 0.01 mm) or item 209 (blocked by task 1's cause). Not merged.
- Task 8: not done. It needed a valid `Body` after item 112.
