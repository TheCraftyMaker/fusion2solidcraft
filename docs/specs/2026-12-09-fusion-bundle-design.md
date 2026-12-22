# Fusion to SolidCraft through a Fusion bundle: design

## Intent

Convert Autodesk Fusion designs to SolidCraft with their feature history, so the result stays editable.
The first users are the Minipolis models in the HexFold project. The tool must work on more models later,
and it can be published.

Dutchman converts `.f3d` files through cadmpeg. On the police station "Body" design, Dutchman 0.5.1 makes 2 of the
188 solid timeline items editable. Its SolidCraft writer stops the editable history at the first feature that it cannot
map, and it imports the rest of the design as one body (research report, M3). This design reads the history from Fusion
itself, through the Fusion API, and builds each feature with a SolidCraft command.

## Goals

- A Fusion add-in exports the open design to a `.fusion-bundle` file.
- A Python converter, `fusion2solidcraft`, builds the design in SolidCraft from the bundle, one feature at a time.
- Each Fusion feature that the converter can map becomes an editable SolidCraft feature, with parameter expressions
  in each field that has one in Fusion.
- The converter checks each feature against Fusion's result for that feature. If the check fails, or if the converter
  cannot map the feature, it imports Fusion's bodies for that feature, records a named loss and continues with the
  next feature.
- Version 1 converts the "Body" design of the Minipolis police station with editable history.

## Non-goals

- Assemblies with joints. The Minipolis designs that were inspected have no joints.
- Drawings, CAM, simulation, rendering and appearances other than body color.
- An export that runs without Fusion. The add-in needs a running, signed-in Fusion. The conversion of a bundle does not.
- A change to cadmpeg or Dutchman. A Dutchman reader for the bundle can come later.
- A walk of a whole Fusion project with Derive links between converted designs. Version 1 converts one design.

## Anti-goals

- **Silent geometry change.** A converted feature that gives a different shape than Fusion is worse than a loss.
  The converter keeps a feature only when its check passes (see "Check").
- **Changes to the user's design.** The add-in must not save the design or leave it in a changed state.
- **Repair of a broken design.** The add-in and the converter do not repair a design and do not work around a broken
  timeline item. They report it to the user.
- **Data that goes off the machine.** The add-in and the converter work offline on local files. Nothing is sent
  anywhere unless the user does it.

## Constraints

- **Fusion must compute the design.** The add-in reads what Fusion computed. Fusion holds 4 GB of private memory with
  the police station "Body" design open (research report, M4). The add-in must show progress, and the user must be
  able to stop it.
- **Picks need a rollback.** For 96 of the 236 items, the Fusion API gives the picked bodies, faces and edges only
  when the timeline marker is before the feature (research report, M5). Thus the add-in moves the timeline marker.
  It does not save the design, and it puts the marker back at the end. The cost of the rollback is not measured
  yet. Task 1 of the plan measures it, and the plan stops if the cost is too high.
- **SolidCraft session.** The converter starts `solidcraft-cli mcp --headless` and talks to it over stdio with
  JSON-RPC. One session builds the whole design. `batch` runs the steps of one feature as one unit, and
  `edit.checkpoint` and `edit.restore_checkpoint` undo a feature that fails. With `--connect`, the converter uses the
  SolidCraft app, so the user can watch the build.
- **SolidCraft version.** SolidCraft 0.60.1 is the floor. The converter reads `solidcraft-cli --version` when it
  opens a session and refuses an older version with a message that names 0.60.1. The shape compare needs
  `inspect.compare`.
- **SolidCraft coverage.** SolidCraft has a command for each feature type in the inventory (research report,
  section 1). `solidcraft-cli script` refuses designs with nested components (issue 886). The converter does not use
  `script`.
- **Fusion add-in platform.** The add-in is written in Python, the default language for Fusion add-ins, with only the
  Python standard library.
- **Converter platform.** The converter is Python 3.9 or newer with only the standard library. It has its own small
  MCP client. Python 3.9.13 is installed on the reference machine.
