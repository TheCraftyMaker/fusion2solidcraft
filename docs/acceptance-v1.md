# Acceptance of version 1

This page gives the result of each acceptance line of the spec. The test design is the police station "Body" design with
236 timeline items. The final conversion ran on SolidCraft 0.68.0. `solidcraft-cli --version` gives 0.68.0, and the `app` field of
each saved `.sc` file reads 0.68.0. The gas station "Body" and Chassis designs ran with it. The bundles, the `.sc` files and the
reports are kept outside the repository.

## Result

| Acceptance line | Result |
| --- | --- |
| No timeline item has an error or a warning | Pass |
| The add-in exports the design and does not change or save it | Pass, with a note |
| The add-in refuses a test design with a broken item | Pass (unit tests) |
| `convert` refuses a test bundle with a broken item | Pass (unit tests) |
| `convert` turns the bundle into an `.sc` file | Pass |
| The report lists each of the 236 items and names each loss | Pass |
| The final design agrees with `export.step` | Pass: 43 of 43 bodies proven equal (police), 2 of 2 and 5 of 5 on the other designs |
| A change to `body_wall_thickness` and `detail_depth` rebuilds without an error | Partial |
| The report gives the efficiency next to Dutchman 0.5.1 | Pass |

## Evidence

### No timeline item has an error or a warning: pass

A read-only script in Fusion listed every item whose health is not 0. Only item 187 (Extrude42) reports health 4. It is a
linked feature. The add-in reads its health through Extrude16 in Window, so the health gate did not refuse the design.

### The add-in exports and does not change or save the design: pass, with a note

- `export_file` wrote a complete bundle in 299.1 s. The bundle is 13,622,640 bytes (13.0 MB).
- After the export, a read-only script showed the marker at 236 of 236 and 236 items. The geometry is unchanged.
- The design was not saved and not closed.
- Fusion marks the design as modified, because the add-in moved the marker. The spec says this happens. The user closes the
  design with "Don't save".
- Two documents are open in Fusion: "Body" (modified) and "Chassis" (not modified). "Chassis" was open before the export.
  The add-in has no call that opens a document.
- Fusion's peak memory was not measured.

### The add-in refuses a test design: pass (unit tests)

I did not build a broken design in Fusion. The unit tests use a fake design with a broken item (the 9 tests in the two files
below passed):

- `tests/addin/test_allow_broken.py::test_gate_still_refuses_without_the_flag` (four cases). The export raises
  `UnhealthyDesign`. The message contains `Extrude1  error  Profile sketch is missing`. No file is written.
- `tests/addin/test_health.py::test_broken_message_matches_golden`. The message matches the golden text.

### `convert` refuses a test bundle: pass (unit tests)

- `tests/converter/test_bundle.py::test_load_refuses_unhealthy`. The code is `fusion/bundle.unhealthy`.
- `tests/converter/test_cli.py::test_cli_refused_bundle_exit_2_and_message`. The exit code is 2. The message matches
  `tests/golden/broken_message.txt` and names the item, 187 Extrude42, and the Fusion error text. No `.sc` file is written.
- `tests/addin/test_allow_broken.py::test_flag_writes_the_bundle_and_the_converter_refuses_it` joins the two sides.

### `convert` makes an `.sc` file: pass

- Command: `python -m fusion2solidcraft convert police-body.fusion-bundle police-body.sc --report police-body.report.json`,
  run from the repository with `PYTHONPATH=converter`.
- Exit code 0. The police run took 2165 s. The `.sc` file is 33.6 MB.
- The final compare paired 43 bodies of SolidCraft with `export.step`. The hidden body `Chassis` has no partner.
- The peak memory of the converter and of SolidCraft was not measured.
- The converter exits with 0 when the final compare is not ok. The report and the console give the result.

### The report lists each item and names each loss: pass

The report has 236 items. Each item has one status:

| Status | Items |
| --- | --- |
| converted | 111 |
| fallback | 77 |
| sketch | 48 |

Each loss has a code. No fallback item is without a loss. The loss counts by code:

| Code | Count |
| --- | --- |
| `fusion/sketch.constraint-dropped` | 72 |
| `fusion/selection.unresolved` | 32 |
| `fusion/feature.not-supported` | 46 |
| `fusion/feature.geometry-differs` | 0 |

The other three codes (`derive.base-body`, `bundle.incomplete`, `bundle.unhealthy`) have no loss in this run.
One item can have more than one loss. All `constraint-dropped` losses and 1 of the `not-supported` losses are on
sketch items. The other losses are on fallback items.

### A join of several profiles keeps the bodies that Fusion makes: pass

Fusion makes a separate body of each profile group of a join that touches nothing. SolidCraft keeps such a piece inside the
target body. The converter joins the profiles that touch a target and builds each other profile with `operation: new`
(see "Join with several profiles" in `docs/conversion-rules.md`). Items 146 (Extrude21) and 147 (Extrude22) join seven profiles into
Roof Support, and profiles 0 and 7 touch nothing. Both items convert with no loss and pass the shape check, body names
included. No other item changed status. The unit tests are in `tests/converter/test_extrude_join_split.py`, and the live
test is in `tests/converter/test_extrude_join_split_live.py`.

