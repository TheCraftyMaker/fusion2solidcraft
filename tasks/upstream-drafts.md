# SolidCraft upstream report drafts (not sent)

These drafts collect the SolidCraft gaps and refusals that the converter meets. Nobody sent any of them.
The user decides what goes to the SolidCraft maintainers, and when. Each draft needs the item in "Needs" before it is sent.

Drafts U1 to U7 and U19 come from runs on SolidCraft 0.61.0. A police run on 0.63.0 gives the same fallbacks, and some
messages have new wording. Before a draft is sent, repeat its message on the installed SolidCraft.
Drafts U1 to U7 come from the fewer-fallbacks plan (`tasks/todo-v2.md`).
Drafts U8 to U18 come from the coverage study (`docs/coverage.md`).

## Refusals and defects seen on the police design

- **U1. Boolean refusals on a join and a cut.** A two-sided join of two profiles (item 112) fails with "no radial sector
  of the edge takes the new edge use". Item 191 fails with "the radial sector search at a common edge found no face use of
  the other operand". Item 216 fails with "SmBrep::Test #71 Point: Edge endpoints within face domain".
  Needs: a repro design for 191 and 216. For 112, see U6.
- **U2. Offset curve end in a sketch.** Withdrawn. The converter now draws the curve as Fusion recorded it (`todo-v2.md`).
- **U3. Fillet regression from 0.60.1 to 0.61.0.** Fillet1 (item 22) and Fillet9 (item 115) built on 0.60.1 and failed
  on 0.61.0 with "trim_leaks". Item 22 now converts with `edge_radii`. Item 115 still fails.
  Needs: the body before item 115 as a repro, and a check that 0.60.1 builds it.
- **U4. Offset faces and shell refusals.** The messages are these:
  "the body built is not a manifold solid" (24, 25, 176), "an edge tolerance over 1 mm in SMLib" (85, 172, 173),
  "the face may move in too far" (127), "a blend on a moved face whose section is no circle" (129),
  "no certified bound" (142). Also: an offset of -0.05 mm on faces of several bodies (item 73) removes ten times
  less volume than Fusion. Needs: one repro for each class.
- **U5. Union of two solids.** Items 222 and 224: "an edge where more than two faces meet whose faces do not read in order".
  Needs: a repro.
- **U6. A sketch region gives a body that fails SMLib's check.** Profile 6 of Sketch25 belongs to police item 112.
  Extruded alone as a new body, it fails "SmFace::Test #34 Face has partially Coincident Edges". Fusion's own body fails the same test.
  `body.repair` cannot clear it, and every later operation on the body is refused. Ask for: an operation that accepts such
  an input, or a repair. Needs: the sketch as a repro (`results/112.step` and the Sketch25 curves).
- **U7. `solid.fillet` parameter `edge_radii` has no description.** The full parameter notes (`detail: true`) still do not
  explain it. The converter uses it with `tangent_chain: false` (`docs/conversion-rules.md`, "Fillets with several edge sets").
- **U19. Delete Face grows the chain too far.** For items 137 and 139, `face.delete` asks for the whole tangent chain of
  rounds. The chain that it removes is far larger than the three faces that Fusion removes. Needs: a repro.

## Missing commands and options (from the coverage study)

The command list of SolidCraft 0.68.0 still lacks each command and option in this table, except U17 and part of U11.
Before a draft is sent, read the full parameter notes (`find_commands` with `detail: true`) of its command.
The study read only the short form for some commands. "Seen" says which form was read.