- **Machine.** The reference machine has 16 GB of RAM and 8 logical CPUs. Fusion, the add-in, SolidCraft and the
  converter must not need more. SolidCraft and `solidcraft-cli` 0.60.1 are in `C:\Program Files\SolidCraft`.

## Feature inventory (version 1 scope)

The scope comes from the police station "Body" design (HexFold > Minipolis > 02 - Police Station, version 13).
A read-only Fusion API script counted these items. The SolidCraft command column comes from the research report.

| Fusion timeline item | Count | SolidCraft command |
|---|---:|---|
| Extrude (distance extent, one-sided or two-sided, join, cut, new body) | 77 | `solid.extrude` |
| Sketch | 48 | `sketch.*` |
| Remove | 24 | Remove feature |
| Split Body | 20 | `solid.split_body` |
| Offset Faces (Press Pull) | 17 | `solid.offset_face` |
| Delete Face | 13 | `face.delete` |
| Fillet | 11 | `solid.fillet` |
| Emboss | 10 | `solid.emboss` |
| Combine (join, cut) | 7 | `solid.combine` |
| Move | 2 | `solid.move` |
| Shell | 2 | `solid.shell` |
| Occurrence | 2 | component and occurrence |
| Derive (from the "Chassis" design) | 1 | STEP import |
| Construction Plane | 1 | `construct.plane.*` |
| Copy/Paste Body | 1 | `solid.move` with copy |

Sketch content in the same design:

- **Curves:** 2,262 lines, 122 arcs, 38 elliptical arcs, 17 circles, 2 control-point splines and 1 text.
  1,623 curves are projected or reference geometry.
- **Constraints:** symmetry 209, coincident 183, perpendicular 102, offset 49, horizontal 32, vertical 27,
  midpoint 24, collinear 23, parallel 22, tangent 19, concentric 8, rectangular pattern 1.
- **Dimensions:** 48 offset-curve dimensions, 41 offset dimensions, 6 linear and 2 diameter.
- **Not fully constrained:** 36 of the 48 sketches.
- **Parameters:** 2 user parameters (`body_wall_thickness`, `detail_depth`) and 444 parameters in total.
- **Linked feature:** Extrude42 (timeline index 187) in the component "Body" is the view of Extrude16 in the component
  "Window". It reports health state 4 with the marker at the end, and the API cannot read its operation or picks.
  The add-in reads its health, properties, picks and result bodies from the linked feature (`linkedFeatures`) and
  writes `linked_from` in its feature record.
- **Unread profiles:** 15 extrudes gave `InternalValidationError` on `profile` without a rollback (research report, M5).

The Gas Station folder holds a second "Body" design (version 58). Its inventory can widen the scope
before version 2.

## Approaches

- **A. Fusion add-in writes a bundle. A new Dutchman reader maps it to CADIR.** This reuses Dutchman's writer and
  verification. But Dutchman's writer stops the editable history at the first feature that it cannot map, so one
  failure anywhere ends the history. It is also 12k to 20k lines of Rust, and Rust is not installed.
- **A2. Fusion add-in writes a bundle. A Python converter builds SolidCraft from it.** The bundle is the same as in A.
  The converter checks each feature and replaces only a failed feature with Fusion's bodies. The research report
  estimates 5k to 8k lines of Python.
- **B. Fusion add-in writes SolidCraft command scripts directly.** This has no bundle, so a conversion cannot run
  again without Fusion, and it has no check per feature.
- **C. Fix cadmpeg's `.f3d` decode, or the Dutchman and cadmpeg blockers upstream.** This needs no Fusion at
  conversion time. But the number of blockers is unknown until each one is removed (research report, section 3).

The user first picked A, then picked A2 after the research report.

## Decisions

These were decided with the user:

- **Approach A2** (above).
- **The exporter is a new Fusion add-in in the user's own repository.** It does not extend an export add-in that
  exists now.
