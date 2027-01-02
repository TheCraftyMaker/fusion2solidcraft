# Coverage of Fusion designs

This page lists what a Fusion design can hold and how far `fusion2solidcraft` converts each part.
It is the base of the plan in `tasks/todo.md`.

## How to read the tables

Each row is one Fusion item or one option group of an item. The columns are:

- **Id:** a short name for the row. `tests/corpus/expected.json` uses it to name the rows that a corpus item proves.
- **Minipolis:** how many times the Minipolis designs use the item (`-` for none), as one count for each design, added
  with `+`: first the police station "Body", then the gas station "Body" (version 58), then "Chassis" (version 26).
  `n/c` means not counted.
  The police bundle is `fusion2solidcraft-acceptance\rerun23-1-2-construct\police-body.fusion-bundle`.
  The gas station and Chassis bundles are `minipolis-gas-body\gas-body.fusion-bundle` and
  `minipolis-chassis-2\chassis.fusion-bundle`. The counts come from the runs `phase1-police`, `phase1-gas-body` and
  `minipolis-chassis-2` on SolidCraft 0.68.0.
  For a feature type, each count gives "used / converted natively".
  Box and the two scenes have no count: see "Minipolis designs".
- **Export:** does the add-in record what a native build needs? `yes`, `part` or `no`.
- **Mapper:** does a converter mapper build it? `yes`, `part` or `no`.
- **SolidCraft:** the SolidCraft command that can carry it, from the command list of SolidCraft 0.68.0. `none found` means
  that a search found no command.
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
- The add-in: `addin/FusionBundleExport/fusion_bundle_export/` (`features/<type>.py`, `export_features.py`,
  `export_sketches.py`, `sketch_curves.py`, `export_params.py`, `export_components.py`).
- The bundle schema: `converter/fusion2solidcraft/schema/` (`features/<type>.schema.json` for each feature type).
- The mappers: `converter/fusion2solidcraft/mappers/` and the sketch modules `sketch_*.py`.
- SolidCraft 0.68.0: the command list from `solidcraft-cli commands --schemas` (1188 commands). It confirms each
  `none found` and each missing option in the rows below. Compared with 0.64.0 (1167 commands), it adds 21 commands, removes
  none and changes 112. The changes that touch a row:
  - `solid.parting_draft` drafts all walls of a body away from a parting plane (see "Draft" in the notes of section 1).
  - Each `construct.plane.*` and `construct.axis.*` command has a `reverse` option (see section 4).
  - `solid.split_body` has `trim_piece` and `trim_planes`, `solid.split_face` has `face_bodies`, `solid.pattern.path` has
    `spacing_measured` and `solid.thread` has `start_on_face`.
  - `solid.extrude`, `solid.revolve`, `solid.sweep`, `solid.coil`, `solid.combine`, `solid.move` and other commands have
    `target_features`, `body_features` or `tool_features`.
  - The schemas of `solid.hole` and `solid.loft` have a new structure. Read them again before a mapper uses them.
  - `surface.rebuild` fits B-spline faces again to a degree and span count within a tolerance. No Fusion item in the
    tables below needs it.
  - `parameters.group.*` puts parameters in groups (see section 8).
- SolidCraft 0.63.0: the command list from `solidcraft-cli commands --schemas`, the source of the first version of the rows.
- SolidCraft 0.61.0: `find_commands`, with `detail: true` for `solid.fillet`, `solid.shell`, `solid.hole`, `solid.loft`,
  `solid.chamfer` and `solid.draft`. For the other rows, the short form of the command was read. Each mapper task in the plan reads
  the full form of each command before a mapper uses it.

## Summary

| Status | Rows |
| --- | --- |
| `done` | 70 |
| `partial` | 41 |
| `no-export` | 45 |
| `no-mapper` | 6 |
| `no-sc` | 13 |
| `out` | 7 |
| Total | 182 |

The counts come from the tables below. The police design uses 51 of the 182 rows. The other 131 rows are not tested by it.
The gas station "Body" uses no row that the police design does not use. Chassis uses 7 rows that the police design does not:
Revolve, Chamfer, Mirror, rounded Shell, a split tool that is not extended, fitted splines and angular dimensions.
Each of them already has a row. Together the three designs add counts and no new row.

