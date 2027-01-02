# Test corpus

The police station "Body" design uses 51 of the 178 rows of `docs/coverage.md`. The corpus below covers the other rows.
It also keeps the Minipolis designs as the main acceptance test.

## Rules

- Each test design is small and has one feature family. Its name is the family, for example `revolve`.
- A script builds each design through the Fusion API. The repository already has this: `tests/fixtures/scripts/make_*.py`
  builds a design in a new document, the add-in exports it to `tests/fixtures/bundles/<name>.fusion-bundle`, and the
  script closes the document without saving it. `tests/fixtures/export_all.py` runs all scripts.
- The user runs the scripts in Fusion. The scripts never open, change or save an existing design.
- A script uses user parameters for its main sizes, so the corpus also tests the parameter links.
- Each bundle stays under 100 KB, so it can go into the repository. Today's 16 fixture bundles are 9 KB to 33 KB.
- A third-party design goes into the corpus only when its licence allows it. Its bundle stays outside the repository
  unless the licence allows redistribution.

## Minipolis designs

| Design | Bundle | Status |
| --- | --- | --- |
| Police station "Body" | `fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle` | Converted in run 21 |
| Chassis (the derive source of "Body") | inside the police bundle as `derived/` STEP | Not exported on its own |
| The other Minipolis designs | none | The user exports them (task 1.7) |

## New test designs

Each row is one script. "Rows" names the rows of `docs/coverage.md` that the design covers.

| Script | Contents | Rows |
| --- | --- | --- |
| `make_revolve` | Revolves: one side, two sides, symmetric, full, to a plane; axis from a sketch line, an edge, an origin axis | Revolve |
| `make_sweep` | Sweeps: both orientations, twist, taper | Sweep |
| `make_sweep_path` | Sweeps along a path of two sketches, of a body edge or on both sides of the profile; a face profile; a cut | Sweep |
| `make_sweep_rail` | Sweeps with a guide rail: scale, stretch and no scaling | Sweep |
| `make_sweep_fallback` | Sweeps over part of the path, with a taper of a square, and as a surface | Sweep |
| `make_sweep_guide` | A sweep with a guide surface | Sweep |
| `make_loft` | Lofts: two and three sections, rails, a centerline, a point section, tangent end conditions | Loft |
| `make_hole` | Holes: simple, counterbore, countersink; blind, flat, through all, to a plane and to a face | Hole |
| `make_hole_place` | Holes at sketch points, a circle centre, an edge, offsets from edges, and with a turned direction | Hole |
| `make_hole_tap` | Tapped holes: metric and inch, a shorter thread, left hand; a clearance hole | Hole |
| `make_hole_modeled` | A tapped hole with a modeled thread | Hole |
| `make_thread` | Cosmetic external threads: full length and a length from each end, metric, inch and BSP, two faces | Thread |
| `make_thread_internal` | Cosmetic internal threads: a through bore and blind bores with a length | Thread |
| `make_thread_modeled` | A modeled external thread | Thread |
| `make_thread_modeled_bore` | A modeled internal thread | Thread |
| `make_chamfer` | Chamfers: equal distance, two distances, distance and angle, a tangent chain | Chamfer |
| `make_pattern` | Rectangular, circular and path patterns of features and of bodies; a skipped instance | Patterns |
| `make_pattern_options` | Negative, symmetric and partial patterns; a path with a flip, a start point or a turn | Patterns |
| `make_mirror` | Mirrors of a feature and of bodies, about a construction plane, an origin plane and a body face | Mirror |
| `make_extrude_to` | Extrudes to a face, a plane, a vertex and a body; starts from a face and a plane, with offsets | Extrude |
| `make_extrude_taper` | Tapered extrudes: both signs, two sides, symmetric, with a start offset, as a cut | Extrude |
| `make_extrude_thin` | Thin extrudes: each wall location, closed and open profiles, two sides, join and cut | Extrude |
| `make_extrude_other` | Surface extrudes; several sketches; a text with a circle; a new component | Extrude |
| `make_primitives` | Pipes along a sketch path: solid, hollow and a cut | Pipe |
| `make_rib` | Ribs, one for each case: next face, depth, chain, curve, one side, round post, another body in the way | Rib |
| `make_web` | Webs, one for each case: extended or not, depth, crossing lines, chains, oblique and round walls | Web |
| `make_boss` | Plastic bosses, one for each case. They need the Fusion Design Extension, and no bundle exists yet | Boss |
| `make_face_tools` | Draft from a fixed plane and a parting line; uniform and non-uniform scale; split face; replace face | Draft, Scale, faces |
| `make_fillet_options` | Variable, chord-length, G2 and setback fillets; a full round; a rule fillet | Fillet |
| `make_shell_options` | Shell with inside, outside and both thicknesses; a rounded shell | Shell |
| `make_surfaces` | Surface extrude, patch, stitch, unstitch, trim, untrim, extend, ruled, offset, thicken, boundary fill | Surfaces |
| `make_sheet_metal` | A rule, a base flange, edge flanges, a hem, unfold and refold, a flat pattern | Sheet metal |
| `make_construction` | Planes, axes and points by each `setBy*` method, with a sketch or a feature on each | Construction |
| `make_sketch_splines` | A closed spline; a fitted spline that is smooth to a line; a conic | Sketch entities |
| `make_sketch_text` | Texts in a turned box, flipped, in a box drawn downwards, above and below an arc, on a line, in two lines, on a vertical plane | Sketch entities |
| `make_sketch_3d` | Lines and a spline that leave the sketch plane | Sketch entities |
| `make_sketch_patterns` | Rectangular patterns by spacing and by extent, circular patterns, a polygon | Constraints |
| `make_sketch_dimensions` | Points constraints; ellipse, concentric, tangent, linear diameter and driven dimensions | Constraints |
| `make_sketch_surface` | Constraints and dimensions from lines and points to an origin plane and to a body face | Constraints |
| `make_parameters` | User parameters with comments, a text parameter, formula expressions in sketch dimensions | Parameters |
| `make_timeline` | Timeline groups, a suppressed feature, a suppressed sketch, the marker before the end | Timeline |
| `make_assembly` | Nested components, a grounded component, joints of each type with limits, joint origins, a rigid group | Assembly |
| `make_appearance` | Materials and appearances on bodies, faces and components | Appearances |
| `make_configuration` | A configured design with parameter, suppress and appearance columns | Configurations |

