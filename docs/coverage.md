# Coverage of Fusion designs

This page lists what a Fusion design can hold and how far `fusion2solidcraft` converts each part.
It is the base of the plan in `tasks/todo.md`.

## How to read the tables

Each row is one Fusion item or one option group of an item. The columns are:

- **Minipolis:** how many times the Minipolis designs use the item (`-` for none), as one count for each design, added
  with `+`: first the police station "Body", then the gas station "Body" (version 58), then "Chassis" (version 26).
  `n/c` means not counted.
  The police bundle is `fusion2solidcraft-acceptance\rerun2\police-body.fusion-bundle`, and the run is `rerun21-final`.
  The gas station and Chassis bundles are `minipolis-gas-body\gas-body.fusion-bundle` and
  `minipolis-chassis\chassis.fusion-bundle`, run on SolidCraft 0.63.0.
  For a feature type, each count gives "used / converted natively".
  Box and the two scenes have no count: see "Minipolis designs".
- **Export:** does the add-in record what a native build needs? `yes`, `part` or `no`.
- **Mapper:** does a converter mapper build it? `yes`, `part` or `no`.
- **SolidCraft:** the SolidCraft 0.63.0 command that can carry it, from `find_commands`. `none found` means that a search
  found no command.
- **Status:** the first missing link, in the order export, mapper, SolidCraft.

| Status | Meaning |
| --- | --- |
| `done` | The converter builds it natively and checks it against the Fusion result. |
| `partial` | Some options convert and others fall back. The notes give the options. |
| `no-export` | The add-in does not record enough data. This is the first task. |
| `no-mapper` | The bundle holds the data, and no mapper builds it. |
| `no-sc` | SolidCraft has no command for it. It stays a fallback until SolidCraft adds one. |
| `out` | Out of scope. The row gives the reason. |

Every timeline feature that does not convert falls back: the converter imports Fusion's result bodies from
`results/<index>.step`. So the geometry is always correct. A status other than `done` means "no history in SolidCraft",
not "wrong geometry".

## Sources

- The Fusion API: the Python stubs of the installed Fusion (`API/Python/packages/adsk/fusion.py` in the Fusion folder
  under `%LOCALAPPDATA%\Autodesk\webdeploy\production`). The class names and enum values below come from that file.
- The add-in: `addin/FusionBundleExport/fusion_bundle_export/` (`feature_properties.py`, `export_features.py`,
  `export_sketches.py`, `sketch_curves.py`, `export_params.py`, `export_components.py`).
- The bundle schema: `converter/fusion2solidcraft/schema/`.
- The mappers: `converter/fusion2solidcraft/mappers/` and the sketch modules `sketch_*.py`.
- SolidCraft 0.63.0: the command list from `solidcraft-cli commands --schemas`. It confirms each `none found` and
  each missing option in the rows below.
- SolidCraft 0.61.0: `find_commands`, with `detail: true` for `solid.fillet`, `solid.shell`, `solid.hole`, `solid.loft`,
  `solid.chamfer` and `solid.draft`. For the other rows, the short form of the command was read. Each mapper task in the plan reads
  the full form of each command before a mapper uses it.

## Summary

| Status | Rows |
| --- | --- |
| `done` | 46 |
| `partial` | 13 |
| `no-export` | 74 |
| `no-mapper` | 20 |
| `no-sc` | 10 |
| `out` | 7 |
| Total | 170 |

The counts come from the tables below. The police design uses 51 of the 170 rows. The other 119 rows are not tested by it.
The gas station "Body" uses no row that the police design does not use. Chassis uses 7 rows that the police design does not:
Revolve, Chamfer, Mirror, rounded Shell, a split tool that is not extended, fitted splines and angular dimensions.
Each of them already has a row. Together the three designs add counts and no new row.