## 1. Solid features

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| sol-extrude-distance | Extrude: distance, one side, two sides, symmetric | 77 / 57 + 59 / 51 + 14 / 4 | yes | yes | `solid.extrude` | `done` |
| sol-extrude-through-all | Extrude: through all | - | yes | yes | `solid.extrude` `through_all` | `done` |
| sol-extrude-start-offset | Extrude: start offset | - | yes | yes | `solid.extrude` `start_offset` | `done` |
| sol-extrude-face-profile | Extrude: profile is a planar body face | 18 picks + 16 picks + 15 picks | yes | yes | `solid.extrude` `faces` | `done` |
| sol-extrude-join-profiles | Extrude: join of several profiles that touch nothing | 2 + n/c + n/c | yes | yes | `solid.extrude` (joins and new bodies) | `done` |
| sol-extrude-to-object | Extrude: to object (`ToEntity`, `OneSideTo`, `TwoSidesTo`) | - | yes | part | `solid.extrude` `to`, `to2` | `partial` |
| sol-extrude-from-object | Extrude: start from object (`FromEntityStartDefinition`) | - | yes | part | `solid.extrude` `from` | `partial` |
| sol-extrude-taper-angle | Extrude: taper angle | - | yes | yes | `solid.extrude` `taper`, `taper2` | `done` |
| sol-extrude-thin | Extrude: thin | - | yes | part | `solid.extrude` `thin`, `thickness`, `side` | `partial` |
| sol-extrude-surface | Extrude: surface (`isSolid` false) | - | yes | part | `surface.extrude` | `partial` |
| sol-extrude-new-component | Extrude: operation New Component | - | yes | part | `solid.extrude` in the new component | `partial` |
| sol-extrude-multi-sketch | Extrude: profiles of more than one sketch | - | yes | part | one `solid.extrude` for each sketch | `partial` |
| sol-extrude-text | Extrude: a sketch text as the profile | 2 / 1 + 0 + n/c | yes | yes | `solid.extrude` profiles `text_regions` | `partial` |
| sol-revolve | Revolve: angle, two sides, symmetric, full, to object | 0 + 0 + 4 / 4 | yes | yes | `solid.revolve` | `partial` |
| sol-sweep | Sweep: path, guide rail, orientation, twist, taper | - | yes | yes | `solid.sweep` | `partial` |
| sol-sweep-guide-surface | Sweep: guide surface | - | no | no | none found | `no-sc` |
| sol-loft | Loft: sections, rails, centerline, end conditions | - | yes | part | `solid.loft` | `partial` |
| sol-rib | Rib | - | yes | yes | `solid.rib` | `partial` |
| sol-web | Web | - | yes | yes | `solid.web`, `solid.rib` | `partial` |
| sol-hole | Hole: simple, counterbore, countersink, tapped, tip, extents | - | yes | yes | `solid.hole` | `partial` |
| sol-thread | Thread: cosmetic or modeled | - | yes | yes | `solid.thread` | `partial` |
| sol-primitives | Box, Cylinder, Sphere, Torus | - | yes | part | `solid.box`, `solid.cylinder`, `solid.sphere`, `solid.torus` | `partial` |
| sol-coil | Coil: revolutions and height, revolutions and pitch, height and pitch | - | yes | part | `solid.coil` | `partial` |
| sol-coil-spiral | Coil: spiral | - | no | no | none found | `no-sc` |
| sol-pipe | Pipe | - | yes | part | `solid.pipe` | `partial` |
| sol-emboss | Emboss | 10 / 0 + 10 / 0 + 0 | part | part | `solid.emboss` | `partial` |
| sol-fillet-constant | Fillet: constant radius, one or more edge sets | 11 / 4 + 8 / 4 + 3 / 1 | yes | yes | `solid.fillet` `edge_radii` | `done` |
| sol-fillet-variable | Fillet: variable radius, start and end radius | - | yes | yes | `solid.fillet` `type: variable`, `start` | `done` |
| sol-fillet-variable-mid | Fillet: variable radius with mid radii | - | yes | no | `solid.fillet` `mid` | `no-sc` |
| sol-fillet-chord | Fillet: chord length | - | yes | yes | `solid.fillet` `type: chord` | `done` |
| sol-fillet-asymmetric | Fillet: asymmetric, two distances | - | yes | yes | `solid.fillet` `type: two_distance` | `done` |
| sol-fillet-setback | Fillet: setback corner | - | no | part | `solid.fillet` `setbacks` | `no-export` |
| sol-fillet-g2 | Fillet: G2 (curvature continuity) | - | yes | no | `solid.fillet` `type: curvature` (other shape) | `no-sc` |
| sol-fillet-full-round | Fillet: full round | - | part | no | none found | `no-sc` |
| sol-rule-fillet | Rule Fillet (`RuleFilletFeature`) | - | no | no | none found | `no-sc` |
| sol-chamfer | Chamfer: equal distance, two distances, distance and angle | 0 + 0 + 2 / 0 | yes | yes | `solid.chamfer` | `done` |
| sol-chamfer-corner-type | Chamfer: corner type miter or blend | - | yes | yes | none found | `no-sc` |
| sol-shell | Shell: sharp, inside or outside thickness | 2 / 0 + 2 / 0 + 0 | yes | yes | `solid.shell` | `done` |
| sol-shell-both | Shell: equal inside and outside thickness | - | yes | yes | `solid.shell` `direction: both` | `done` |
| sol-shell-both-unequal | Shell: unequal inside and outside thickness | - | yes | no | `solid.shell` (one thickness only) | `no-sc` |
| sol-shell-rounded | Shell: rounded | 0 + 0 + 1 / 0 | yes | no | none found | `no-sc` |
| sol-draft-fixed-plane | Draft: fixed plane, one side | - | yes | yes | `solid.draft` | `done` |
| sol-draft-parting-line | Draft: parting line, two sides, symmetric | - | yes | part | `solid.parting_draft` (both sides of a plane) | `no-sc` |
| sol-scale | Scale: uniform and non-uniform | - | yes | yes | `solid.scale` | `done` |
| sol-combine | Combine: join, cut, intersect, keep tools | 7 / 4 + 2 / 2 + 2 / 1 | yes | yes | `solid.combine` | `done` |
| sol-combine-new-component | Combine: into a new component | - | yes | yes | `solid.combine`, `component.move_bodies` | `done` |
| sol-split-body | Split Body: face, body, sketch curve, tool extended | 20 / 17 + 17 / 15 + 10 / 8 | yes | yes | `solid.split_body` | `done` |
| sol-split-body-open | Split Body: tool not extended | 0 + 0 + 1 / 0 | yes | yes | `solid.split_body` `extend: false`, `tool_sheet` | `done` |
| sol-split-face | Split Face | - | yes | part | `solid.split_face` | `partial` |
| sol-silhouette | Silhouette Split | - | no | no | none found | `no-sc` |
| sol-move-bodies | Move: bodies | 2 / 2 + 1 / 1 + 0 | yes | yes | `solid.move` | `done` |
| sol-move-other | Move: faces, sketches or components | - | part | part | `solid.transform_face` | `partial` |
| sol-copy-paste | Copy and Paste body | 1 / 1 + 0 + 0 | yes | yes | `solid.move` `copy` | `done` |
| sol-remove | Remove | 24 / 24 + 24 / 24 + 18 / 18 | yes | yes | `solid.remove` | `done` |
| sol-delete-face | Delete Face | 13 / 1 + 13 / 1 + 1 / 0 | yes | part | `face.delete` | `partial` |
| sol-replace-face | Replace Face | - | yes | part | `solid.replace_face` (planar targets) | `partial` |
| sol-offset-faces | Offset Faces (Press Pull) | 17 / 7 + 17 / 7 + 6 / 4 | yes | part | `solid.offset_face` | `partial` |
| sol-mirror | Mirror: bodies, features, faces, components | 0 + 0 + 1 / 1 | yes | part | `solid.mirror`, `component.mirror` | `partial` |
| sol-pattern-rect | Rectangular Pattern | - | yes | part | `solid.pattern.rectangular` | `partial` |
| sol-pattern-circ | Circular Pattern | - | yes | part | `solid.pattern.circular` | `partial` |
| sol-pattern-on-path | Pattern on Path | - | yes | part | `solid.pattern.path` | `partial` |
| sol-pattern-compute | Pattern compute option (optimized, identical, adjust) | - | yes | no | none found | `no-sc` |
| sol-thicken | Thicken | - | no | no | `surface.thicken` | `no-export` |
| sol-boundary-fill | Boundary Fill | - | no | no | `solid.boundary_fill` | `no-export` |
| sol-derive | Derive | 1 / 1 + 1 / 1 + 0 | yes | part | `file.insert_step` (no history) | `partial` |
| sol-plastic-boss | Plastic Boss | - | yes | no | `plastic.boss` | `no-mapper` |
| sol-snapshot | Snapshot (a captured position) | - | no | no | `occurrence.move` | `no-export` |
| sol-base-feature | Base Feature (direct edits in a parametric design) | - | no | no | `file.insert_step` | `out` |
| sol-custom-feature | Custom Feature | - | no | no | none | `out` |
| sol-form | Form (T-spline body) | - | no | no | `form.*` (a different model) | `out` |
| sol-mesh | Mesh features (15 classes, for example `MeshRepairFeature`) | - | no | no | `mesh.convert`, `mesh.reduce` | `out` |
| sol-volumetric | Volumetric model features | - | no | no | none | `out` |
| sol-arrange | Arrange (2D nesting) | - | no | no | none | `out` |

Notes:

- **Combine, Split Body and Move.** Fusion keeps the target of a combine into a new component and puts the result in the
  component. The mapper combines a copy of the target and moves it there with `component.move_bodies`. A result of
  several bodies falls back, because only the copy has a known name.
  A split with a sketch curve that is not extended uses `extend: false`. SolidCraft refuses it when the curve does not cut
  through the body. A surface body cuts as a whole sheet. A solid cuts as a cut and an intersect with a copy of the target.
  Fusion also cuts with the curves that are joined to the picked sketch curve, and the mapper passes this chain as
  `curves`. The chain goes through each end that exactly one other curve shares. It includes construction curves and
  leaves out projected curves. A picked projected curve cuts on its own.
  A split by several planes of a solid tool cuts the same body again for each plane. SolidCraft 0.76.0 leaves the name on the
  largest piece, so the mapper sends `keep_name_at` with a point past the last plane. Only
  SolidCraft 0.76.0 is tested with this option.
  The bundle `body_options` proves these options.
  A move of faces goes to `solid.transform_face`. Only unit tests cover it: the Fusion API refuses a face move in a fixture
  script (`InternalValidationError : featVec.size() > 0`). A Move feature holds bodies or faces only. A sketch move is part
  of the sketch geometry, and a component move is a captured position (`sol-snapshot`).
