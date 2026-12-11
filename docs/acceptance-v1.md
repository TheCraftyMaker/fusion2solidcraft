# Acceptance of version 1

This page gives the result of each acceptance line of the spec. The test design is the police station "Body" design with
236 timeline items. The conversion ran on SolidCraft 0.61.0. The bundle, the `.sc` file and the report are kept outside
the repository.

## Result

| Acceptance line | Result |
| --- | --- |
| No timeline item has an error or a warning | Pass |
| The add-in exports the design and does not change or save it | Pass, with a note |
| The add-in refuses a test design with a broken item | Pass (unit tests) |
| `convert` refuses a test bundle with a broken item | Pass (unit tests) |
| `convert` turns the bundle into an `.sc` file | Pass |
| The report lists each of the 236 items and names each loss | Pass |
| The final design agrees with `export.step` | Pass: 43 of 43 bodies proven equal |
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
- Exit code 0. Time 344 s. The `.sc` file is 33,403,124 bytes.
- The final compare paired 43 bodies of SolidCraft with `export.step`. The hidden body `Chassis` has no partner.
- The peak memory of the converter and of SolidCraft was not measured.
- The converter exits with 0 when the final compare is not ok. The report and the console give the result.

### The report lists each item and names each loss: pass

The report has 236 items. Each item has one status:

| Status | Items |
| --- | --- |
| converted | 105 |
| fallback | 83 |
| sketch | 48 |

Each loss has a code. No fallback item is without a loss. The loss counts by code:

| Code | Count |
| --- | --- |
| `fusion/sketch.constraint-dropped` | 71 |
| `fusion/selection.unresolved` | 38 |
| `fusion/feature.not-supported` | 43 |
| `fusion/feature.geometry-differs` | 3 |

The other three codes (`derive.base-body`, `bundle.incomplete`, `bundle.unhealthy`) have no loss in this run.
One item can have more than one loss. All `constraint-dropped` losses and 1 of the `not-supported` losses are on
sketch items. The other losses are on fallback items.

### A join of several profiles keeps the bodies that Fusion makes: pass

Fusion makes a separate body of each profile group of a join that touches nothing. SolidCraft keeps such a piece inside the
target body. The converter joins the profiles that touch a target and builds each other profile with `operation: new`
(see "Join with several profiles" in the README). Items 146 (Extrude21) and 147 (Extrude22) join seven profiles into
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

I opened a copy of the `.sc` file of the `rerun4` conversion in SolidCraft and changed both parameters in one batch with
`coalesce_parameters: true`. This test has not been repeated on the 0.60.1 output.

- `body_wall_thickness` 1.2 to 1.6 and `detail_depth` 0.5 to 0.7: SolidCraft refused the change. The message is:
  sketch `Sketch2`: the new values would flip the sketch over (k16 would change orientation). Nothing was changed.
- `body_wall_thickness` 1.2 to 1.3 and `detail_depth` 0.5 to 0.7: the rebuild succeeded with no error (157 features
  recomputed, 48 bodies before and after). I set both values back with the same kind of batch. The parameter list shows
  1.2 mm and 0.5 mm again.
- Neither change moved a body. `detail_depth` is used by nothing. `body_wall_thickness` drives only the sketch dimension
  `d1`. The values in the features that look like a detail depth (`d56`, `d57`, `d58`) are plain numbers.

So the rebuild has no error, but the two parameters do not drive the geometry, and a larger wall thickness is refused.

### Efficiency: pass

| Tool | Converted items | Solid items | Efficiency |
| --- | --- | --- | --- |
| fusion2solidcraft v1 | 105 | 188 (105 converted and 83 fallback) | 55.9% |
| Dutchman 0.5.1 | 2 | 188 | 1.1% |

Counted over all 236 items, including the 48 sketches, the efficiency of v1 is 105 of 236, which is 44.5%.

### Component structure: pass

A fallback import goes into the Fusion component of its bodies. The converter inserts the STEP file as an independent copy,
moves the import feature into that component, and deletes the empty `importN` component.
The conversion of the same bundle then has no `importN` component and no linked source. The counts are the same as before
(105 converted, 83 fallback, 48 sketches), no item changed its status, and the final compare agrees.
The component tree matches the Fusion design:

- Root `Body`: 31 bodies, among them `Body86`, `Body87`, `Body91` and `Body92`, which Fusion also holds in the root.
- `Supports`: 12 bodies.
- `Window`: 1 body, in a component directly under the root.

## Fallbacks by reason

The 83 fallback items, grouped by the first loss of each item:

| Reason | Items |
| --- | --- |
| SolidCraft refused the step (kernel error such as offset, fillet, boolean or shell, or an input error) | 37 |
| A face or edge pick did not resolve (the area, length or surface type differs from the Fusion pick) | 30 |
| No region of the sketch has the area of the Fusion profile | 7 |
| The feature failed its check (a body has no partner, or the body count differs) | 3 |
| The extrude records no profile | 2 |
| The derive source could not be imported as the recorded bodies, item 0 | 1 |
| The body `Chassis` is not in SolidCraft, item 1 | 1 |
| The picks lie on more than one body, item 73 | 1 |
| The plane is not an offset plane, item 211 | 1 |

After each feature, the check compares the face count, the edge count, the volume, the area and the bounding box.
If only the face or edge counts are different, the check also runs `inspect.compare`. The check then passes when the
maximum surface deviation is 0.01 mm or less. The report puts the count differences of that feature in `warnings`.

The report gives the full message and the timeline index of each item.

## Files

The bundle is in `C:\source\personal\fusion2solidcraft-acceptance\rerun2\`. The `.sc` file, the report and the log
are in `C:\source\personal\fusion2solidcraft-acceptance\rerun15-join-split\`.
The parameter-change test used the `.sc` file of the earlier conversion in
`C:\source\personal\fusion2solidcraft-acceptance\rerun4\`.