- **Emboss is in version 1.**
- **A design with errors is repaired first.** The add-in exports only a design whose timeline items all compute
  without an error or a warning. The add-in and the converter report each broken item to the user who started the
  export or the conversion. They do not repair the design, and they do not work around a broken item. The user repairs
  the design in Fusion.
- **The acceptance result can be partial.** Version 1 is done when the final geometry agrees with `export.step` and
  each item that did not convert has a named loss.
- **A script makes the test fixtures.** A Fusion script builds each small test design, and the add-in exports it.
  No design from the user's account goes into a repository.
- **The timeline marker can move during tests and the acceptance run.** The design is never saved. The marker goes
  back at the end, and the design is closed without saving.

These are the author's calls, and the user can change them:

- **One repository.** `C:\source\personal\fusion2solidcraft`, MIT, with `addin/`, `converter/` and `tests/`.
  The bundle schema files are package data of the converter, in `converter/fusion2solidcraft/schema/`, so an
  installed converter finds them. The add-in tests check the add-in output against the same files.
- **Format name:** `fusion-bundle/1`. The file extension is `.fusion-bundle`, with `.fusionbundle` as an alias for
  tools that cannot register a hyphen.
- **The bundle is close to the Fusion API object model.** The add-in records what the API gives, with API names and
  units (centimeters, radians). The converter does all conversion to SolidCraft, in millimeters and degrees.
  Reason: the converter can change mappings without new exports, and the add-in stays small.
- **The converter talks MCP to SolidCraft** through its own stdio client, not through command scripts. Reason: a
  script run stops at the first failed step, and the converter must continue after a failed feature.
- **Derive imports the source's final geometry** as a STEP body, with the loss `fusion/derive.base-body`. A linked
  design (`component.insert_design`) comes with the project walk after version 1.
- **The offset constraint maps to `sketch.offset`,** which keeps an editable offset dimension (research report,
  section 1, note 1).
- **A Fusion spike comes first.** Before the bundle schema is fixed, a script on the police station design measures:
  the rollback time per feature, whether entity tokens stay the same when the marker moves, the time and size of a
  STEP export of the bodies after a feature, and whether the 15 unread profiles read after a rollback.
  The results are in `docs/spike.md` and set the snapshot plan (see "Spike results").
- **Dutchman upstream:** no issue or pull request. Drafts of issues for the Dutchman blockers are a follow-up, and
  nothing is posted without the user's approval.

## Bundle format: `fusion-bundle/1`

A ZIP file. The converter reads stored and deflated members in memory and does not extract them.
It refuses a member over 32 MiB, more than 256 MiB expanded and more than 4,096 members.

```text
manifest.json                 format, versions, units, root design, member list with SHA-256 per member
designs/<design-id>/
  timeline.json               ordered timeline items: index, name, type, health, health message, suppressed,
                              group
  features/<index>.json       one file per feature: the API properties of that feature type, and its picks
  sketches/<index>.json       curves, points, constraints, dimensions, plane, transform, projected sources
  parameters.json             user parameters and model parameters: name, expression, value, unit, owner, role
  components.json             components, occurrences and their transforms
  results/<index>.json        bodies after a feature that makes or changes bodies (see "Check")
  results/<index>.step        those bodies as B-rep, for the fallback (see "Fallback")
export.step                   final geometry of the root design
derived/<design-id>/final.step  final geometry of each design that a Derive feature uses
```

The manifest records:

- the Fusion version, the add-in version and the export time.
- the design name, lineage URN and version number.
- whether the export is complete.

An export that the user stopped is marked incomplete, and the converter refuses it.

### Selections

Most features in the inventory work on picked faces, edges or bodies. Examples are Remove, Split Body,
Delete Face, Offset Faces, Fillet and Combine. Of all the parts of this design, this one has the most risk.

- For each feature that has picks, the add-in moves the timeline marker to just before that feature and reads the
  picks.