- **Extrude.** The add-in records the targets of a to-object extent and of a from-object start, their offsets, the taper
  angles, and the wall location and thickness of a thin extrude. The bundles `extrude_to`, `extrude_taper`, `extrude_thin` and
  `extrude_other` prove the options that convert. These cases fall back:
  - To and from: an extent to a body, an extent to the far side of an entity (U25), and an offset from a target that is not flat.
  - Thin: two sides with two walls (U24), a one-sided wall on a profile with holes (U23), and a thin extrude of faces or text.
  - Surface: join, cut and intersect, through all, a second target, a taper on two sides,
    and a start or a target that is a plane or a face (U27).
  - New Component: a design in which SolidCraft lacks the component of the result bodies.
  - Several sketches: an intersect, a new body that does not lie over the profiles of one sketch, sketches that face opposite
    ways, and a one-sided thin wall on open curves.
  An extrude that mixes a sketch text with other profiles gives one `solid.extrude` for the text and one for the rest,
  because SolidCraft takes one kind in each call (U26). A join or cut converts this way when the shape check passes. A new
  body falls back, because the bodies of the two calls cannot be named. No fixture and no Minipolis item proves the text part.
  A text extrudes along the normal of its sketch, or against it when the text box turns clockwise (section 5). The texts of
  `extrude_other` (items 22 and 26) have no recorded layout, and their extrudes fall back.
  Fusion measures an offset along the normal of the target. The mapper takes the sign of the SolidCraft offset from that normal.
  The text extrudes (items 209 and 210) pick a sketch text. The mapper sends `profiles: {type: text_regions, links}` with the
  link that `sketch.text` gave. Item 210 converts and passes the shape check (a separate compare measured at most 0.0016 mm).
  Item 209 cuts `Body`, and SolidCraft refuses it because `Body` already fails SMLib's check after item 112 (`docs/acceptance-v1.md`).
  SMLib refuses a cut whose tool ends exactly on the far face of the body ("keeps faces that bound no material"). The converter
  then runs the cut once more with a tool 0.05 mm longer and records a warning. The normal check against Fusion's result still
  decides. Chassis item 9 (Extrude9) converts this way (test: `tests/converter/test_cut_end_overshoot.py`).
  SolidCraft can also leave the corners of a cut face open by less than its tolerance. It then refuses the next cut of that face
  ("SMLib's result is not a closed solid", U43), and the converter moves the face with `solid.offset_face`. Police
  item 190 (Extrude20) converts this way (test: `tests/converter/test_face_offset_retry.py`).
  The mapper names the new bodies of a text extrude in the order of the letters along the text, because SolidCraft makes
  the letters in that order and Fusion names them in another order.
- **Revolve.** The add-in records the operation, the extent (an angle, two angles, symmetric, or up to an object), the solid flag
  and the picks of the profile, the axis, the participant bodies and the target. The mapper sends `solid.revolve` with an axis
  from a sketch line, an origin axis, a construction axis, a straight edge or a cylinder, cone or torus face, and with
  `angle`, `angle2`, `direction: symmetric` or `to`. A surface revolve goes to `surface.revolve`. A symmetric angle is
  doubled, because Fusion's angle is one side and SolidCraft's is the whole angle. The bundles `revolve` and
  `revolve_surface` prove these options, and `tests/converter/test_revolve_live.py` compares the surfaces with `export.step`.
  The row stays `partial` for these cases, which fall back:
  - An operation that makes a new component, and a to-two-objects extent (`solid.revolve` has one `to`).
  - An extent to a face that lies behind the revolve. Fusion turns to the plane of the face, and SolidCraft turns until the face.
  - An extent to a face whose picked point also lies on another body. SolidCraft snaps the point to that body, and the check
    finds the wrong angle.
  A surface body has no volume in SolidCraft, so the check reads it as the 0 that Fusion records. The 4 revolves
  of Chassis convert.
- **Hole.** The add-in records the hole and tap types, the sizes, the extent, the placement, the drill direction, the
  participant bodies and the thread. The mapper sends `solid.hole` at sketch points, or at world positions with that
  direction. A tapped hole takes the minor diameter of Fusion's thread as its drill. A clearance hole keeps its ISO fastener
  when Fusion's diameter is the ISO 273 diameter; other clearance holes keep the diameter only. A hole on edges or at a
  sketch point off every face goes at its position, with no link to them. The bundles `hole`, `hole_place` and `hole_tap`
  prove these options. The row stays `partial` for these cases, which fall back:
  - A pointed hole up to an object with material past it: `solid.hole` `to` ends it flat (bundle `hole`, U30).
  - A modeled thread: SolidCraft's thread has another form (bundle `hole_modeled`, U31).
  - A target that is a body, an offset from the target, and a thread offset (U28, U29).
  A taper tapped hole takes SolidCraft's drill. No bundle holds one, and a unit test covers it.
- **Thread.** The add-in records the thread data, the ends of each threaded face and the end that a length starts from.
  Fusion changes the diameter of each threaded face, also for a cosmetic thread. An external face gets the major diameter
  and a bore gets the minor diameter. The mapper moves the face with `solid.offset_face`. It drills a bore with a drill point
  again with `solid.hole`. Then it sends `solid.thread`, with `from` for a thread with a length.
  A cosmetic thread adds no shape, so the mapper reads each thread back from SolidCraft. It compares the body, internal or
  external, the hand, the pitch, the major diameter and both ends.
  The bundles `thread` and `thread_internal` prove these options (test: `tests/converter/test_thread_live.py`).
  The row stays `partial` for these cases, which fall back:
  - A modeled thread: SolidCraft's thread has another shape (bundles `thread_modeled` and `thread_modeled_bore`, U40).
  - A thread that SolidCraft refuses, or one that reads back different from Fusion's.
  No bundle holds a taper pipe thread.
- **Box, Cylinder, Sphere and Torus.** Fusion gives no sizes and no operation for these features. The add-in records their
  faces after the feature, and the mapper takes the sizes and the operation from them. A size follows a parameter of the
  feature that has its role and value. The open side of a box gives a number and a warning. A tilted box and a torus that is
  not around the Z axis fall back (U44). The bundle `primitives_solids` proves a new body of each. A cut that removes a body
  falls back unless the faces of a box enclose that body. Only unit tests cover a join, a cut and an intersect.
  The bundle does not say which cut removes a body, and this gives two limits:
  - An earlier cut that does not remove the body can fall back too. The body is then removed one item early, and the final
    shape is correct.
  - A cut that removes a body can fall back for another reason: a tilted face, no face, a failed step check or a coil. The
    body then stays, the loss does not name it, and the final compare reports it.

  The clean solution for both is that the add-in records which bodies exist after each primitive.
- **Coil.** Fusion does not give the section, the section position or the turn direction of a coil, so the mapper takes them
  from the faces. A coil converts when it is around the Z axis, has a circular section and at least one turn, has no taper
  angle and makes a new body. The bundle `primitives_solids` proves revolutions and height. Only unit tests cover the other
  two types, a clockwise coil and the section positions inside and outside. A square or triangular section, a taper angle
  (U46), and a join, cut or intersect fall back.