## 1. Solid features

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Extrude: distance, one side, two sides, symmetric | 77 / 53 + 59 / 48 + 14 / 3 | yes | yes | `solid.extrude` | `done` |
| Extrude: through all | - | yes | yes | `solid.extrude` `through_all` | `done` |
| Extrude: start offset | - | yes | yes | `solid.extrude` `start_offset` | `done` |
| Extrude: profile is a planar body face | 18 picks + 16 picks + 15 picks | yes | yes | `solid.extrude` `faces` | `done` |
| Extrude: join of several profiles that touch nothing | 2 + n/c + n/c | yes | yes | `solid.extrude` (split into joins and new bodies) | `done` |
| Extrude: to object (`ToEntity`, `OneSideTo`, `TwoSidesTo`) | - | part | no | `solid.extrude` `to`, `to2`, `to_next` | `no-export` |
| Extrude: start from object (`FromEntityStartDefinition`) | - | part | no | `solid.extrude` `from` | `no-export` |
| Extrude: taper angle | - | yes | no | `solid.extrude` `taper`, `taper2` | `no-mapper` |
| Extrude: thin | - | part | no | `solid.extrude` `thin`, `thickness`, `side` | `no-export` |
| Extrude: surface (`isSolid` false) | - | yes | no | `surface.extrude` | `no-mapper` |
| Extrude: operation New Component | - | yes | no | `solid.extrude` `new_component` | `no-mapper` |
| Extrude: profiles of more than one sketch | - | yes | no | one `solid.extrude` for each sketch | `no-mapper` |
| Extrude: a sketch text as the profile | 2 + 0 + n/c | yes | no | `solid.extrude` profiles `text_regions` | `no-mapper` |
| Revolve: angle, two sides, symmetric, full, to object | 0 + 0 + 4 / 0 | no | no | `solid.revolve` | `no-export` |
| Sweep: path, guide rail, orientation, twist, taper | - | no | no | `solid.sweep` | `no-export` |
| Sweep: guide surface | - | no | no | none found | `no-sc` |
| Loft: sections, rails, centerline, end conditions | - | no | no | `solid.loft` | `no-export` |
| Rib | - | no | no | `solid.rib` | `no-export` |
| Web | - | no | no | `solid.web` | `no-export` |
| Hole: simple, counterbore, countersink, tapped, tip, extents | - | no | no | `solid.hole` | `no-export` |
| Thread: cosmetic or modeled | - | no | no | `solid.thread` | `no-export` |
| Box, Cylinder, Sphere, Torus | - | no | no | `solid.box`, `solid.cylinder`, `solid.sphere`, `solid.torus` | `no-export` |
| Coil: revolutions and height, revolutions and pitch, height and pitch | - | no | no | `solid.coil` | `no-export` |
| Coil: spiral | - | no | no | none found | `no-sc` |
| Pipe | - | no | no | `solid.pipe` | `no-export` |
| Emboss | 10 / 0 + 10 / 0 + 0 | part | part | `solid.emboss` | `partial` |
| Fillet: constant radius, one or more edge sets | 11 / 4 + 8 / 4 + 3 / 1 | yes | yes | `solid.fillet` `edge_radii` | `done` |
| Fillet: variable radius, chord length | - | no | no | `solid.fillet` `type: variable`, `chord` | `no-export` |
| Fillet: setback corner | - | no | no | `solid.fillet` `setbacks` | `no-export` |
| Fillet: G2 | - | yes | no | `solid.fillet` `type: curvature` | `no-mapper` |
| Fillet: full round | - | part | no | none found | `no-sc` |
| Rule Fillet (`RuleFilletFeature`) | - | no | no | none found | `no-sc` |
| Chamfer: equal distance, two distances, distance and angle | 0 + 0 + 2 / 0 | no | no | `solid.chamfer` | `no-export` |
| Chamfer: corner type miter or blend | - | no | no | none found | `no-sc` |
| Shell: sharp, inside or outside thickness | 2 / 0 + 2 / 0 + 0 | yes | yes | `solid.shell` | `done` |
| Shell: inside and outside thickness together | - | yes | no | `solid.shell` `direction: both` | `no-mapper` |
| Shell: rounded | 0 + 0 + 1 / 0 | yes | no | none found | `no-sc` |
| Draft: fixed plane, one side | - | no | no | `solid.draft` | `no-export` |
| Draft: parting line, two sides, symmetric | - | no | no | none found | `no-sc` |
| Scale: uniform and non-uniform | - | no | no | `solid.scale` | `no-export` |
| Combine: join, cut, intersect, keep tools | 7 / 4 + 2 / 2 + 2 / 1 | yes | yes | `solid.combine` | `done` |
| Combine: into a new component | - | yes | no | not checked | `no-mapper` |
| Split Body: face, body, sketch curve, tool extended | 20 / 17 + 17 / 15 + 10 / 0 | yes | yes | `solid.split_body` | `done` |
| Split Body: tool not extended | 0 + 0 + 1 / 0 | yes | part | `solid.split_body` `tool_sheet: faces` | `partial` |
| Split Face | - | no | no | `solid.split_face` | `no-export` |
| Silhouette Split | - | no | no | none found | `no-sc` |
| Move: bodies | 2 / 1 + 1 / 0 + 0 | yes | yes | `solid.move` | `done` |
| Move: faces, sketches or components | - | part | no | `solid.transform_face`, `occurrence.move` | `no-mapper` |
| Copy and Paste body | 1 / 1 + 0 + 0 | yes | yes | `solid.move` `copy` | `done` |
| Remove | 24 / 24 + 24 / 24 + 18 / 18 | yes | yes | `solid.remove` | `done` |
| Delete Face | 13 / 1 + 13 / 1 + 1 / 0 | yes | part | `face.delete` | `partial` |
| Replace Face | - | no | no | `solid.replace_face` (planar targets) | `no-export` |
| Offset Faces (Press Pull) | 17 / 4 + 17 / 4 + 6 / 3 | yes | part | `solid.offset_face` | `partial` |
| Mirror: bodies, features, faces, components | 0 + 0 + 1 / 0 | no | no | `solid.mirror`, `component.mirror` | `no-export` |
| Rectangular Pattern | - | no | no | `solid.pattern.rectangular` | `no-export` |
| Circular Pattern | - | no | no | `solid.pattern.circular` | `no-export` |
| Pattern on Path | - | no | no | `solid.pattern.path` | `no-export` |
| Pattern compute option (optimized, identical, adjust) | - | no | no | none found | `no-sc` |
| Thicken | - | no | no | `surface.thicken` | `no-export` |
| Boundary Fill | - | no | no | `solid.boundary_fill` | `no-export` |
| Derive | 1 / 0 + 1 / 0 + 0 | yes | part | `file.insert_step` (no history) | `partial` |
| Plastic Boss | - | no | no | `plastic.boss` | `no-export` |
| Snapshot (a captured position) | - | no | no | `occurrence.move` | `no-export` |
| Base Feature (direct edits in a parametric design) | - | no | no | `file.insert_step` | `out` |
| Custom Feature | - | no | no | none | `out` |
| Form (T-spline body) | - | no | no | `form.*` (a different model) | `out` |
| Mesh features (15 classes, for example `MeshRepairFeature`) | - | no | no | `mesh.convert`, `mesh.reduce` | `out` |
| Volumetric model features | - | no | no | none | `out` |
| Arrange (2D nesting) | - | no | no | none | `out` |

