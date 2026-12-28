# Patterns and mirror: design

This note gives how the add-in records Fusion's Rectangular Pattern, Circular Pattern, Pattern on Path and Mirror, and how
the converter maps them to SolidCraft 0.68.0. It covers the rows `sol-mirror`, `sol-pattern-rect`, `sol-pattern-circ`,
`sol-pattern-on-path` and `sol-pattern-compute` of `docs/coverage.md`.

## What Fusion gives

The four classes share these properties:

- `inputEntities`: features, bodies, faces or occurrences. All entities are of one type.
- `patternEntityType` (not on Mirror): faces, features, bodies, occurrences or construction geometry.
- `patternComputeOption`: optimized, identical or adjust. It applies only to a pattern of features.
- `patternElements`: one element for each instance, with `id`, `isSuppressed` and `transform`.

Each class adds its own options:

| Class | Options |
| --- | --- |
| `RectangularPatternFeature` | `directionOne`, `directionTwo` (vectors), `quantityOne`, `quantityTwo`, `distanceOne`, |
| | `distanceTwo`, `isSymmetricInDirectionOne`, `isSymmetricInDirectionTwo`, `patternDistanceType` (extent or spacing) |
| `CircularPatternFeature` | `axis` (an axis, a line, a circular edge or a face), `quantity`, `totalAngle`, `isSymmetric` |
| `PathPatternFeature` | `path` (sketch curves or edges), `quantity`, `distance`, `startPoint` (0 to 1), `isFlipDirection`, |
| | `isOrientationAlongPath`, `isSymmetric`, `patternDistanceType` |
| `MirrorFeature` | `mirrorPlane` (a construction plane or a planar face), `isCombine` |

The fixtures `pattern`, `pattern_options` and `mirror` show these points:

- The enum numbers are: `PatternEntityTypes` 0 faces, 1 features, 2 bodies, 3 occurrences, 4 construction geometry;
  `PatternComputeOptions` 0 optimized, 1 identical, 2 adjust; `PatternDistanceType` 0 extent, 1 spacing.
- The roles of the model parameters are `countU`, `CountV`, `uSpaceDistance` and `vSpaceDistance` (rectangular),
  `TotalAngle` (circular) and `PathPatternDelta` (path).
- The ids of the elements are 0 to n - 1. A rectangular pattern counts along direction one first. A suppressed element stays
  in the list. Fusion takes a change of a suppressed element only with the timeline marker just before the pattern.
- The transforms of a rectangular pattern and of a pattern on a path are the positions of the copies. The transform of a
  circular element is wrong: it has the turn of the next instance (100 and 150 degrees for copies at 50 and 100).
- The quantity of a symmetric pattern is the number of all instances. With an even quantity, one side has one copy more: the
  positive side of a rectangular pattern, and the negative side of a circular pattern.
- The distance of a symmetric rectangular extent goes to each side, so the span is two times the distance. The angle of a
  symmetric circular pattern is the whole span.
- A partial arc turns about the direction of the recorded axis line, for an axis, a cylinder face and a circular edge.
- When a script does not set direction two, it has the quantity 3 and the distance 0. Fusion then makes three bodies
  in each place.
- A start point inside the path changes the step between the copies. On a path of length L, a spacing d with the start
  point s gives copies `d - s * L` apart. A flip counts s from the end of the path. A flip with the start point 0 is an error.
- A pattern that turns along the path turns each copy relative to the path direction at the point nearest the centre of the
  body. SolidCraft uses the direction at the start of the path.
- A mirror of features or bodies reads its compute option and its two elements without an error. Both transforms are the
  identity.

## What SolidCraft 0.68.0 takes

- `solid.pattern.rectangular`: `features`, `bodies` or `components`; `dir1`, `count1`, `spacing1`, `dir2`, `count2`,
  `spacing2`; `distance1` (`count_spacing` or `count_extent` with `extent1`); `alignment` (`center` for a symmetric
  direction); `skip`; `body_names`.
- `solid.pattern.circular`: `axis` (X, Y, Z, a construction axis, `{origin, dir}`, `{edge}` or `{face}`); `count`; `angle`
  (360 deg when left out; a partial arc includes both ends); `alignment`; `skip`; `body_names`.
- `solid.pattern.path`: `path_sketch` and `path` (curve ids), or `path_body` and `path_edges`; `count`; `spacing` or
  `distance`; `start_fraction`; `flip`; `orientation` (`identical` or `path`); `skip`; `body_names`.
- `solid.mirror`: `features` or `bodies`; `plane` (XY, XZ, YZ, a construction plane, `{face}` or `{origin, normal}`);
  `combine`; `body_names`.
- `component.mirror` and the `components` field of each pattern place more occurrences of a component.

No command takes faces as the input. No command has a compute option.

A test on a headless SolidCraft 0.68.0 session showed these points:

- `features` takes a feature id as text (`"2"`), as well as a name.
- With two directions, the instance number counts along direction 2 first: the copy at step `i` along direction 1 and
  step `j` along direction 2 is instance `1 + i * count2 + j`. A circular copy at step `k` is instance `1 + k`.
- `body_names` with `skip` gives the names to the instance slots, not to the copies that are made. So the converter
  sends `body_names` only when it skips nothing.

SolidCraft 0.76.0 refuses a rectangular or path pattern with a spacing or extent of zero, and a circular pattern with an
angle of zero. It also refuses an expression that gives zero.

## The link to earlier features