- **Pipe.** A pipe with a circular section, solid or hollow, converts along a path of one sketch or of body edges, as a new
  body, join, cut or intersect. A square or triangular section, a distance along the path that stops before its end, a path of
  several sketches and the operation New Component fall back.
- **Sweep.** The add-in records the operation, the orientation, the twist, the taper and the two distances. It also records the
  curves of the path and of the guide rail, and the picks of the profile and the participant bodies.
  The mapper sends `solid.sweep`. The path is sketch curves of one or more sketches, or edges of one body. The profile is a
  sketch profile or one planar face. Both orientations, the twist and a guide rail that scales or stretches the profile convert.
  A taper of a circle at the end of a straight path becomes a `scale`. This `scale` does not follow a parameter.
  The bundles `sweep`, `sweep_path` and `sweep_rail` prove these options. A wrong twist sign, taper or orientation fails the
  shape check. The row stays `partial` for these cases, which fall back:
  - A sweep over part of its path (`solid.sweep` has no distance along the path).
  - A taper of any other profile or path (`solid.sweep` has no taper angle), and a twist or taper on both sides of the profile.
  - A taper that needs a `scale` below 0.01 or above 100.
  - A guide rail with no profile scaling, and a guide rail of body edges.
  - A surface sweep, an operation that makes a new component, and a guide surface (row `sol-sweep-guide-surface`).
- **Loft.** The add-in records the operation, the solid and closed flags, the sections with their end conditions, the rails
  and the centerline. The mapper sends `solid.loft` and keeps the result only if it has the shape of Fusion's result.
  These options convert (bundles `loft` and `loft_guides`, test: `tests/converter/test_loft_live.py`):
  - Two or more sections of sketch profiles, with free ends.
  - A planar face section, joined.
  - A cut between profile sections.
  - A sharp point section.
  - A centerline that is an arc.
  The row stays `partial` for these cases, which fall back:
  - A closed loft. `solid.loft` has no closed option (U35). SolidCraft also cannot import Fusion's body of the closed
    loft in `loft_guides`, so that body is missing and the final compare fails.
  - A tangent point end and a direction end (U36, U38). A direction end of 0 degrees differs by 0.025 mm in the fixture.
  - A tangent or smooth end. Fusion gives them only to edge sections, and SolidCraft's `continuity` gives another shape (U38).
  - Rails. SolidCraft scales the whole section along a rail, and Fusion moves only the side of the rail (U39).
  - A rail along a body edge (U37).
  - A section of body edges that do not bound one planar face.
  The edges around a planar face go to SolidCraft as that face. A fixture does not prove a conversion of this case.
- **Emboss.** The record has no emboss or deboss flag (the mapper reads it from the volume), no wrap flag and no text pick.
  The mapper takes only profiles of one sketch on one face, with zero horizontal distance, vertical distance and rotation.
  All 10 police embosses fall back: SolidCraft refuses each one with "the text is not fitting the selected target face",
  or the profile does not build.
- **Fillet.** The add-in records each edge set by kind: constant radius, chord length, variable radius (start radius, end
  radius, mid radii, the start vertex of the edge) and asymmetric (two distances, flip), with the continuity of the set.
  Several edge sets convert only when every set has a constant radius and the same continuity. A fillet with a setback
  corner falls back: Fusion's API gives no setback distances, except for a fillet of one edge, which has no corner.
  A variable fillet converts with its start and end radius; a mid radius falls back, because the curve between the radii
  differs from SolidCraft's by 0.1 % of the volume. A G2 fillet falls back: SolidCraft's curvature section differs from
  Fusion's by 0.12 mm (fixture `fillet_g2`). An asymmetric fillet converts although Fusion marks it as G2.
  Two swapped distances or end radii leave the volume, area and counts as they were. So the mapper builds an asymmetric
  or a tapered fillet both ways, keeps the one that has the shape of Fusion's result, and falls back when neither does.
  See also "Known defects" for the fillet type names.
- **Shell.** A shell with equal inside and outside thickness converts as `direction: both`. Unequal thicknesses fall back.
- **Chamfer.** The add-in records the corner type and, for each edge set, its type, distances, angle, flip flag and tangent
  chain flag. Each edge set becomes one `solid.chamfer`. SolidCraft puts the first distance on the face that faces up most and
  Fusion does not on every edge, so for a set with two values the mapper tries the flip settings and keeps the one whose shape
  matches Fusion's result. When no setting matches, the feature falls back. Fusion cuts all sets together and SolidCraft cuts
  them one after the other, so sets that meet at a vertex can give another corner. A miter or blend corner falls back (U10).
  Fusion has no vertex chamfer feature, so `solid.vertex_chamfer` has no source. A tangent chain is not proven by a fixture.
- **Patterns and mirror.** `docs/patterns-mirror.md` gives the design. A pattern or mirror of features copies the
  SolidCraft features of the input items, so each input item must convert first. A pattern or mirror of bodies converts.
  Faces fall back (U21), components have no mapping yet, and a symmetric pattern on a path falls back (U22). A symmetric
  pattern with an even quantity falls back, and so does a pattern on a path with a start point inside the path. A turn along
  a curved path converts when the centre of the body is at the start of the path. The step check compares the surfaces of
  each copy with Fusion's result, so a copy on the wrong side falls back.
  The compute option is recorded and not sent: the result check decides. The Mirror of Chassis (item 3)
  converts. The bundles `pattern`, `pattern_options` and `mirror` prove the options that convert.
- **Delete Face.** The mapper does not grow the pick. SolidCraft asks for the whole tangent chain of rounds, and its chain grows
  far beyond the faces that Fusion removes (items 137 and 139).
- **Draft.** A fixed-plane draft with one angle converts. Two angles and a symmetric angle fall back. A Fusion draft from a
  fixed parting line changes one side of the line. `solid.parting_draft` drafts both sides of its plane, so this draft falls
  back (U11). The mapper still tries `solid.parting_draft` for a parting plane or a planar parting face. It puts the walls
  that Fusion did not pick in `exclude`, and it keeps the result only when it has Fusion's shape. No corpus item converts this
  way. A moving parting line and a parting line along curves fall back.
- **Rib and Web.** The add-in records the curves, the thickness and its side, the extent, the depth, the draft angle and the fillet
  radius. The mapper builds the feature on each side of the curves and keeps the one that has the shape of Fusion's result.
  The bundles `rib_*` and `web_*` prove these options:
  - A rib of one line, a chain or a curve, up to the next face or with a depth. A line that stops before the wall is extended.
  - A web of one or more curves or chains, up to the next face or with a depth, extended to the walls or not.

  `solid.web` makes one wall for each curve, so a chain becomes a `solid.rib` along the sketch normal. A web with several
  chains becomes one feature for each chain.
  An extended web ends on the walls. At a wall that is round or oblique to the web, SolidCraft's end leaves a gap (U57). The
  mapper then gives the ends a fixed length that runs into the wall, and records a warning: these ends do not follow the walls
  when the walls move.
  The rows stay `partial` for these cases, which fall back:
  - A thickness on one side of the curves (U55).
  - A draft angle. SolidCraft has the options `draft` and `pull`, but no bundle proves how they match Fusion's.
  - A rib that reaches another body before its own. SolidCraft stops at that body (U56).
  - A rib with a depth that grows away from the walls. The end of SolidCraft's rib differs from Fusion's by 0.28 mm.
  - A rib or web whose result is not one body.

  A fillet radius goes to SolidCraft as `fillet`. No bundle proves it, because Fusion makes a rib fillet or a rib draft only with
  the Design Extension.