Notes:

- **Extrude.** The add-in writes the class name of a to-object or from-object extent, but not the entity it goes to.
  A thin extrude has its wall thickness and no wall location (`ThinExtrudeWallLocation`: side 1, center, side 2).
  The text extrudes (items 209 and 210) pick a sketch text. A mapping was tried, and it is not on any branch now.
  Item 210 differed by 0.0107 mm (limit 0.01 mm). Item 209 needs a valid `Body` after item 112.
- **Emboss.** The record has no emboss or deboss flag (the mapper reads it from the volume), no wrap flag and no text pick.
  The mapper takes only profiles of one sketch on one face, with zero horizontal distance, vertical distance and rotation.
  All 10 police embosses fall back: SolidCraft refuses each one with "the text is not fitting the selected target face",
  or the profile does not build.
- **Fillet.** The add-in records a radius only for a constant-radius edge set. A setback corner and the radii of a variable
  set are not recorded. See also "Known defects" for the fillet type names.
- **Delete Face.** The mapper does not grow the pick. SolidCraft asks for the whole tangent chain of rounds, and its chain grows
  far beyond the faces that Fusion removes (items 137 and 139).
- **Offset Faces.** The mapper takes the faces of one body. A mapping for several bodies (item 73) was tried. The offset of
  -0.05 mm removed ten times less volume than Fusion, so it was not merged.
- **Derive.** The bodies come in as a STEP import with the loss `derive.base-body`. Item 0 falls back because its STEP holds
  5 bodies and the record gives one name.