- **Face and edge picks.** For each picked face, the add-in records a point on the face, the surface type, the area
  and the owner body. For each picked edge, it records a point at the middle of the edge, the curve type, the length
  and the owner body. All points are in world coordinates. SolidCraft takes a pick as a world point that snaps to the
  nearest face or edge. The converter sends the point in millimeters, then reads `body_topology` to make sure that
  the snapped entity has the same type and area or length. If not, the pick is unresolved.
- **Face and edge tokens are not used.** Fusion gives a face or an edge a new token when the timeline marker moves
  over some later features (`docs/spike.md`). The add-in records a face or edge token only for diagnostics.
- **Body picks.** The add-in records the native entity token (`nativeObject.entityToken` for a body in an
  occurrence) and the name and component of each body. The converter keeps a map from each Fusion body token to the
  SolidCraft body name. A body that a feature makes gets a new entry in the map. The token of a picked body is the
  same as the token in the result of the last feature that changed that body (163 of 164 picks, `docs/spike.md`).
- If the converter cannot resolve a pick, the feature becomes a loss (`fusion/selection.unresolved`) and the
  fallback applies.
- After the export, the add-in moves the timeline marker back to its first position. The add-in does not save the
  design. If the design shows as changed after the export, the add-in tells the user to close it and not save it.

### Sketches

- The add-in records each curve in sketch space with its construction and reference flags.
- For a projected curve, the add-in records its solved geometry and its source pick. The converter uses
  `sketch.project` when the source resolves, and fixed geometry when it does not.
- Constraints and dimensions are recorded with the curves and points that they use. Dimension values are
  recorded as parameter expressions.
- The converter maps a sketch that is not fully constrained as it is. It does not add constraints.
- A constraint that the converter cannot map is a sketch loss. It does not stop the conversion.
- An elliptical arc is drawn as one exact rational quadratic spline (sketch.spline.control_knots, degree 2, weights), with one
  span for each 90 degrees of sweep. A constraint on its center point is a sketch loss, because the spline has no center point.

### Parameters

The add-in records each parameter with its expression, its unit, its owner feature and its role in that feature
(`AlongDistance`, for example). The converter writes user parameters first, then writes each feature field as an
expression that uses the parameter names. A changed user parameter in SolidCraft then moves the dependent features.

### Derive and copied bodies

The first item of the police station "Body" design is "Derived from Chassis v26". In version 1:

- The add-in exports the source design's final geometry as STEP under `derived/`. It does not export the
  source design's history.
- `DeriveFeature.bodies` is empty in the API, so the add-in identifies a derived body by its component and name.
- The converter imports each derived body at the transform that Fusion gives, and records `fusion/derive.base-body`.
  The API gives no transform for a Derive feature. The add-in then writes null, and the converter uses the identity.

Copy/Paste Body maps to `solid.move` with a copy of the source body.

### Components

The police station design has 2 occurrences. The add-in records components and occurrences with their transforms.
The converter makes a SolidCraft component for each component and places each occurrence. The Fusion spike checks if
bodies of the "Body" design are in sub-components.

The add-in records the visibility of each body and each occurrence. `visible` is the light bulb (`isLightBulbOn`).
`is_visible` is the effective visibility (`isVisible`). Both keys are optional, so a bundle from an older add-in
still loads. Fusion leaves a hidden body out of `export.step`. The root body "Chassis" of the police station design
is hidden.

## Spike results

These results from `docs/spike.md` bind the add-in:

- The rollback and capture of all 96 picked items takes less than 6 seconds.
- The 15 extrude profiles that do not read at the end of the timeline read after a rollback.
- Fusion exports STEP only for a component. The add-in exports the bodies after a feature through a scratch
  document, and closes that document without saving.
- The police station design has bodies in sub-components ("Supports" and "Window").
- A move of the timeline marker sets `isModified` on the design. The add-in tells the user to close the design and
  not save it.

## Check