The existing 15 scripts stay. `make_fillet` and `make_shell` keep their names. The new option scripts sit next to them.

## Public sample designs

Fusion shows sample designs in its Data Panel, and the Autodesk Online Gallery has shared designs. Their licences differ
and are often not stated. Task 4.1 checks the licence of each one before it is used. Nothing is downloaded without the
user's approval. The self-made scripts above come first, because they have no licence question and are small.

## How the corpus runs

1. **Export (in Fusion, by the user).** Run `tests/fixtures/export_all.py` through the Fusion script tool. Give `only` to
   make some scripts. The output goes to `tests/fixtures/bundles/`. This is the only step that needs Fusion.
   Call `main` from the `export_all.py` file of the worktree that you want to test. It loads the runner, the support
   module, the fixtures and the add-in from that worktree, whatever other worktrees left on `sys.path` or in `sys.modules`.
   It stops with an error when a module comes from another folder. It puts `sys.path` and `sys.modules` back at the end.
2. **Unit layer (no Fusion, no SolidCraft).** The tests in `tests/addin` run each new reader against fake Fusion objects.
   The tests in `tests/converter` run each mapper with the fake MCP server and check the steps it sends.
3. **Live layer (needs `solidcraft-cli`).** The test `tests/corpus/test_corpus_live.py` converts each bundle. It
   compares the report with `tests/corpus/expected.json`: the status of each timeline item and `final_check.ok`.
   The final compare already proves each body within 0.01 mm of `export.step`. The test is marked `solidcraft`.
   To add a bundle, run `python tests/corpus/corpus_run.py <name>`. It prints the entry for `expected.json`.
   Check each status by hand before you keep it.
4. **Coverage count.** The script `python tests/corpus/coverage_count.py` reads `expected.json` and the status cells of
   `docs/coverage.md`. It prints the count per status. It fails when a row says `done` and no corpus item proves it,
   or when the summary table of `docs/coverage.md` does not match its rows.
   Each row of `docs/coverage.md` has an id in its first column. Each bundle of `expected.json` has a `proves` object.
   It maps a row id to the timeline items that exercise the row. An item proves a row only when its status is `converted`,
   `sketch` or `suppressed`. The value `"final"` names the whole design: its final check must pass.
   The status `sketch` does not show a refused constraint. Thus the live test also fails when a sketch that proves a row has a
   loss. The entry lists the expected losses in `allowed_losses`, and the count of the degrees of freedom is always allowed.
   A proof shows that the family of the row converts. It does not show each option that the row lists.
   A bundle that the converter refuses is listed under `refused`, with its code and the rows it proves.
5. **Minipolis acceptance.** The police bundle and the other Minipolis bundles run as today, outside the repository, with
   an item-by-item compare to the last accepted report. An item must not go from converted to fallback.

## Continuous integration without Fusion

Layers 2 and 4 need only Python. They run in CI on every change. Layer 3 needs `solidcraft-cli`. It runs on a computer
that has SolidCraft, or in CI when task 4.1 finds that the SolidCraft terms allow it. The bundles are in the repository,
so CI never needs Fusion.