- **Plastic Boss.** The add-in records the types, the sizes and the sketch points of a boss, and the boss falls back. Fusion makes
  a boss only with the Design Extension. No bundle holds a boss, so only unit tests cover the record, and there is no mapper.
  `make_boss` has the cases for a mapper, but no export of them exists. `plastic.boss` lacks several
  options of Fusion's boss (U59).
- **Scale.** Uniform and non-uniform scales of bodies convert. A scale of a sketch or a component falls back.
- **Split Face.** These tools have a mapping: a plane, the surface of a face, one sketch line along a vector, and all the
  curves of one sketch. A split to the closest point, a body as the tool and a part of the curves of a sketch fall back (U50,
  U51). The face to split and a face that is the tool must be planes, cylinders, spheres, cones or tori. The mapper keeps the split
  only when the areas and centroids of its faces match Fusion's result.
- **Replace Face.** One planar target and faces of one body convert. A curved face and a surface target fall back (U52).
  Fusion gives no source faces, so the mapper takes the planar faces whose plane is not in Fusion's result.
- **Offset Faces.** The mapper takes the faces of one body. A mapping for several bodies (item 73) was tried. The offset of
  -0.05 mm removed ten times less volume than Fusion, so it was not merged.
- **Derive.** The bodies come in as a STEP import with the loss `derive.base-body`. When the STEP holds more bodies than the
  record lists (item 0: 5 bodies, one derived), the mapper finds the derived body by its name in the STEP and imports only that
  one with `body_index`. A name that is missing or repeated in the STEP, or several derived bodies in a larger STEP, still fall
  back. Test: `tests/converter/test_derive_step_bodies.py`.
- **Out of scope.** A Base Feature holds direct edits, which have no history in Fusion either: a STEP import is the right
  result. A Custom Feature runs code of another add-in. Form and mesh bodies use other geometry models. SolidCraft's Form
  is a T-spline-like tool, but the Fusion API gives no T-spline cage that SolidCraft can read. Volumetric models and
  Arrange have no SolidCraft command and no use in the target designs.

## 2. Surface features

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| srf-revolve-sweep-loft | Surface revolve, sweep and loft | - | no | no | `surface.revolve`, `surface.sweep`, `surface.loft` | `no-export` |
| srf-patch | Patch | - | no | no | `surface.patch` | `no-export` |
| srf-stitch | Stitch | - | no | no | `surface.stitch` | `no-export` |
| srf-unstitch | Unstitch | - | no | no | `surface.unstitch` | `no-export` |
| srf-trim | Trim | - | no | no | `surface.trim` | `no-export` |
| srf-untrim | Untrim | - | no | no | `surface.untrim` | `no-export` |
| srf-extend | Extend: natural, tangent, perpendicular | - | no | no | `surface.extend` | `no-export` |
| srf-ruled | Ruled surface | - | no | no | `surface.ruled` | `no-export` |
| srf-offset | Offset (surface) | - | no | no | `surface.offset` | `no-export` |
| srf-reverse-normal | Reverse Normal | - | no | no | `surface.reverse_normal` | `no-export` |
| srf-delete-face | Surface Delete Face | - | no | no | `face.delete` `heal: false` | `no-export` |

SolidCraft's `surface.extend` has the modes natural, tangent, curvature and law. Fusion's "perpendicular" extend has no
match in that list. Task 2.15 checks it before it maps the option.

## 3. Sheet metal

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| shm-rules | Sheet metal rules (thickness, K-factor, bend radius, reliefs) | - | no | no | `sheet.manage_rules` | `no-export` |
| shm-flange | Flange: base, edge, contour | - | no | no | `sheet.flange` | `no-export` |
| shm-hem | Hem: flat, open, rolled, teardrop, rope, double | - | no | no | `sheet.hem` (one form) | `no-export` |
| shm-unfold | Unfold and Refold | - | no | no | `sheet.unfold`, `sheet.refold` | `no-export` |
| shm-flat-pattern | Flat pattern | - | no | no | `sheet.flat_pattern` | `no-export` |
| shm-lofted-flange | Lofted Flange | - | no | no | not checked | `no-export` |
| shm-other | Rip, Corner Closure, Join by Bend, Fold, Cosmetic Bend | - | no | no | not checked | `no-export` |
| shm-fillet-chamfer | Sheet metal fillet and chamfer | - | no | no | not checked | `no-export` |

Fusion has six hem types. The short form of `sheet.hem` shows one length and one gap. Task 2.16 reads the full form.

## 4. Construction geometry

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| con-plane-offset-origin | Construction plane: offset from an origin plane | - | yes | yes | `construct.plane.offset` | `partial` |
| con-plane-offset-face | Construction plane: offset from a face or construction plane (side unknown) | - | yes | no | `construct.plane.offset` | `no-mapper` |
| con-plane-offset-point | Construction plane: offset through a point | - | yes | yes | `construct.plane.offset` (`through`) | `partial` |
| con-plane-angle-mid-edges-points | Construction plane: at an angle, midplane, two edges, three points | 1 / 1 + 0 + 0 | yes | yes | `construct.plane.*` | `partial` |
| con-plane-tangent-path | Construction plane: tangent, distance on a path | - | yes | yes | `construct.plane.tangent`, `.along_path` | `partial` |
| con-plane-tangent-point | Construction plane: tangent at point, angle on a curved face, perpendicular | - | yes | no | `construct.plane.*` | `no-mapper` |
| con-plane-by-plane-path | Construction plane: by plane, path (the Plane and Path objects are not recorded) | - | no | no | `construct.plane.*` | `no-export` |
| con-axis-edge-face-points-planes | Construction axis: edge, circular face, two points, two planes, normal to a face | - | yes | yes | `construct.axis.*` | `partial` |
| con-axis-line | Construction axis: by line (the line object is not recorded) | - | no | no | `construct.axis.*` | `no-export` |
| con-point-edges-planes | Construction point: two edges, three planes, edge and plane, center, point, on a path | - | yes | yes | `construct.point.*` | `partial` |
| con-point-path | Construction point: path (the Path object is not recorded) | - | no | no | `construct.point.*` | `no-export` |

`partial` here means that unit tests cover the method and the live test uses the export of
`tests/fixtures/scripts/make_construction.py` (bundle `construction`, in `tests/corpus/expected.json`). Police item 211 is a midplane between two faces. It converts,
because the pick resolver finds the larger face that holds the pick point.

The API has these methods:

- `ConstructionPlaneInput.setBy*`: Plane, Offset, Angle, Tangent, TwoPlanes, TwoEdges, ThreePoints, TangentAtPoint,
  DistanceOnPath, OffsetThroughPoint, AngleOnCurvedFace, PerpendicularToPlane, ThreeSnapPoints, Path, PathToObject.
- `ConstructionAxisInput.setBy*`: Line, CircularFace, PerpendicularAtPoint, TwoPlanes, TwoPoints, Edge,
  NormalToFaceAtPoint, NormalToFaceAtSnapPoint, TwoSnapPoints.