- **Out of scope.** A Base Feature holds direct edits, which have no history in Fusion either: a STEP import is the right
  result. A Custom Feature runs code of another add-in. Form and mesh bodies use other geometry models. SolidCraft's Form
  is a T-spline-like tool, but the Fusion API gives no T-spline cage that SolidCraft can read. Volumetric models and
  Arrange have no SolidCraft command and no use in the target designs.

## 2. Surface features

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Surface revolve, sweep and loft | - | no | no | `surface.revolve`, `surface.sweep`, `surface.loft` | `no-export` |
| Patch | - | no | no | `surface.patch` | `no-export` |
| Stitch | - | no | no | `surface.stitch` | `no-export` |
| Unstitch | - | no | no | `surface.unstitch` | `no-export` |
| Trim | - | no | no | `surface.trim` | `no-export` |
| Untrim | - | no | no | `surface.untrim` | `no-export` |
| Extend: natural, tangent, perpendicular | - | no | no | `surface.extend` | `no-export` |
| Ruled surface | - | no | no | `surface.ruled` | `no-export` |
| Offset (surface) | - | no | no | `surface.offset` | `no-export` |
| Reverse Normal | - | no | no | `surface.reverse_normal` | `no-export` |
| Surface Delete Face | - | no | no | `face.delete` `heal: false` | `no-export` |

SolidCraft's `surface.extend` has the modes natural, tangent, curvature and law. Fusion's "perpendicular" extend has no
match in that list. Task 2.15 checks it before it maps the option.

## 3. Sheet metal

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Sheet metal rules (thickness, K-factor, bend radius, reliefs) | - | no | no | `sheet.manage_rules` | `no-export` |
| Flange: base, edge, contour | - | no | no | `sheet.flange` | `no-export` |
| Hem: flat, open, rolled, teardrop, rope, double | - | no | no | `sheet.hem` (one form) | `no-export` |
| Unfold and Refold | - | no | no | `sheet.unfold`, `sheet.refold` | `no-export` |
| Flat pattern | - | no | no | `sheet.flat_pattern` | `no-export` |
| Lofted Flange | - | no | no | not checked | `no-export` |
| Rip, Corner Closure, Join by Bend, Fold, Cosmetic Bend | - | no | no | not checked | `no-export` |
| Sheet metal fillet and chamfer | - | no | no | not checked | `no-export` |

Fusion has six hem types. The short form of `sheet.hem` shows one length and one gap. Task 2.16 reads the full form.

## 4. Construction geometry

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Construction plane: offset from an origin plane | 1 / 0 + 0 + 0 | part | part | `construct.plane.offset` | `partial` |
| Construction plane: the 14 other methods | - | no | no | `construct.plane.*` | `no-export` |
| Construction axis: 9 methods | - | no | no | `construct.axis.*` | `no-export` |
| Construction point: 8 methods | - | no | no | `construct.point.*` | `no-export` |

The API has these methods:

- `ConstructionPlaneInput.setBy*`: Plane, Offset, Angle, Tangent, TwoPlanes, TwoEdges, ThreePoints, TangentAtPoint,
  DistanceOnPath, OffsetThroughPoint, AngleOnCurvedFace, PerpendicularToPlane, ThreeSnapPoints, Path, PathToObject.
- `ConstructionAxisInput.setBy*`: Line, CircularFace, PerpendicularAtPoint, TwoPlanes, TwoPoints, Edge,
  NormalToFaceAtPoint, NormalToFaceAtSnapPoint, TwoSnapPoints.
- `ConstructionPointInput.setBy*`: TwoEdges, ThreePlanes, EdgePlane, Center, Point, DistanceOnPath, Path, SnapPoint.

The add-in writes no properties for a construction plane (police item 211 has `{}`). The mapper finds an offset plane from
its model parameters and from the sketches that lie on it. Item 211 falls back: it has no `AlongDistance` parameter, so the
mapper cannot tell that it is an offset plane.