| Draft | Fusion function | What SolidCraft lacks | Seen |
| --- | --- | --- | --- |
| U8 | Silhouette Split | No command found | search |
| U9 | Sweep with a guide surface | `solid.sweep` takes rails, no guide surface | short form |
| U10 | Chamfer corner type miter or blend | `solid.chamfer` has no corner option | `detail: true` |
| U11 | Draft with two angles or a symmetric angle; draft of one side of a parting line | `solid.draft` takes one angle, and `solid.parting_draft` drafts both sides of its plane | command list, dry run on a box |
| U12 | Rounded shell | `solid.shell` has no corner option | `detail: true` |
| U13 | Pattern compute option (optimized, identical, adjust) | The pattern commands have no such option | full schema |
| U14 | Full round fillet and rule fillet | `solid.fillet` has no full round type and no rule selection | `detail: true` |
| U15 | Spiral coil | `solid.coil` takes revolutions, height and pitch only | short form |
| U16 | Configuration columns: theme, thread, insert, plastic and sheet rules, property, joint snap | Not in `config.column` | short |
| U17 | Contact sets | Withdrawn: `contact.create` and `contact.edit` make contact sets | command list |
| U18 | Surface extend, perpendicular mode | `surface.extend` modes are natural, tangent, curvature, law | short form |
| U20 | Revolve up to two objects, or to the plane of a face | `solid.revolve` has one `to`, and it turns until the face | `detail: true` |
| U21 | Pattern and mirror of faces | `solid.pattern.*` and `solid.mirror` take features, bodies or components, no faces | full schema |
| U22 | Pattern on path, symmetric | `solid.pattern.path` has no symmetric option | full schema |
| U23 | Thin extrude on one side of a profile with holes | `side` is one value, and each loop takes it from its own inside | `detail: true` |
| U24 | Thin extrude on two sides with two walls | `solid.extrude` has one `side` and, but for `two_sides`, one `thickness` | `detail: true` |
| U25 | Extrude to a body, or to the far side of an entity | `to` takes a face, vertex, point or plane, and no solution choice | `detail: true` |
| U26 | Extrude of a sketch text together with other profiles | `profiles` takes either regions or `text_regions`, not both | `detail: true` |
| U27 | Surface extrude through all, from an entity or to a plane | `surface.extrude` has no `through_all` or `from`, and its `to` takes a point | `detail: true` |
| U28 | Tapped hole, thread offset | `solid.hole` has `thread_depth` but no offset of the thread from the entry face | `detail: true` |
| U29 | Hole up to a body, or with an offset from the target | `solid.hole` `to` takes a face, a point or a plane, and no offset | `detail: true` |
| U30 | Hole up to an object, with a drill point | `solid.hole` `to` ends the hole flat and does not apply `tip_angle`; Fusion puts the point past the object | A 4 mm hole to a plane, 118 deg |
| U31 | Tapped hole, modeled thread | The `modeled` thread has a different volume and area from Fusion's modeled thread | M6x1 6H, 3 mm deep |
| U32 | Sweep over part of the path (distance) | `solid.sweep` has no distance along the path | `detail: true` |
| U33 | Sweep with a taper angle | `solid.sweep` has a linear `scale` only, no offset of the profile | `detail: true` |
| U34 | Sweep with a guide rail, no profile scaling | `rail_fit` is `scale` or `stretch`; both change the profile's size | `detail: true` |
| U35 | Loft, closed | `solid.loft` has no closed option | `detail: true` |
| U36 | Loft, direction end with a takeoff angle from the section's normal; weight of a tangent, smooth or point tangent end | `leave` turns against the free loft; `continuity` and `tip` have no weight | `detail: true` |
| U37 | Loft, rail along a body edge | `solid.loft` rails take sketch curves only | `detail: true` |
| U38 | Loft, direction, tangent, smooth and tangent point ends with Fusion's shape | `leave`, `continuity` and `tip` give another shape | fixtures `loft_ends`, `loft` |
| U39 | Loft, a rail that moves only its side of the section | A `solid.loft` rail scales the whole section | fixture `loft_guides` |
| U40 | Thread, modeled | The `modeled` thread of `solid.thread` has another shape than Fusion's modeled thread | fixtures `thread_modeled`, `thread_modeled_bore` |
| U41 | Offset the cone of a drill point | `solid.offset_face` refuses the face: "no certified bound" for how far its neighbours extend | A 4.917 mm hole, 8 deep, 118 deg; offset the cone by -0.03 mm |
| U42 | STEP import of a body with edges shorter than the stated tolerance | `file.insert_step` reads the body as stated and calls it faulty (`SmEdgeuse::Test #11`, `SmEdge::Test #7`); `body.repair` has no repair for it. Read at 0.001 mm, the same file passes the check | A Fusion body with edges of 0.0038 mm in a file that states 0.01 mm |
| U43 | Cut a face that a cut made | The first cut leaves the corners of the new face 0.000016 mm open, and `body.repair` finds nothing to repair. The next cut of that face fails: "SMLib's result is not a closed solid". A STEP export and import of the body does not help | Import the police `results/185.step` in 0.69.1, cut the face at (22.588, -0.6, 3.734) by 0.2 mm, then cut the new face at (22.388, -0.6, 3.734) by 0.2 mm. The pocket has a face 0.0002 mm high next to it. A box with such a step does not fail |
| U44 | Orientation of a box and a torus | `solid.box` has no rotation and `solid.torus` has no axis | A box on a tilted face; a torus on the XZ plane |
| U45 | Section of a pipe | `solid.pipe` takes a round section only | A Fusion pipe with a square or triangular section |
| U46 | Taper angle of a coil | `solid.coil` has no taper angle | A Fusion coil with a taper angle |
| U50 | Split Face to the closest point | `solid.split_face` has no closest-point projection | `detail: true` |
| U51 | Split Face by a part of the curves of a sketch | `solid.split_face` takes all the curves of a sketch, with no curve list | `detail: true` |
| U52 | Replace Face on a curved face or with a surface target | `solid.replace_face` takes planar faces and a plane or a parallel face | `detail: true` |
| U55 | Rib and web with the thickness on one side of the curve | `symmetric` of `solid.rib` and `solid.web` is about the growth, and the thickness is always centered | `detail: true`; fixtures `rib_one_side`, `web_one_side` |
| U56 | Rib up to the next face of its own body | The rib stops at another body in its way, also when `participants` names only the target | fixture `rib_other_body` |
| U57 | Web that ends on a round or oblique wall | The `support` end is cut square to the curve and leaves a wedge of up to 1 mm open | fixtures `web_oblique`, `web_round_cup` |
| U58 | Extend a rib along the sketch normal to the walls | `extend: true` changes nothing with `direction: "normal"` | A rib 0.5 to 7 mm from the wall |
| U59 | Plastic boss: counterbore and countersink hole, step alignment, tip radius, hole draft, second side | `plastic.boss` has one diameter, one plain hole, a draft, a root fillet and ribs | `detail: true` |

