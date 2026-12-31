# Conversion rules

This page explains how the converter rebuilds a design in SolidCraft, and how to read its report.

## Use the open app

To use the running SolidCraft app, set `SOLIDCRAFT_CONNECT` to the host and port of the app, then add `--connect`:

On Windows, in PowerShell:

```powershell
$env:SOLIDCRAFT_CONNECT = "localhost:<port>"
fusion2solidcraft convert <bundle> <out.sc> --connect
```

On macOS and Linux:

```sh
export SOLIDCRAFT_CONNECT="localhost:<port>"
fusion2solidcraft convert <bundle> <out.sc> --connect
```

If the app needs a token, set `SOLIDCRAFT_TOKEN`. The converter passes the token to `solidcraft-cli` as `--token`.
Other processes on the computer can read a `--token` value on a command line. Use the variable on a computer that you trust.

## Exit codes

- 0: done. The code is also 0 when the final compare with `export.step` differs. The console and the report show the difference.
- 2: the converter refused the bundle (a broken item, an incomplete export, an unknown format, or an invalid file).
- 1: any other error. The converter writes no `<out.sc>` file in this case.

## The report

The report is a JSON file. It holds these keys:

- `items`: one entry for each timeline item, with its index, name, and status (`converted`, `fallback`, `sketch`, or `suppressed`).
  Each entry has its losses. A loss has a code, a message, and a suggestion.
- `counts`, `efficiency`, and `solid_efficiency`: the number of items for each status, and the share of items that converted.
- `final_check`: the compare with `export.step`, with `ok`, `reasons`, and `notes`.
- `warnings`: the conversion rules that the converter turned off, and the items where the fallback imported nothing, left out a body
  or made more than one body from a Fusion body. When SolidCraft skips a solid of the fallback or imports it as surfaces, the
  warning and the loss of the item give SolidCraft's message, which names the solid.
  It also holds the face and edge count differences of each feature that passed the shape compare, and each sketch,
  fallback body or derived body that has a different name in SolidCraft.
- `error`: the reason, when the conversion stopped.

## Join with several profiles

Fusion makes a separate body of each profile group of a Join extrude that touches nothing. SolidCraft's join keeps such a
piece inside the target body, and its `touching` options do not change that. The converter joins the profiles that touch a
target, or that meet a profile that does, and builds each other profile with `operation: new`. It finds the touching profiles
with a probe: it joins the profiles in a checkpoint, counts the shells of the design, and goes back. When the shells cannot
be read or SolidCraft refuses the probe, the extrude stays one join and the usual check decides whether it converts.

## Extrudes with several sketches and thin walls

SolidCraft takes one sketch, or one kind of profile, in each extrude call. A join or cut that has several becomes one call for
each. A new body does the same when each result body lies over the profiles of only one call. Sketches that face opposite
ways fall back, and so does a one-sided thin wall on open curves of several sketches.

For a thin extrude of an open curve, SolidCraft and Fusion can use opposite sides of the curve. The converter tries both sides
and keeps the one that has the shape of Fusion's result.

## Refused cuts and joins

SolidCraft can refuse a cut or a join that Fusion made. In two cases the converter tries other steps, once each:

- If the tool of a cut ends exactly on a face of the body, the tool becomes 0.05 mm longer.
- If the extrude starts from planar faces of its only target body, `solid.offset_face` moves those faces.

The second case applies to a cut into the body or a join out of it. The extrude must have one distance, no taper and no start offset.

The check against Fusion's result decides if the new steps are correct. A feature that passes has a warning in the report. In the
second case, the SolidCraft feature is an Offset Face. If SolidCraft refuses these steps too, the feature falls back with the first
refusal as its loss.

## Fillets with several edge sets

Fusion blends all edge sets of a fillet together. The converter sends one `solid.fillet` with the edges of every set and
gives each edge the radius of its set in `edge_radii`. SolidCraft takes `edge_radii` only with `tangent_chain: false`, so the
converter does not grow the chain: it uses the edges that the add-in recorded. An edge that Fusion added to the chain and
the add-in did not record stays sharp. The check after the step (volume, area and bounding box) can miss a very short edge.
A fillet with one set keeps the plain `radius`. SolidCraft refuses a radius that takes the whole of a face
it rolls on, and a fillet that it refuses stays a fallback.

## Sketch text

A text is drawn in the middle of its text box. The converter then corrects the letter height, the letter spacing and the
place to the ink that Fusion recorded. A text on a path stands on the path or hangs below it. A sketch whose letters are
mirrored is built turned over (its frame turns 180 degrees about its x axis), because SolidCraft has no mirrored text.
An extrude of that sketch keeps the direction that it has in Fusion. An extrude that picks the text uses `profiles:
{type: text_regions}`.

A bundle of an older add-in has no text layout. There the converter uses the construction box around the text, and a text
without such a box is not drawn. The features that use a text that is not drawn fall back.

## Sketch constraints

Curve ends that are one point in Fusion are one point in SolidCraft. When SolidCraft refuses a constraint or a dimension, the
sketch is built without it, and the report names it. A dimension that the other constraints already determine stays as a
driven dimension.

A sketch pattern is a native pattern when each copy lands where Fusion recorded it. Otherwise its curves are drawn as recorded.
A constraint to a plane or a flat face goes to the line that the surface makes in the sketch.