## 5. Sketch entities

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Line | 2262 + 1890 + 674 | yes | yes | `sketch.line` | `done` |
| Arc | 122 + 106 + 58 | yes | yes | `sketch.arc.*` | `done` |
| Circle | 17 + 13 + 10 | yes | yes | `sketch.circle.*` | `done` |
| Ellipse | - | yes | yes | sketch ellipse | `done` |
| Elliptical arc | 38 + 38 + 2 | yes | yes | drawn as an exact spline | `done` |
| Fixed spline | 241 + 34 + 34 | yes | yes | `sketch.spline.control_knots` | `done` |
| Control point spline | 2 + 2 + 8 | yes | yes | `sketch.spline.control_knots` | `done` |
| Fitted spline (fit points and handles) | 0 + 0 + 4 | part | part | `sketch.spline.fit_point` | `partial` |
| Periodic (closed) spline | - | yes | no | `sketch.spline.control_point` `periodic` | `no-mapper` |
| Conic curve | - | part | part | `sketch.spline.control_knots` with weights | `partial` |
| Sketch point | yes + 14 + 18 | yes | yes | `sketch.point` | `done` |
| Sketch text | 1 + 0 + 1 | part | no | not checked | `no-mapper` |
| Projected and included geometry (edge, face, vertex) | 1864 + n/c + n/c | yes | yes | sketch projection | `done` |
| Construction flag | yes | yes | yes | `construction: true` | `done` |
| Sketch on a body face or a construction plane | 48 + 37 + 10 | yes | yes | sketch on the recorded plane | `done` |
| 3D sketch curves (not in the sketch plane) | - | part | no | `sketch.line3d`, `sketch.spline3d.*` | `no-mapper` |

Notes:

- A fitted spline is recorded as its NURBS curve, so it is drawn exactly. Its fit points and tangent handles are lost.
- A conic is recorded as NURBS when `getData` reads. The mapper draws a rational curve only at degree 2. No test design has
  a conic, so this row is unproven.
- A sketch text is recorded with text, height, angle, font and position. The record has no box, path or alignment. The sketch
  builder skips it.

## 6. Sketch constraints

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Coincident | 183 + 132 + 84 | yes | yes | `sketch.constraint.coincident` | `done` |
| Symmetry | 209 + 184 + 86 | yes | yes | `sketch.constraint.symmetry` | `done` |
| Perpendicular | 102 + 94 + 34 | yes | yes | `sketch.constraint.perpendicular` | `done` |
| Offset (and `Offset2`, `TwoSidesOffset`) | 49 + 49 + 7 | yes | yes | `sketch.offset` | `done` |
| Horizontal, Vertical (line) | 59 + 51 + 10 | yes | yes | `sketch.constraint.horizontal`, `.vertical` | `done` |
| Horizontal Points, Vertical Points | - | part | no | `sketch.constraint.horizontal` `points` | `no-mapper` |
| MidPoint | 24 + 17 + 28 | yes | yes | `sketch.constraint.midpoint` | `done` |
| Collinear | 23 + 23 + 6 | yes | yes | `sketch.constraint.collinear` | `done` |
| Parallel | 22 + 22 + 11 | yes | yes | `sketch.constraint.parallel` | `done` |
| Tangent | 19 + 19 + 16 | yes | yes | `sketch.constraint.tangent` | `done` |
| Concentric | 8 + 8 + 0 | yes | yes | `sketch.constraint.concentric` | `done` |
| Equal | - | yes | yes | `sketch.constraint.equal` | `done` |
| Fix | - | yes | yes | `sketch.constraint.fix` | `done` |
| Smooth (G2) | - | yes | part | mapped as tangent (G1) | `partial` |
| Rectangular Pattern | 1 + 1 + 1 | part | no | `sketch.pattern.rectangular` | `no-export` |
| Circular Pattern | - | part | no | `sketch.pattern.circular` | `no-export` |
| Polygon | - | yes | no | not checked | `no-mapper` |
| Coincident To Surface, Perpendicular To Surface | - | part | no | not checked | `no-export` |
| Line On Planar Surface, Line Parallel To Planar Surface | - | part | no | `sketch.constraint.on_plane` (3D sketch) | `no-export` |

The police run drops 72 constraints (`fusion/sketch.constraint-dropped`). 25 of them are "45 degrees of freedom left" on
Sketch2. A dropped constraint does not change the geometry, because each curve is drawn where Fusion recorded it.
The pattern constraints record their entities and no count, spacing or axis. `HorizontalPoints` and `VerticalPoints` are
read with the generic attribute list, and the mapper does not know the type names.