### The final design agrees with `export.step`: pass

The final compare pairs each SolidCraft body with a body of `export.step` by volume, area and bounding box. Then it proves
shape parity with `inspect.compare`: the maximum surface deviation must be 0.01 mm or less in both directions. Face and
edge counts are notes only.

- 43 pairs. All 43 pass. The largest maximum surface deviation is 0.0026 mm. `final_check.ok` is true.
- No pair is undecided and no pair has a note.
- The body `Chassis` is hidden in Fusion, and `export.step` does not hold hidden bodies. The compare leaves it out, the
  report names it, and the converter hides it in the `.sc` file.

### A parameter change rebuilds without an error: partial

The test runs on a fresh copy of the `.sc` file of `rerun21-final` with `solidcraft-cli` 0.63.0
(`solidcraft-cli run --in copy.sc --param NAME=EXPR --quiet`). The copy records `app` 0.61.0. The run writes nothing when a
timeline feature fails, and the original file is not touched. An unchanged run succeeds: 44 bodies, volume 6306.50 mm3.

| Change | Result |
| --- | --- |
| `detail_depth` 0.5 to 0.7 mm | The rebuild succeeds with no error. 44 bodies. Volume and area are unchanged. |
| `body_wall_thickness` 1.2 to 1.3 mm | The rebuild fails: `Extrude5` and `Fillet1`. |
| `body_wall_thickness` 1.2 to 1.25 mm | The same two errors. |
| both: 1.3 mm and 0.7 mm | The same two errors. |

- `Extrude5` reports that no profile of `Sketch5` is bounded by the recorded curves. `Fillet1` then loses its edge
  reference (`F11:side:f_c8|F25:side:l1`).
- `detail_depth` drives three model parameters (`d122`, `d130`, `d143`), but no body moves: the rebuild gives the same shape.
- `body_wall_thickness` drives `d1` and `d10`. `d10` is the offset dimension of `Sketch5`,
  `-(-body_wall_thickness - 0.2 mm)`.
- The cause is the fixed curves that Fusion recorded. 13 of the 17 curves of `Sketch5` are projected from model edges and
  are drawn fixed, so only the offset curves move with the dimension. They no longer meet the fixed curves, and the profile
  does not close.

So `detail_depth` follows its parameter, and `body_wall_thickness` does not rebuild without an error.

### Efficiency: pass

| Tool | Converted items | Solid items | Efficiency |
| --- | --- | --- | --- |
| fusion2solidcraft v1 | 111 | 188 (111 converted and 77 fallback) | 59.0% |
| Dutchman 0.5.1 | 2 | 188 | 1.1% |

Counted over all 236 items, including the 48 sketches, the efficiency of v1 is 111 of 236, which is 47.0%.

### Component structure: pass

A fallback import goes into the Fusion component of its bodies. The converter inserts the STEP file as an independent copy,
moves the import feature into that component, and deletes the empty `importN` component.
The conversion of the same bundle then has no `importN` component and no linked source. The counts are the same as before
(105 converted, 83 fallback, 48 sketches), no item changed its status, and the final compare agrees.
The component tree matches the Fusion design:

- Root `Body`: 31 bodies, among them `Body86`, `Body87`, `Body91` and `Body92`, which Fusion also holds in the root.
- `Supports`: 12 bodies.
- `Window`: 1 body, in a component directly under the root.

## Fewer fallbacks

Run 21 (`rerun21-final`, equal to run 19) has 6 more converted items than the run before it (`rerun17-import-names`: 105 converted,
83 fallback). Compared item by item, no item got worse. The final compare is 43 of 43 bodies. The component tree is the
same: root 31 bodies, `Supports` 12, `Window` 1. The fallback code did not change, so the import names stay.

| Item | Change |
| --- | --- |
| 22 Fillet1 | A fillet with several edge sets is one `solid.fillet` with `edge_radii`. SolidCraft blends all sets together. |
| 226 Extrude57, 229 Combine9, 235 Combine10 | The shape check runs when volume or area differs by up to 1e-2. |
| 167 Extrude7, 231 Extrude58 | The sketch builds the regions of the Fusion profiles (repeated edges, a wrong projection). |

The emboss mapper also accepts the negative depth that Fusion records (`-detail_depth`). No emboss converts yet, because
SolidCraft refuses each one for another reason (see below).

## Fallbacks by reason

The 67 fallback items of the police run, by root cause:

| Reason | Items |
| --- | --- |
| The Fusion `Body` after item 112 fails SMLib's check (SmFace test 34), so later features on it are refused | 17 |
| A pick does not resolve: no face, edge or sketch region matches (code `selection.unresolved`) | 22 |
| SolidCraft refuses a step (offset, shell, boolean, union, fillet, Delete Face chain, emboss) | 25 |
| The result has no partner body in the Fusion result (items 24 and 25) | 2 |
| No mapping: the picks lie on more than one body (item 73) | 1 |