## Defects in the compare and the import cache

- **U53. `inspect.compare` meshes a flat face wrongly at some tolerances.** Versions 0.70.0 and 0.75.0. The compare reports a deviation
  of 1 mm for two bodies whose volumes agree to 1e-11 mm3. The sampled area (`deviation.a_to_b.area_mm2`) shows the fault, because it
  differs from the exact area (`a.area_mm2`).
  Small repro, one file: import the Chassis `results/45.step` two times, then run `inspect.compare` on the two bodies. The exact area
  is 2187.822 mm2. On 0.75.0 the sampled area is 2162.233 at tolerance 0.01, 2164.511 at 0.009, 2174.229 at 0.005 and
  2187.823 at 0.008.
  Repro of the 1 mm: import `results/43.step` with an empty import cache, make the cut of item 45 (Extrude19), import
  `results/45.step` and compare at 0.01. The deviation is on the flat face at x = 20.2357553403771, which has 22 edges. It is
  0.00014 mm at 0.008. The saved design gives the same result each time that it opens.
  Ask for: a correct mesh of this face, or a warning when the area of the mesh differs from the exact area.
- **U54. A body from the import cache differs from the body that the reader makes.** Versions 0.70.0 and 0.75.0. `file.insert_step` keeps
  imports in `%LOCALAPPDATA%\SolidCraft\imports`. After the same cut, the area of one face is 20.356083880565 mm2 with a new import and
  20.356083892834 mm2 with a cached import. With U53, the same commands thus give two different answers. A comment in the
  STEP file makes the import new. `doc.open` has `reuse_import`, but `file.insert_step` refuses it.
  Ask for: the same body from the cache and from the reader, and `reuse_import` in `file.insert_step`.

## Sketch texts, patterns and 3D curves

Version 0.78.0. The fixture bundles `sketch_text`, `sketch_patterns` and `sketch_3d` have the Fusion side of each item.

- **U60. The capital height of a text comes from the font header.** `sketch.text` with `height: 6` and the font Arial draws an "H" of
  5.996 mm. The header of the font says 1467 units, and the letter has 1466.
  Ask for: letters whose measured capital height is the requested height.
- **U61. A text on a path has no offset along the path.** On an arc with a radius of 37.5 mm, a centered text is 0.013 mm along the arc
  from its place in Fusion. No field moves it. `at` has no effect with `path`.
  Ask for: an offset along the path.
- **U62. No mirrored text.** Fusion has a horizontal and a vertical flip. The converter turns the frame of the sketch over. Thus one
  sketch cannot hold a normal text and a mirrored text.
  Ask for: `flip_horizontal` and `flip_vertical` in `sketch.text`.
- **U63. A text cannot fill its path.** Fusion can spread the letters over the full length of the path.
  Ask for: an `align` value for this.
- **U64. A sketch pattern cannot leave out an instance.** Fusion can suppress single copies.
  Ask for: a list of instances to leave out in `sketch.pattern.rectangular` and `sketch.pattern.circular`.
- **U65. No exact spline in space.** `sketch.spline3d` takes points that the curve goes through. `sketch.spline.control_knots` takes the
  exact control points and knots, only in the sketch plane. No command draws a circle or an ellipse that leaves the plane.
  Ask for: the fields of `control_knots` for a curve in space.
- **U66. A distance between almost parallel lines is refused.** `sketch.dimension` on two almost parallel lines says
  "expected an angle, got a length". The value has a length unit.
  Ask for: a distance when the value is a length and the lines are parallel within the solver tolerance.
- **U67. A text has no line spacing.** Two lines of Arial at a height of 6 mm are 0.27 mm from their distance in Fusion.
  Ask for: a line spacing field in `sketch.text` and `sketch.edit_text`.

The text of each draft, when it is sent, follows this form:

```text
SolidCraft version: <the installed version>
Function: <the Fusion function and its option>
What I want to do: rebuild a Fusion feature of this kind with its parameters, so it stays editable.
What happens: <no command | the command has no option for X>
Repro: <a small design or the steps>
```