- `ConstructionPointInput.setBy*`: TwoEdges, ThreePlanes, EdgePlane, Center, Point, DistanceOnPath, Path, SnapPoint.

The add-in reads the definition object of each item (`ConstructionPlaneOffsetDefinition` and the others). It records the
method (the class name without `Construction<Kind>` and `Definition`), the expressions, the other values and each entity
as a pick with the definition property as its role. An entity is a face, edge, vertex, point, origin or construction plane, axis
or construction point. An offset from a face or a construction plane falls back: Fusion measures it along the normal
of the base, and SolidCraft's normal for that base is not known. An axis through a curved edge falls back too.
A path, a sketch point and a sketch curve have no mapping yet, so a method that uses one falls back.
From SolidCraft 0.68.0, each `construct.plane.*` and `construct.axis.*` command has a `reverse` option that flips the
normal or the direction. A mapper can use it for a flipped Fusion plane or axis. No mapper uses it yet.
`mappers/construction.py` maps a recorded definition. A bundle from an add-in that recorded no definition goes through the
old path in `mappers/plane.py`: an offset plane is found from its model parameters and from the sketches that lie on it.

## 5. Sketch entities

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| ske-line | Line | 2262 + 1890 + 674 | yes | yes | `sketch.line` | `done` |
| ske-arc | Arc | 122 + 106 + 58 | yes | yes | `sketch.arc.*` | `done` |
| ske-circle | Circle | 17 + 13 + 10 | yes | yes | `sketch.circle.*` | `done` |
| ske-ellipse | Ellipse | - | yes | yes | sketch ellipse | `done` |
| ske-elliptical-arc | Elliptical arc | 38 + 38 + 2 | yes | yes | drawn as an exact spline | `done` |
| ske-fixed-spline | Fixed spline | 241 + 34 + 34 | yes | yes | `sketch.spline.control_knots` | `done` |
| ske-control-point-spline | Control point spline | 2 + 2 + 8 | yes | yes | `sketch.spline.control_knots` | `done` |
| ske-fitted-spline | Fitted spline (fit points and handles) | 0 + 0 + 4 | yes | part | `sketch.spline.control_knots` | `partial` |
| ske-periodic-spline | Periodic (closed) spline | - | yes | yes | `sketch.spline.control_knots` | `done` |
| ske-conic | Conic curve | - | yes | yes | `sketch.conic` | `done` |
| ske-point | Sketch point | yes + 14 + 18 | yes | yes | `sketch.point` | `done` |
| ske-text | Sketch text | 1 + 0 + 1 | yes | part | `sketch.text` | `partial` |
| ske-projected | Projected and included geometry (edge, face, vertex) | 1864 + n/c + n/c | yes | yes | sketch projection | `done` |
| ske-construction-flag | Construction flag | yes | yes | yes | `construction: true` | `done` |
| ske-on-face | Sketch on a body face or a construction plane | 48 + 37 + 10 | yes | yes | sketch on the recorded plane | `done` |
| ske-3d-curves | 3D sketch curves (not in the sketch plane) | - | yes | part | `sketch.line3d`, `sketch.arc3d`, `sketch.spline3d` | `partial` |

Notes:

- A fitted spline is recorded as its NURBS curve and its fit points. The mapper draws the NURBS curve, so the shape is
  exact. The fit points stay sketch points and do not control the curve. SolidCraft's fit-point spline has another degree
  and another shape between the points, so it cannot replace the curve.
- Fusion records a closed spline with short end knots. The mapper repeats the end knots (`clamped` in
  `sketch_geometry.py`), which gives the same curve with one start and end point.
- A conic is recorded with its apex and rho, and `sketch.conic` takes both. A record without them is drawn as a rational
  spline of degree 2. SolidCraft has no rational spline of a higher degree.
- The curve ends that are one sketch point in Fusion are one point in SolidCraft. The bundle lists them in `joined`. A
  bundle without that list joins the line, arc and spline ends that are at the same place. When a sketch does not build
  with joined ends, the converter builds it with separate ends.
- A text in a box is recorded with its box lines, alignment, flips, style, letter spacing and ink box. The converter draws
  it in the middle of its box. It then fits the letter height, the letter spacing and the place to the ink.
  Fusion makes a capital letter exactly as high as the text height. SolidCraft uses the capital height from the font file,
  which is 0.07 % different for Arial. The converter measures an "H" and corrects the height.
- The first two lines of the text box show which way the text faces. When they turn clockwise, the text faces the back of
  the sketch, and Fusion extrudes it against the sketch normal. A flip mirrors the letters and keeps the extrude direction.
  SolidCraft has no mirrored text, so a sketch with mirrored letters is built turned over: its frame turns 180 degrees about
  the sketch x axis, and every curve keeps its place in the world.
- A text on a path stands on the path or hangs below it. On a tight arc, SolidCraft puts the letters a short distance along
  the path from their place in Fusion (0.013 mm at a radius of 37.5 mm). When that is more than the limit of the shape
  check, the extrude of the text falls back.
- A text of several lines keeps its alignment. SolidCraft has another distance between the lines and no value for it (0.27 mm
  at a height of 6 mm in Arial). The report has a warning, and the extrude of the text falls back.
- The report names each text that is not drawn or that loses an option:
  - a text that Fusion spreads over its path
  - a text on a path with extra letter spacing or a flip
  - a second text that faces the other way
  - an underlined text
- A bundle without the text layout needs one text with a box that is parallel to a sketch axis. The "TCM" text of Chassis
  Sketch4 is not drawn, because its box is at 0.26 degrees and the bundle has no angle. A new export of the design records its layout.
- A curve that leaves the sketch plane is drawn in space. Lines and arcs are exact. A spline or a conic goes through 49 points
  on the curve, with a loss. SolidCraft has no command for a circle or an ellipse that leaves the plane.
  A construction or reference curve in space becomes a normal curve, with a loss.

## 6. Sketch constraints

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| cst-coincident | Coincident | 183 + 132 + 84 | yes | yes | `sketch.constraint.coincident` | `done` |
| cst-symmetry | Symmetry | 209 + 184 + 86 | yes | yes | `sketch.constraint.symmetry` | `done` |
| cst-perpendicular | Perpendicular | 102 + 94 + 34 | yes | yes | `sketch.constraint.perpendicular` | `done` |
| cst-offset | Offset (and `Offset2`, `TwoSidesOffset`) | 49 + 49 + 7 | yes | yes | `sketch.offset` | `done` |
| cst-horizontal-vertical | Horizontal, Vertical (line) | 59 + 51 + 10 | yes | yes | `sketch.constraint.horizontal`, `.vertical` | `done` |
| cst-points | Horizontal Points, Vertical Points | - | yes | yes | `sketch.constraint.horizontal`, `.vertical` with `points` | `done` |
| cst-midpoint | MidPoint | 24 + 17 + 28 | yes | yes | `sketch.constraint.midpoint` | `done` |
| cst-collinear | Collinear | 23 + 23 + 6 | yes | yes | `sketch.constraint.collinear` | `done` |
| cst-parallel | Parallel | 22 + 22 + 11 | yes | yes | `sketch.constraint.parallel` | `done` |
| cst-tangent | Tangent | 19 + 19 + 16 | yes | yes | `sketch.constraint.tangent` | `done` |
| cst-concentric | Concentric | 8 + 8 + 0 | yes | yes | `sketch.constraint.concentric` | `done` |
| cst-equal | Equal | - | yes | yes | `sketch.constraint.equal` | `done` |
| cst-fix | Fix | - | yes | yes | `sketch.constraint.fix` | `done` |
| cst-smooth | Smooth (G2) | - | yes | yes | `sketch.constraint.curvature` | `done` |
| cst-pattern-rect | Rectangular Pattern | 1 + 1 + 1 | yes | yes | `sketch.pattern.rectangular` | `done` |
| cst-pattern-circ | Circular Pattern | - | yes | yes | `sketch.pattern.circular` | `done` |
| cst-polygon | Polygon | - | yes | yes | `sketch.constraint.polygon` | `done` |
| cst-to-surface | Coincident To Surface, Perpendicular To Surface | - | yes | yes | `sketch.project` and a constraint to its line | `done` |
| cst-planar-surface | Line On Planar Surface, Line Parallel To Planar Surface | - | yes | yes | `sketch.project` and a constraint to its line | `done` |