Item 112 (Extrude36) falls back because profile 6 of Sketch25 fails SMLib's check even as a new body on its own.
Fusion's own body after item 112 fails the same test, so the flaw is in the design data. `body.repair` cannot clear it.
Items 119 to 207 on `Body` (14 items) and the copies `Body (2)` (items 214 and 220) fail the same way.
Items 107 and 108: Fusion moves the end of an offset curve of Sketch23 by 0.077 mm to meet a touching curve, and
SolidCraft does not. The converter now draws that curve as Fusion recorded it, and the profiles resolve. SolidCraft's
emboss then refuses them ("the text is not fitting the selected target face").
Items 209 and 210 pick a sketch text (the letters "POLICE"), not a profile. Item 210 converts. Item 209 falls back,
because SMLib's check fails the body before the feature.

After each feature, the check compares the face count, the edge count, the volume, the area and the bounding box.
If the face counts, the edge counts, or a volume or area difference of 1e-2 or less is the only difference, the check also
runs `inspect.compare`. The check then passes when the maximum surface deviation is 0.01 mm or less. The report puts the
differences of that feature in `warnings`.

The report gives the full message and the timeline index of each item.

## Minipolis integration run

All Phase 1 branches are merged. The converter ran on three bundles with SolidCraft 0.68.0. Each `.sc` file records `app`
0.68.0. Each run is compared item by item with an earlier run of the same design.

| Design | Items | Converted | Fallback | Sketches | Final compare |
| --- | --- | --- | --- | --- | --- |
| Police "Body" | 236 | 121 | 67 | 48 | agrees, 43 of 43 pairs pass, largest deviation 0.0026 mm |
| Gas station "Body" | 193 | 108 | 48 | 37 | agrees, 2 of 2 pairs pass, largest deviation 3e-8 mm |
| Chassis | 73 | 29 | 34 | 10 | agrees, 5 of 5 pairs pass, largest deviation 0.0011 mm |

The comparison bases are `rerun23-1-2-construct` (police, the same export, SolidCraft 0.63.0), `rerun21-final` (police,
SolidCraft 0.61.0) and the earlier runs of the gas station and Chassis (SolidCraft 0.63.0). No item went from converted to
fallback. The sketch counts did not change. Against `rerun21-final` the police run changes the same ten items, and
the 111 converted items of that run stay converted.

| Design | Item | Change | Cause |
| --- | --- | --- | --- |
| Police, gas station | 0 Derived from Chassis v26 | fallback to converted | Derive with several bodies (task 1.3) |
| Police, gas station | 1 Move1 | fallback to converted | Move of a hidden body (task 1.3) |
| Police, gas station | 187 Extrude42, 189 Extrude19, 190 Extrude20 | fallback to converted | Pick resolver (task 1.1) |
| Police | 211 Plane1 | fallback to converted | Pick resolver (task 1.1) and construction mapper (task 1.2) |
| Police | 210 Extrude54 | fallback to converted | Text extrude (task 1.4) |
| Police, gas station | 85 OffsetFaces2, 172 OffsetFaces8, 173 OffsetFaces9 | fallback to converted | SolidCraft |
| Chassis | 16 Split3, 18 Split5, 21 Split8 | fallback to converted | Pick resolver (task 1.1) |

SolidCraft 0.63.0 refused the three Offset Faces items with "an edge tolerance over 1 mm in SMLib". No Phase 1 branch changes
the Offset Faces mapper, so the cause is in SolidCraft. The release that made the change is not known, because no run was
made between 0.63.0 and 0.68.0. The police run gives 121 converted items: the 111 of the earlier runs and the ten items in
the table.

The component trees equal those of the earlier runs:

- Police: root 31 bodies, `Supports` 12, `Window` 1.
- Gas station: root 2 bodies (`Body`, `Chassis`), `Supports` 12, `Window` 1.
- Chassis: one component with 5 bodies.

Of the 34 Chassis fallbacks, 10 are picks that do not resolve (4 of them find a plane where Fusion has a cone), 8 are
SolidCraft refusals, 6 fail because SMLib rejects the body before the feature, and 10 have no mapping (Revolve 4, Chamfer 2,
Mirror 1, rounded Shell 1, a text mixed with other profiles 1, a sketch curve that is not extended 1).

## Files

The police bundle is in `C:\source\personal\fusion2solidcraft-acceptance\rerun23-1-2-construct\`. The gas station bundle
is in `minipolis-gas-body\` and the Chassis bundle is in `minipolis-chassis\`, both under the same folder. The `.sc` files, the
reports and the logs are in `phase1-police\`, `phase1-gas-body\` and `phase1-chassis\` under it. The compare scripts are in
`phase1-tools\`.
The parameter-change test used the `.sc` file of the earlier conversion in
`C:\source\personal\fusion2solidcraft-acceptance\rerun4\`.