A pattern or mirror of features must name the SolidCraft features that the earlier timeline items built. A fallback
item imports Fusion's result body. Its import feature has the Fusion name, but a copy of it would copy the whole body.
So the name is not a safe link.

The link is the feature id:

1. The add-in records each input feature as a pick of kind `feature`, with the timeline index and the name of the item.
2. After an item converts and passes its check, the converter keeps the SolidCraft feature ids that its steps made
   (`feature` in each step result). `ConversionState.built` maps the timeline index to these ids. A fallback item and a
   suppressed item have no entry.
3. The mapper sends the ids of each input item as text in `features`. When an input item has no entry, the pattern falls
   back with the loss "the input feature <name> did not convert, so SolidCraft has no feature to copy".

## The add-in records

Each type has its own module in `fusion_bundle_export/features/`. The shared reader is `features/_pattern.py`.

- `entity_type`: `Features`, `Bodies`, `Faces`, `Occurrences` or `ConstructionGeometry`. Mirror has no such property, so
  the reader takes the type of the first input entity.
- `compute_option`: `Optimized`, `Identical` or `Adjust`. The converter does not send it, so a failed read gives null
  and no read error.
- `elements`: `id`, `suppressed` and `transform` (16 numbers, translation in cm) of each pattern element. A mirror does
  not use them, so for a mirror a failed read gives null and no read error.
- The model parameters as `{expression, value, name}`. The converter finds the role of the parameter by its name, and
  `FeatureContext.length` then gives the expression with its parameter links.
- The picks with the role `inputs`: `feature` (index, name), `body`, `face` or `occurrence` (name, component).
- Rectangular: the two directions as unit vectors, the symmetric flags and the distance type.
- Circular: the axis pick (role `axis`) and `axis_line`, the origin (cm) and direction of the axis, from any entity type.
- Path: `path`, the picks of the path curves in order (the `entity` of each path entity: a sketch curve or an edge,
  with `opposed` from `isOpposedToEntity`), and the flip, orientation, start point,
  symmetric flag and distance type.
- Mirror: the plane pick (role `plane`), `plane_geometry` (origin in cm and normal), and `is_combine`.

A bundle from an add-in that did not read these types has an empty properties record for them. The schema takes a
record without `entity_type`, and the mapper makes the item fall back and asks for a new export.

## The mapping

| Fusion | SolidCraft |
| --- | --- |
| Input features | `features`: the SolidCraft feature ids of the input items |
| Input bodies | `bodies`: the SolidCraft bodies of the picks; `body_names`: the new bodies of Fusion's result |
| Input faces | No mapping (`no-sc`): the item falls back |
| Input occurrences | No mapping yet (`no-mapper`): the item falls back. See "Not in this design" |
| Construction geometry | No mapping: the item falls back |
| Compute option | Not sent. The result check against Fusion decides |
| Rectangular quantity, distance | `count<k>`, then `spacing<k>` (spacing type) or `distance<k>: count_extent` and `extent<k>` |
| Rectangular symmetric | `alignment: center`; an even quantity falls back |
| Rectangular, negative distance | The direction turned, and the distance as `-(<expression>)` |
| Rectangular, quantity without a distance | Bodies: `solid.move` with `copy` for each further layer; features: not sent |
| Circular axis | `X`, `Y` or `Z` for an origin axis, else `{origin, dir}` from `axis_line` |
| Circular angle | `angle`, left out for a full turn. A negative angle turns the axis |
| Circular symmetric | `alignment: center`; an even quantity falls back |
| Path curves | `path_sketch` and `path` for sketch curves, `path_body` and `path_edges` for edges |
| Path start, flip, orientation | `start_fraction` (1 - start with a flip), `flip`, `orientation: path` or `identical` |
| Path distance of 0 | No mapping (`no-sc`): the item falls back |
| Path symmetric | No mapping (`no-sc`): the item falls back |
| Mirror plane | `XY`, `XZ` or `YZ` for an origin plane, `{face}` for a body face, else `{origin, normal}` |
| Mirror combine | `combine: true` |
| Suppressed elements | `skip`, from the element transform (rectangular) or the element id (circular and path) |

Two checks keep a wrong copy out:

- For a rectangular pattern, the mapper computes where SolidCraft puts each instance and compares that set with the
  translations of the elements. When they differ, the item falls back with the two sets in the loss.
- For each pattern and mirror, as for every other feature, the step check compares the surfaces of the bodies with
  Fusion's result (`shape_check.py`). Holes on the wrong side of a round plate leave the volume, the area, the counts and
  the bounding box as they are, and only the surfaces show them.

When one direction of a rectangular pattern has a quantity and no distance, Fusion puts the row of bodies in the same place
that many times. The converter makes the row as a pattern. For each further layer, it copies all bodies of the row in place.
These copies do not follow a later edit of the two quantities or of the zero distance.

A direction or an axis that comes from a vector does not follow a later edit of the edge or line that set it in Fusion.
The positions are correct, and the link to that edge is lost.

## Not in this design

- Patterns and mirrors of components. The converter maps an Occurrence item to `component.create` or
  `occurrence.copy`. A pattern of occurrences makes occurrences that have no item of their own, and the result check
  works on bodies. This needs its own design with task 3.3 (nested components).
- Faces as the input: SolidCraft has no command for it. It gets a line in `tasks/upstream-drafts.md`.
- The compute option: SolidCraft has none. The row stays `no-sc`.