The police run drops 72 constraints (`fusion/sketch.constraint-dropped`). 25 of them are "45 degrees of freedom left" on
Sketch2. A dropped constraint does not change the geometry, because each curve is drawn where Fusion recorded it.

A pattern becomes one `sketch.pattern` step, and the converter then looks for each copy at its recorded place. When a copy is
not there, or an instance is suppressed, the copies are drawn as recorded, with a loss. The same applies to a pattern of sketch
points, conics or elliptical arcs, because the converter cannot check the place of these copies. A bundle whose pattern has no count
and spacing needs a new export for a native pattern.

SolidCraft gives the copies of a pattern and the curves of an offset chain ids that show only in the built sketch. The
converter finds these curves by their geometry and adds their constraints and dimensions in a second batch. When that batch
moves the sketch, the converter goes back to the sketch before it.

A constraint to a plane or a flat face goes to the line that the surface makes in the sketch (`sketch.project`). That line
follows the surface. A curved face gives a loss.

When SolidCraft refuses a constraint, the sketch is built without it, with a loss. A refused curvature constraint becomes a
tangent constraint.

## 7. Sketch dimensions

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| dim-linear | Linear (horizontal, vertical, aligned) | 6 + 4 + 8 | yes | yes | `sketch.dimension` | `done` |
| dim-offset | Offset | 41 + 41 + 31 | yes | yes | `sketch.dimension` | `done` |
| dim-offset-curves | Offset curves | 48 + 48 + 7 | yes | yes | `sketch.offset` distance | `done` |
| dim-diameter-radial | Diameter, Radial | 2 + 2 + 1 | yes | yes | `sketch.dimension` `diameter`, `radius` | `done` |
| dim-angular | Angular | 0 + 0 + 2 | yes | yes | `sketch.dimension` `angle` | `done` |
| dim-ellipse | Ellipse major and minor radius | - | yes | yes | `sketch.dimension` `major`, `minor` | `done` |
| dim-concentric-tangent | Concentric circle, tangent distance, linear diameter | - | yes | yes | `sketch.dimension`, with `far` or `type: diameter` | `done` |
| dim-to-surface | Distance from a point or a line to a surface | - | yes | yes | `sketch.project` and `sketch.dimension` | `done` |
| dim-driven | Driven (reference) dimension | - | yes | yes | `sketch.dimension` `driven` | `done` |
| dim-formula | A dimension whose expression is a formula | - | yes | yes | expression field | `done` |

A dimension expression that names parameters or units goes to SolidCraft as an expression, so it stays linked. A formula of
numbers only (`5+5`) takes the unit that makes it equal the recorded value (`mm`, `cm`, `in`, `deg`, `rad`) and also goes
as an expression. When no unit fits, the dimension gets the recorded value. When SolidCraft refuses the expression, it gets
the recorded value and a loss (`dimension_value` and `FormulaSteps` in `sketch_values.py`). An offset distance always uses
the recorded value of a numbers-only formula. The police bundle has no formula of numbers only: its 97 dimensions are linked as before.
SolidCraft reads a dimension between two lines as an angle when the lines are not parallel to within approximately 1e-9 rad.
Thus the mapper draws sketch points with 12 decimals in mm, and short lines stay parallel. When SolidCraft still asks for an
angle, the dimension measures from the start of the first line.

A driven dimension stays driven. A driving dimension that the other constraints already determine becomes driven, with a loss.
A tangent distance does not record which edge of a circle it measures. The mapper calculates the edge from the value. When no
edge gives the value, the dimension is a loss. For a linear dimension of a bundle without an orientation, the mapper finds the
axis in the same way.

## 8. Parameters

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| par-user | User parameter, numeric, with expression and unit | 2 + 2 + 9 | yes | yes | `parameters.add` | `done` |
| par-user-comment | User parameter comment and favorite flag | - | no | no | `parameters.add` `comment`, `favorite` | `no-export` |
| par-text | Text parameter | - | no | no | `parameters.add` (text) | `no-export` |
| par-model-field | Model parameter as a feature field expression | 441 + 374 + 138 | yes | part | expression fields | `partial` |
| par-model-name | Model parameter name kept as a SolidCraft parameter | 441 + 374 + 138 | yes | no | `parameters.list` names feature fields | `no-mapper` |

The mapper links a model parameter to a field by its role (`AlongDistance`, `AgainstDistance`, `Radius` for a one-set
fillet, `innerThickness`, `Depth`, `distance`). A field with no known role gets the recorded expression.
The acceptance test shows that `body_wall_thickness` drives only the sketch dimension `d1` in the police design.
The Fusion API has no user parameter groups. SolidCraft 0.68.0 has `parameters.group.create`, `.assign`, `.rename`
and `.delete`. A mapper can use them to group the model parameters by component or by feature, as Fusion's parameter
dialog shows them. No row needs them.

## 9. Components, occurrences and joints

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| cmp-occurrence | Component, occurrence, transform | 2 / 2 + 2 / 2 + n/c | yes | yes | `component.create`, `occurrence.copy`, `.move` | `done` |
| cmp-fallback-bodies | Bodies kept in their Fusion component | 43 | yes | yes | `component.move_features` (fallback) | `done` |
| cmp-nested-occurrences | Nested occurrences | - | yes | no | `component.create` `parent` | `no-mapper` |
| cmp-grounded-flag | Grounded flag | - | no | no | `component.create` `grounded` | `no-export` |
| cmp-external | External (linked) component, not a derive | - | no | no | not checked | `no-export` |
| cmp-joint | Joint: rigid, revolute, slider, cylindrical, pin-slot, planar, ball | - | no | no | `joint.create` | `no-export` |
| cmp-joint-limits | Joint limits and values | - | no | no | `joint.create` `limits`, `values` | `no-export` |
| cmp-as-built-joint | As-built joint | - | no | no | `joint.as_built` | `no-export` |
| cmp-joint-origin | Joint origin | - | no | no | `joint.origin` | `no-export` |
| cmp-rigid-group | Rigid group | - | no | no | `joint.rigid_group` | `no-export` |
| cmp-motion-link | Motion link | - | no | no | `joint.motion_link` | `no-export` |
| cmp-contact-set | Contact set | - | no | no | `contact.create`, `contact.edit` | `no-export` |
| cmp-motion-study | Drive joints and motion studies | - | no | no | none | `out` |