After each feature that makes or changes bodies, the converter compares its SolidCraft bodies with
`results/<index>.json`. The add-in writes, for each body after that feature: the entity token, the name, the face
count, the edge count, the volume, the area and the bounding box.

The check passes when all of these are true. The final compare uses other rules (see "Final compare").

- the body count is the same.
- each body has a partner with the same face count and edge count.
- the volumes agree to a relative 1e-4, the areas to a relative 1e-3 and the bounding boxes to 0.01 mm.

Fusion can write the same shape with other face and edge counts. When the counts are the only reason for a failure
(the body count, the volumes, the areas and the bounding boxes agree), the converter compares the shape. It imports
`results/<index>.step` into the same component as the fallback does, inside the checkpoint `shape`, runs
`inspect.compare` on each pair (the SolidCraft body and Fusion's body), and restores the checkpoint, so the design holds
the same bodies as before. The check passes when every pair has a surface deviation of at most 0.01 mm. The count
differences go into the report `warnings`, for example "timeline item 33 (Extrude): Body1: edges 14, Fusion 12". A
deviation over 0.01 mm, or a compare that SolidCraft cannot compute, keeps the failure.

The converter reads its values with `measure` and `body_topology`. A feature that fails its check is not kept.
Its loss is `fusion/feature.geometry-differs`, and the fallback applies.

## Final compare

After the last feature, the converter compares the whole design with `export.step`. It imports `export.step` into the
design, compares, and restores the checkpoint `final-compare`, so the design is as it was.

Volume, area and bounding box only pair the bodies. They use the tolerances above. The face and edge counts do not
decide a pair, because Fusion can write the same shape with different counts. The final compare passes on shape
parity: the surfaces of the two bodies must lie within 0.01 mm of each other.

For each pair (our body A, Fusion's body F), the converter calls `inspect.compare` on A and F with the tolerance 0.01 mm.
The command samples both surfaces and reports the largest distance from either surface to the other (`deviation.max_mm`).
It runs no boolean, so it also gives an answer for bodies on which a boolean fails, and it changes neither body.
The pair passes when `max_mm` is at most 0.01 mm. If more than one body has the same volume, area and bounding box, the
converter tries each of them against F and keeps the first that passes.

The converter names the imported `export.step` bodies with the names that `file.insert_step` returns. If one of these
names is already in use, the final check fails with that reason.

When SolidCraft returns an error for the compare, or its reply has no `max_mm`, the pair is undecided and never passes.
The final check has `ok: false` and the reason `<body>: SolidCraft could not compute the difference (<error>)`.

A timeout or a server that exits stops the conversion. A checkpoint that cannot be restored stops it with an error that
says the design may hold the bodies of `export.step`.

A difference in the face or edge count is a note, for example "Window (2): edges 109, Fusion 111". It does not
change `ok`.

`final_check` keeps `ok` and `reasons`. It also has:

- `pairs`: for each pair, `body`, `result` (`pass`, `fail` or `undecided`), `max_deviation_mm` and `notes`.
  `max_deviation_mm` is null for a pair that is undecided.
- `notes`: the notes of all pairs, and the note about hidden bodies.

`export.step` does not hold the bodies that Fusion hides. The converter leaves them out of this compare. A body is
hidden when `is_visible` is false. When `is_visible` is missing, it is hidden when `visible` is false. A bundle with
neither key has no hidden body, and the compare is the same as before.

The converter then hides these bodies in the SolidCraft design with `browser.visibility`, so the design shows what
Fusion shows. It adds a note to `final_check.notes`, for example "hidden in Fusion, not in export.step: Chassis".
The CLI prints each note. If SolidCraft refuses the command, the converter adds a second note and the compare result
stays the same.

## Fallback

When the converter cannot map a feature, or the feature fails its check:

1. The converter restores the checkpoint from before the feature.
2. It removes the bodies that the feature changed or consumed in Fusion.
3. It imports the bodies from `results/<index>.step` and gives them the Fusion names. If the number of imported bodies does not match
   the result, it identifies each body by volume, area and bounding box. A Fusion body with more than one lump is one SolidCraft body
   for each lump. A body that it cannot identify with certainty stays out, and the loss names it.
4. It records the loss, with the reason and the nearest SolidCraft command as a suggestion.
5. It continues with the next feature.

A fallback that cannot import a body costs that body only, and the conversion goes on. A stopped or hung SolidCraft server stops the
conversion.

A later feature can then work on the imported bodies. The fallback keeps the geometry right and keeps the editable
history after the failed feature.

## Losses

The converter records named losses in its report, with this prefix:

- `fusion/feature.not-supported`: no mapping for this feature type, or for this option of a feature.
- `fusion/feature.geometry-differs`: the feature failed its check.
- `fusion/selection.unresolved`: the converter cannot resolve a pick.
- `fusion/sketch.constraint-dropped`: a sketch constraint or dimension that the converter cannot map.
- `fusion/derive.base-body`: a derived body was imported without its history.
- `fusion/bundle.incomplete`: the export was stopped. The converter refuses the bundle.
- `fusion/bundle.unhealthy`: a timeline item in the bundle has an error or a warning. The converter refuses
  the bundle. The refusal message tells the user to repair the design in Fusion and export it again. It
  lists each broken item with its timeline index, its name and the Fusion error or warning text.
  The add-in does not write such a bundle, so this refusal is a second guard.

## Add-in behavior

- A command in the Fusion UI: **Export Fusion bundle**. It asks for a file path. The default is the design
  name with `.fusion-bundle`, in the last folder that was used.
- Before it exports, it reads the health of each timeline item. An item that reports state 4 (rolled back) with the
  marker at the end takes its health from its linked features. Without linked features its state is "unknown".
  If an item has an error, a warning or an unknown state,
  it stops and shows a message to the user. The message lists each of those items with its timeline
  index, its name and the Fusion error or warning text, and tells the user to repair them in Fusion.
  The add-in writes no bundle, and it does not change the design.
- It shows progress by timeline index. The user can stop the export, and a stopped export writes an
  incomplete bundle that the converter refuses.
- It writes the ZIP to a temporary name, then renames it, so a half-written file never has the final name.
- It does not send data anywhere.

## Converter behavior

- Command: `fusion2solidcraft convert <bundle> <out.sc> [--connect] [--report <file.json>]`.
- It refuses an incomplete bundle and a bundle with a broken item, with the message in "Losses".
- It shows progress by timeline index.
- It writes the `.sc` file and a JSON report. The report lists each timeline item as converted, converted by
  fallback, or a sketch item, with its losses. It also gives the counts per status and the efficiency: the items
  that converted and passed their check, divided by all items.

## Left to the builder

- The exact JSON schema of each bundle member. Use the Fusion API property names. Keep a JSON schema file for each
  member in `converter/fusion2solidcraft/schema/`.
- How the add-in handles a design whose computation in Fusion is not complete.
- The SolidCraft command and field for each Fusion option. Read `solidcraft-cli skill solidcraft-modeling` first.

## Acceptance

Version 1 is done when all of these are true:

- No timeline item of the police station "Body" design has an error or a warning. The add-in reads a linked feature,
  such as Extrude42, through its linked features.
- The add-in exports that design to a bundle, and the add-in does not change or save the design.
- The add-in refuses a test design that has a broken timeline item. Its message to the user names the item and gives
  the Fusion error text. The design is not changed.
- `fusion2solidcraft convert` refuses a test bundle that has a broken timeline item, with the same information.
- `fusion2solidcraft convert` turns the police station bundle into an `.sc` file on the reference machine.
- The report lists each of the 236 timeline items as converted, converted by fallback, or a sketch item, and names
  each loss.
- The final design agrees with `export.step` (see "Check").
- A change to `body_wall_thickness` and to `detail_depth` in SolidCraft rebuilds the design without an error.
- The report gives the efficiency, next to Dutchman 0.5.1 on the same design (2 of 188 solid items).