## 7. Sketch dimensions

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Linear (horizontal, vertical, aligned) | 6 + 4 + 8 | yes | yes | `sketch.dimension` | `done` |
| Offset | 41 + 41 + 31 | yes | yes | `sketch.dimension` | `done` |
| Offset curves | 48 + 48 + 7 | yes | yes | `sketch.offset` distance | `done` |
| Diameter, Radial | 2 + 2 + 1 | yes | yes | `sketch.dimension` `diameter`, `radius` | `done` |
| Angular | 0 + 0 + 2 | yes | yes | `sketch.dimension` `angle` | `done` |
| Ellipse major and minor radius | - | yes | no | not checked | `no-mapper` |
| Concentric circle, tangent distance, linear diameter | - | yes | no | not checked | `no-mapper` |
| Distance from a point or a line to a surface | - | part | no | not checked | `no-mapper` |
| Driven (reference) dimension | - | no | no | `sketch.dimension` driven | `no-export` |
| A dimension whose expression is a formula | - | yes | part | expression field | `partial` |

A formula expression (an expression with operators) becomes its value with a unit (`dimension_value` in
`sketch_constraints.py`), so the link to its parameters is lost. The add-in does not read `isDriving`, so a driven
dimension is sent as a driving one.

## 8. Parameters

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| User parameter, numeric, with expression and unit | 2 + 2 + 9 | yes | yes | `parameters.add` | `done` |
| User parameter comment and favorite flag | - | no | no | `parameters.add` `comment`, `favorite` | `no-export` |
| Text parameter | - | no | no | `parameters.add` (text) | `no-export` |
| Model parameter as a feature field expression | 441 + 374 + 138 | yes | part | expression fields | `partial` |
| Model parameter name kept as a SolidCraft parameter | 441 + 374 + 138 | yes | no | `parameters.list` names feature fields | `no-mapper` |

The mapper links a model parameter to a field by its role (`AlongDistance`, `AgainstDistance`, `Radius` for a one-set
fillet, `innerThickness`, `Depth`, `distance`). A field with no known role gets the recorded expression.
The acceptance test shows that `body_wall_thickness` drives only the sketch dimension `d1` in the police design.

## 9. Components, occurrences and joints

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Component and top-level occurrence with transform | 2 / 2 + 2 / 2 + n/c | yes | yes | `component.create`, `occurrence.copy`, `.move` | `done` |
| Bodies kept in their Fusion component | 43 | yes | yes | `component.move_features` (fallback) | `done` |
| Nested occurrences | - | yes | no | `component.create` `parent` | `no-mapper` |
| Grounded flag | - | no | no | `component.create` `grounded` | `no-export` |
| External (linked) component, not a derive | - | no | no | not checked | `no-export` |
| Joint: rigid, revolute, slider, cylindrical, pin-slot, planar, ball | - | no | no | `joint.create` | `no-export` |
| Joint limits and values | - | no | no | `joint.create` `limits`, `values` | `no-export` |
| As-built joint | - | no | no | `joint.as_built` | `no-export` |
| Joint origin | - | no | no | `joint.origin` | `no-export` |
| Rigid group | - | no | no | `joint.rigid_group` | `no-export` |
| Motion link | - | no | no | `joint.motion_link` | `no-export` |
| Contact set | - | no | no | `contact.create`, `contact.edit` | `no-export` |
| Drive joints and motion studies | - | no | no | none | `out` |

Motion studies are animations, not geometry. They are out of scope.

## 10. Appearances and materials

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Physical material of a body or component | - | no | no | `material.assign`, `material.create` | `no-export` |
| Appearance of a body | - | no | no | `appearance.assign` `bodies` | `no-export` |
| Appearance of a face | - | no | no | `appearance.assign` `faces` | `no-export` |
| Appearance of a component or occurrence | - | no | no | `appearance.assign` `components` | `no-export` |

Fusion's library names and SolidCraft's library names differ. A mapping table is part of task 3.6.