Motion studies are animations, not geometry. They are out of scope.

## 10. Appearances and materials

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| app-material | Physical material of a body or component | - | no | no | `material.assign`, `material.create` | `no-export` |
| app-body | Appearance of a body | - | no | no | `appearance.assign` `bodies` | `no-export` |
| app-face | Appearance of a face | - | no | no | `appearance.assign` `faces` | `no-export` |
| app-component | Appearance of a component or occurrence | - | no | no | `appearance.assign` `components` | `no-export` |

Fusion's library names and SolidCraft's library names differ. A mapping table is part of task 3.6.

## 11. Timeline and design structure

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| tl-order-names | Timeline order, item names, body names | 236 + 193 + 73 | yes | yes | feature `name` | `done` |
| tl-health-gate | Health gate (refuse a broken design) | 236 + 193 + 73 | yes | yes | not needed | `done` |
| tl-linked | Linked features | 1 / 1 | yes | part | as the source feature | `partial` |
| tl-suppressed-feature | Suppressed feature | - | yes | part | `timeline.suppress` | `partial` |
| tl-suppressed-sketch | Suppressed sketch | - | yes | yes | `timeline.suppress` | `partial` |
| tl-groups | Timeline groups | - | yes | no | `timeline.group` | `no-mapper` |
| tl-marker | Rollback marker position | - | no | no | `timeline.rollback` | `no-export` |
| tl-body-visibility | Body visibility (hidden bodies) | 1 + 13 + 0 | yes | yes | hidden in the `.sc` file | `done` |
| tl-direct-design | Direct design (no timeline) | - | no | no | `file.insert_step` | `no-export` |

A linked feature is read through the feature it comes from. The mapper refuses an item with more than one source.
Police item 187 (Extrude42) is linked and converts.

A face pick is a world point that SolidCraft snaps to the nearest face. The converter sends the point only when it is on no
other face, with the exceptions below. A planar face with straight edges that lacks the point does not count.
A Fusion NURBS face matches the one
analytic face at the point when the areas differ by less than 1 %. A point on the edge between two faces is replaced by the
centroid of the face that matches. A point that lies on the one matching face (within 1e-6 mm) goes to that face when every
other face is at least 100 times farther away, for example a cone with two chamfer planes 0.0014 mm beside it (Chassis items 14,
15, 19 and 20). A plane that `body_topology` gives without a normal gets its normal from its boundary edges. A face with no
surface description, such as a spline, still blocks this rule.
With SolidCraft 0.63 or later, `inspect.face_kernel_info` also confirms the edges of a planar
face with circular edges, so such a face is judged too. A face with an ellipse or spline edge, a pick on a cylinder or other
curved face, and an edge pick stay strict.

A suppressed feature is built at its place in the timeline and then suppressed with `timeline.suppress`, so the user can turn
it on later. Its report status is `suppressed`. Nothing is checked, because Fusion gives no result bodies for a suppressed
feature. The old outcome stays (fallback, with the loss "the item is suppressed in
Fusion, so it changes nothing"), in these cases:

- the mapper needs the result bodies, for example the body names of a new-body extrude;
- the design has components, because Fusion does not say which component a suppressed item belongs to;
- SolidCraft refuses a step or gives no feature id (the converter then restores the design before the item).

A suppressed sketch is built and suppressed after the last item, so a suppressed feature that uses it can be built first.
The fixture `timeline.fusion-bundle` proves both cases live: the four suppressed items convert as `suppressed`, the final compare
passes, and turning them on gives the volume of the Fusion design. The police design has no suppressed item.

## 12. Configurations

| Id | Item | Minipolis | Export | Mapper | SolidCraft | Status |
| --- | --- | --- | --- | --- | --- | --- |
| cfg-rows | Configuration rows with parameter and suppress columns | - | no | no | `config.row`, `config.column` | `no-export` |
| cfg-columns-look | Columns for appearance, material, visibility | - | no | no | `config.column` `appearance`, `material` | `no-export` |
| cfg-columns-other | Columns for theme, thread, insert, plastic rule, sheet metal rule, property, joint snap | - | no | no | none found | `no-sc` |

The API has configurations (`ConfigurationTopTable`, `ConfigurationRow`, `ConfigurationParameterColumn`,
`ConfigurationSuppressColumn` and others). SolidCraft's `config.column` takes a parameter, a feature, a joint, a material,
an appearance or a folder.

## Minipolis designs

Three designs have a count in the tables above. Their results on SolidCraft 0.76.0:

- **Police station "Body".** 236 timeline items: 126 converted, 62 fallback, 48 sketches. The final compare passes.
- **Gas station "Body" (v58).** 193 timeline items: 112 converted, 44 fallback, 37 sketches. The final compare passes.
  13 bodies are hidden in Fusion.
- **Chassis (v26).** 73 timeline items: 43 converted, 20 fallback, 10 sketches. The final compare passes. Of the fallbacks,
  6 are picks that do not resolve, 9 are SolidCraft refusals (Chamfer4 is one of them), 2 fail because the body Chassis
  already fails SMLib's check before the feature (items 22 and 61), 1 has no mapping (rounded Shell), and Extrude4
  (item 48) falls back because SolidCraft does not draw a text of Sketch4.
  Chamfer3 (item 43) falls back because Fusion reports no edges
  for its two edge sets, with the marker before the item or after it. The add-in lists such an edge set as unreadable,
  and the fallback message names it. The two faces that the feature created are the only trace of the edges.
  Item 22 depends on one refusal. SolidCraft cannot cut Extrude10 natively: two of its four tool faces have edges 3e-5 mm
  from edges of the body, and SMLib cannot relate them. The fallback then imports Fusion's body, which holds edges shorter
  than 0.005 mm, so SMLib's check fails it. `body.repair` cannot fix this,
  and a second import at a finer tolerance does not help this body. The body from the fallback of Fillet2 (item 49) also has
  edges shorter than 0.005 mm. The second import repairs it, so items 51 and 52 convert. Item 61 changes the body from the
  fallback of Chamfer4 (item 60). SMLib also finds coincident edges in that body, and a finer tolerance does not repair that.

Three designs have no count:

- **Box (v27).** Fusion stops responding after the export call, in two tries through the Fusion MCP, and no bundle exists.
  The user's export with the add-in stops at Sketch26 (index 82, 2405 lines, 2394 of them projected; task 2.19). Fusion needs a restart.
- **Scene "Gas Station" (v167).** The add-in refuses it: Extrude15, Extrude21 and Extrude22 have the warning "Profile 1
  missing". A design with a broken item is not fixed in this task.
- **Scene "Police Station" (v58).** The add-in refuses it: Group1 reports health state 5 (Unknown).

## Known defects

These are findings of this study, not features. Each one has a task in the plan.

1. **Fillet type names.** Fusion's `FilletFeatureTypes` numbers a plain fillet 0, a rule fillet 1 and a full round 2. The
   add-in writes them as `Standard`, `RuleFillet` and `FullRound`. Bundles of an older add-in wrote 0 as `Rule` and 1 as
   `Constant`, so the mapper still reads `Rule` and `Constant` as a plain fillet. A rule fillet has no edge sets, so an old
   bundle that holds one falls back.
2. **Some suppressed items are not built.** See section 11.
3. **Text parameters are dropped without a loss.** `read_parameters` puts them in `read_errors`. The converter reports no
   loss for them.