A curve of a 3D sketch that leaves the sketch plane is drawn in space. A spline there goes through points on the Fusion curve and
is not exact.

## Face picks

A face pick is a world point that SolidCraft snaps to the nearest face. The converter sends the point only when it is on no
other face. It accepts a Fusion NURBS face that matches one analytic face at the point (areas within 1 %). It replaces a point
on the edge between two faces with the centroid of the matching face. A pick that stays unclear makes the feature fall back.

## Derive and hidden bodies

A Derive imports its bodies from the STEP data. When that data holds more bodies than the record lists, the converter imports
only the derived body, found by its name. A Move of a hidden body works on the imported body.

## Construction geometry

Construction planes, axes and points convert for the methods that the add-in records. The other methods fall back.
[Coverage](coverage.md) lists each method.

## Dimension formulas

A dimension that names parameters or units goes to SolidCraft as an expression, so it stays linked to the parameter. A formula
of numbers only takes the unit that makes it equal the recorded value. When no unit fits, or SolidCraft refuses the
expression, the dimension gets the recorded value and a loss.

## Suppressed items

A suppressed feature or sketch is built at its place in the timeline and then suppressed with `timeline.suppress`, so that you
can turn it on later. A design with components keeps the old result: the item falls back and changes nothing.

## The shape check

After a feature, the converter compares the bodies with Fusion's result: face and edge counts, volume, area and bounding box.
Then it compares the shape with `inspect.compare` for every feature that has a Fusion result. A mirrored result, or a result
with two values swapped, can have the same counts, volume, area and box as Fusion's result, and only the surfaces show it.
A feature whose mapper already compared the shape of its steps (a chamfer or fillet with an orientation probe) is not
compared a second time, unless the counts differ.
The feature passes when the surface deviation is 0.01 mm or less in both directions and the bounding box agrees to 0.01 mm.
The report keeps each difference in `warnings`.

`inspect.compare` samples a mesh of each body, and a smaller tolerance gives a finer mesh. SolidCraft can mesh a face wrongly at
one tolerance and correctly at another. The mesh then has an area that differs from the exact area of the body. When the
deviation is more than 0.01 mm and the area of a mesh is wrong by more than 0.1 %, the converter compares the bodies again at
0.008, 0.005 and 0.002 mm. The first compare with the correct area for both bodies decides, and the limit stays 0.01 mm.
If no compare has the correct area, the first deviation stays.

## Sketch regions

A projected edge that repeats a curve already in the sketch is drawn once. An edge is projected only when its ends match
the recorded curve. An offset chain whose open end Fusion moved onto another curve is drawn as Fusion recorded it.

## Threads

Fusion changes the diameter of a threaded face, also for a cosmetic thread. An external face gets the major diameter and a
bore gets the minor diameter. A cosmetic `solid.thread` leaves the face as it is, so the converter changes the diameter first.
It moves the face with `solid.offset_face`. It drills a bore that ends in a drill point again with `solid.hole`.
A cosmetic thread adds no shape of its own, so the shape check cannot judge it. The converter runs the steps, reads each
thread from SolidCraft and undoes them. A thread that differs from Fusion's makes the feature a fallback.

## Fallback bodies and components

The converter keeps the Fusion component of each body. When a feature falls back, it imports Fusion's result bodies from
`results/<index>.step`. `file.insert_step` puts an import in a new component named after the file. The converter makes the
import an independent copy (`link: false`), moves the import feature into the Fusion component with
`component.move_features`, and deletes the empty import component. The bodies then sit directly in their component, and
the geometry stays where it is in the world.
The import feature takes the name of the Fusion timeline item. When a feature, a sketch or a component already has that name,
the feature gets `<name> (2)`, `(3)` and so on, as a body does.
A body of the Fusion root design, and a body of a derive, go to the root.
When SolidCraft refuses the move, which it does for a component that has more than one placement, the import stays in its own component.

Fusion states a tolerance of 0.01 mm in its STEP files. When a body has shorter edges, SolidCraft can find it faulty, and then it
refuses to cut or join it in later features. If the short edges are the only fault, the converter reads the same file again with a
stated tolerance of 0.001 mm. It keeps the second import only when SolidCraft finds no fault in it and
makes the same number of bodies. A warning that the converter does not know counts as a fault. The known warnings tell how
SolidCraft used the tolerances, or that it kept only a piece of the surface below a spline face.

SolidCraft does not always make one body for each body of the result. A Fusion body with more than one lump comes in as one body for
each lump, and SolidCraft skips a solid that it cannot read. The converter then identifies each body by its volume, area and bounding
box:

- The lumps of one Fusion body take its name, such as `Body1` and `Body1 (2)`.
- A body that the converter cannot identify with certainty stays out.
- The converter removes an imported body that it cannot identify as a body of the result.
- A later Remove, Combine or Move takes every lump of a body.

The loss of the item names these bodies, and the conversion goes on. The final compare with `export.step` fails when a body is missing.

## Results on the Minipolis designs

On SolidCraft 0.76.0 the police station "Body" gives 126 converted items, 62 fallbacks and 48 sketches. The gas station "Body"
gives 112, 44 and 37. Chassis gives 43, 20 and 10. Each final compare with `export.step` agrees.
[Acceptance results](acceptance-v1.md) has the details of the runs on earlier SolidCraft versions, and
[Coverage](coverage.md) lists what converts.