## 11. Timeline and design structure

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Timeline order, item names, body names | 236 + 193 + 73 | yes | yes | feature `name` | `done` |
| Health gate (refuse a broken design) | 236 + 193 + 73 | yes | yes | not needed | `done` |
| Linked features | 1 / 0 | yes | part | as the source feature | `partial` |
| Suppressed feature | - | yes | part | `timeline.suppress` | `partial` |
| Timeline groups | - | yes | no | `timeline.group` | `no-mapper` |
| Rollback marker position | - | no | no | `timeline.rollback` | `no-export` |
| Body visibility (hidden bodies) | 1 + 13 + 0 | yes | yes | hidden in the `.sc` file | `done` |
| Direct design (no timeline) | - | no | no | `file.insert_step` | `no-export` |

A linked feature is read through the feature it comes from. The mapper refuses an item with more than one source.
Police item 187 (Extrude42) is linked and falls back on a face pick.

A suppressed feature gets the loss "the item is suppressed in Fusion" and counts as a fallback. The converter builds
nothing for it, so a user cannot turn it on later in SolidCraft. The better result is the feature, built and then suppressed
with `timeline.suppress`. A suppressed sketch is skipped in the same way.

## 12. Configurations

| Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- |
| Configuration rows with parameter and suppress columns | - | no | no | `config.row`, `config.column` | `no-export` |
| Columns for appearance, material, visibility | - | no | no | `config.column` `appearance`, `material` | `no-export` |
| Columns for theme, thread, insert, plastic rule, sheet metal rule, property, joint snap | - | no | no | none found | `no-sc` |

The API has configurations (`ConfigurationTopTable`, `ConfigurationRow`, `ConfigurationParameterColumn`,
`ConfigurationSuppressColumn` and others). SolidCraft's `config.column` takes a parameter, a feature, a joint, a material,
an appearance or a folder.

## Minipolis designs

Task 1.7 exports each Minipolis design through the Fusion MCP with the add-in of task 1.2. Two designs have a count in the
tables above. Their results on SolidCraft 0.63.0:

- **Gas station "Body" (v58).** 193 timeline items: 100 converted, 56 fallback, 37 sketches. The final compare passes.
  Its Derive (item 0) takes the design "Chassis" (v26), whose STEP holds 5 bodies, so the derive falls back and imports
  nothing. Its Move (item 1) moves the hidden Chassis body, which SolidCraft does not have. 13 bodies are hidden in Fusion.
- **Chassis (v26).** 73 timeline items: 26 converted, 37 fallback, 10 sketches. The final compare passes. Of the fallbacks,
  13 are picks that do not resolve (8 of them find a plane where Fusion has a cone), 12 are SolidCraft refusals, 8 have no
  mapper (Revolve 4, Chamfer 2, Mirror 1, rounded Shell 1) and 4 are sketches that do not build. Five items fail because the
  body Chassis already fails SMLib's check before the feature (task 2.18).

Three designs have no count:

- **Box (v27).** Fusion stops responding after the export call, in two tries through the Fusion MCP, and no bundle exists.
  The user's export with the add-in stops at Sketch26 (index 82, 2405 lines, 2394 of them projected; task 2.19). Fusion needs a restart.
- **Scene "Gas Station" (v167).** The add-in refuses it: Extrude15, Extrude21 and Extrude22 have the warning "Profile 1
  missing". A design with a broken item is not fixed in this task.
- **Scene "Police Station" (v58).** The add-in refuses it: Group1 reports health state 5 (Unknown).

## Known defects

These are findings of this study, not features. Each one has a task in the plan.

1. **Fillet type names.** `_FILLET_TYPE` in `feature_properties.py` maps 0 to "Rule" and 1 to "Constant". The API enum
   `FilletFeatureTypes` lists `FilletFeatureType`, `RuleFilletFeatureType` and `FullRoundFilletFeatureType`, in that order.
   So a plain fillet is written as "Rule", and the mapper accepts "Rule" for that reason. The add-in can write a rule fillet
   as "Constant", and the mapper then maps it as a plain fillet. It can write a full round as "Chord". The order of the
   stubs suggests 0, 1, 2. The stubs do not give the numbers. Task 2.14 confirms the numbers in Fusion before it changes the names.
2. **Suppressed features are not built.** See section 11.
3. **Text parameters are dropped without a loss.** `read_parameters` puts them in `read_errors`. The converter reports no
   loss for them.
4. **Driven dimensions are sent as driving.** See section 7.
