# fusion2solidcraft

A Fusion add-in that exports a design as a `fusion-bundle/1` file, and a Python converter that rebuilds it in SolidCraft.

## Layout

- `addin/FusionBundleExport/` - the Fusion add-in (runs in Fusion's Python).
- `converter/fusion2solidcraft/` - the converter. It uses only the Python standard library.
- `tests/` - the test suite.
- `docs/specs/` - the bundle design. `docs/research/` - the options study.
- `tasks/` - the task plan and lessons.

## Install the add-in in Fusion

1. Open Fusion. Press Shift+S to open Scripts and Add-Ins.
2. Open the Add-Ins tab. Click the green plus icon and choose "Script or add-in from device".
3. Select the folder `addin/FusionBundleExport`.
4. Select the add-in in the list and click Run. Select "Run on Startup" to load it each time Fusion starts.

The command "Export Fusion bundle" is now in the Scripts and Add-Ins panel of the Design workspace.

## Export a bundle from Fusion

1. Open the design. Fix each timeline item that shows an error or a warning. The add-in refuses a design with a broken item.
2. Run "Export Fusion bundle".
3. Choose a file name. The file ends with `.fusion-bundle`.
4. Wait for the progress dialog to close. Click Cancel to stop. A stopped export is incomplete, and the converter refuses it.

After an export, Fusion shows the design as modified, because the add-in moved the timeline marker.
Close the design and click "Don't save".

## Convert a bundle

```powershell
python -m fusion2solidcraft convert <bundle> <out.sc> --report <report.json>
```

Run the command from the `converter` folder, or add that folder to `PYTHONPATH`. The default report is `<out>.report.json`.
The converter starts a headless `solidcraft-cli`. Use `--cli <program>` to name a different program.
The converter needs SolidCraft 0.60.1 or later and refuses an older `solidcraft-cli`. The acceptance runs use 0.68.0.

To use the running SolidCraft app, set `SOLIDCRAFT_CONNECT` to the host and port of the app, then add `--connect`:

```powershell
$env:SOLIDCRAFT_CONNECT = "localhost:<port>"
python -m fusion2solidcraft convert <bundle> <out.sc> --connect
```

If the app needs a token, set `SOLIDCRAFT_TOKEN`. The converter passes the token to `solidcraft-cli` as `--token`.
Other processes on the computer can read a `--token` value on a command line. Use the variable on a computer that you trust.

### Join with several profiles

Fusion makes a separate body of each profile group of a Join extrude that touches nothing. SolidCraft's join keeps such a
piece inside the target body, and its `touching` options do not change that. The converter joins the profiles that touch a
target, or that meet a profile that does, and builds each other profile with `operation: new`. It finds the touching profiles
with a probe: it joins the profiles in a checkpoint, counts the shells of the design, and goes back. When the shells cannot
be read or SolidCraft refuses the probe, the extrude stays one join and the usual check decides whether it converts.

### Extrudes with several sketches and thin walls

SolidCraft takes one sketch, or one kind of profile, in each extrude call. A join or cut that has several becomes one call for
each. A new body does the same when each result body lies over the profiles of only one call. Sketches that face opposite
ways fall back, and so does a one-sided thin wall on open curves of several sketches.

For a thin extrude of an open curve, SolidCraft and Fusion can use opposite sides of the curve. The converter tries both sides
and keeps the one that has the shape of Fusion's result.

### Fillets with several edge sets

Fusion blends all edge sets of a fillet together. The converter sends one `solid.fillet` with the edges of every set and
gives each edge the radius of its set in `edge_radii`. SolidCraft takes `edge_radii` only with `tangent_chain: false`, so the
converter does not grow the chain: it uses the edges that the add-in recorded. An edge that Fusion added to the chain and
the add-in did not record stays sharp. The check after the step (volume, area and bounding box) can miss a very short edge.
A fillet with one set keeps the plain `radius`. SolidCraft refuses a radius that takes the whole of a face
it rolls on, and a fillet that it refuses stays a fallback.

### Sketch text

The bundle records a text with its words, height, angle and font, and no position. The converter finds the construction text
box that Fusion draws around the text and draws the text centred on the middle of that box. It then moves the text so that its
ink is centred there. A sketch with a text is built turned over (its frame turns 180 degrees about its x axis), because that
is the frame in which SolidCraft draws the letters that Fusion extrudes. An extrude that picks the text uses
`profiles: {type: text_regions}`. A text with no text box is not drawn, and the features that use it fall back.

### Face picks

A face pick is a world point that SolidCraft snaps to the nearest face. The converter sends the point only when it is on no
other face. It accepts a Fusion NURBS face that matches one analytic face at the point (areas within 1 %). It replaces a point
on the edge between two faces with the centroid of the matching face. A pick that stays unclear makes the feature fall back.

### Derive and hidden bodies

A Derive imports its bodies from the STEP data. When that data holds more bodies than the record lists, the converter imports
only the derived body, found by its name. A Move of a hidden body works on the imported body.

### Construction geometry

Construction planes, axes and points convert for the methods that the add-in records. The other methods fall back.
`docs/coverage.md` lists each method.

### Dimension formulas

A dimension that names parameters or units goes to SolidCraft as an expression, so it stays linked to the parameter. A formula
of numbers only takes the unit that makes it equal the recorded value. When no unit fits, or SolidCraft refuses the
expression, the dimension gets the recorded value and a loss.

### Suppressed items

A suppressed feature or sketch is built at its place in the timeline and then suppressed with `timeline.suppress`, so that you
can turn it on later. A design with components keeps the old result: the item falls back and changes nothing.

### Results on the Minipolis designs

On SolidCraft 0.68.0 the police station "Body" gives 121 converted items, 67 fallbacks and 48 sketches. The gas station "Body"
gives 108, 48 and 37. Chassis gives 41, 22 and 10. Each final compare with `export.step` agrees.
`docs/acceptance-v1.md` has the details, and `docs/coverage.md` lists what converts.

### The shape check

After a feature, the converter compares the bodies with Fusion's result: face and edge counts, volume, area and bounding box.
Then it compares the shape with `inspect.compare` for every feature that has a Fusion result. A mirrored result, or a result
with two values swapped, can have the same counts, volume, area and box as Fusion's result, and only the surfaces show it.
A feature whose mapper already compared the shape of its steps (a chamfer or fillet with an orientation probe) is not
compared a second time, unless the counts differ.
The feature passes when the surface deviation is 0.01 mm or less in both directions and the bounding box agrees to 0.01 mm.
The report keeps each difference in `warnings`.

### Sketch regions

A projected edge that repeats a curve already in the sketch is drawn once. An edge is projected only when its ends match
the recorded curve. An offset chain whose open end Fusion moved onto another curve is drawn as Fusion recorded it.

### Fallback bodies and components

The converter keeps the Fusion component of each body. When a feature falls back, it imports Fusion's result bodies from
`results/<index>.step`. `file.insert_step` puts an import in a new component named after the file. The converter makes the
import an independent copy (`link: false`), moves the import feature into the Fusion component with
`component.move_features`, and deletes the empty import component. The bodies then sit directly in their component, and
the geometry stays where it is in the world.
The import feature takes the name of the Fusion timeline item. When a feature, a sketch or a component already has that name,
the feature gets `<name> (2)`, `(3)` and so on, as a body does.
A body of the Fusion root design, and a body of a derive, go to the root.
When SolidCraft refuses the move, which it does for a component that has more than one placement, the import stays in its own component.

SolidCraft does not always make one body for each body of the result. A Fusion body with more than one lump comes in as one body for
each lump, and SolidCraft skips a solid that it cannot read. The converter then identifies each body by its volume, area and bounding
box:

- The lumps of one Fusion body take its name, such as `Body1` and `Body1 (2)`.
- A body that the converter cannot identify with certainty stays out.
- The converter removes an imported body that it cannot identify as a body of the result.
- A later Remove, Combine or Move takes every lump of a body.

The loss of the item names these bodies, and the conversion goes on. The final compare with `export.step` fails when a body is missing.

### Exit codes

- 0: done. The code is also 0 when the final compare with `export.step` differs. The console and the report show the difference.
- 2: the converter refused the bundle (a broken item, an incomplete export, an unknown format, or an invalid file).
- 1: any other error. The converter writes no `<out.sc>` file in this case.

### The report

The report is a JSON file. It holds these keys:

- `items`: one entry for each timeline item, with its index, name, and status (`converted`, `fallback`, `sketch`, or `suppressed`).
  Each entry has its losses. A loss has a code, a message, and a suggestion.
- `counts`, `efficiency`, and `solid_efficiency`: the number of items for each status, and the share of items that converted.
- `final_check`: the compare with `export.step`, with `ok`, `reasons`, and `notes`.
- `warnings`: the conversion rules that the converter turned off, and the items where the fallback imported nothing, left out a body
  or made more than one body from a Fusion body.
  It also holds the face and edge count differences of each feature that passed the shape compare, and each sketch,
  fallback body or derived body that has a different name in SolidCraft.
- `error`: the reason, when the conversion stopped.

## Add a feature type

Each feature type has its own files in the add-in, the schema and the mappers. A new type does not change a shared file.

1. In the add-in, create `addin/FusionBundleExport/fusion_bundle_export/features/<type>.py`. Write a function
   `register(readers)`. Call `readers.add("<Type>", read=..., picks=[...])`. The function `read(reader, feature)` returns the
   properties record. Each pick is an `(attribute, role)` pair. Both arguments are optional. The add-in finds the new module
   by itself. A module name that starts with `_` is not registered.
2. In the converter, create `converter/fusion2solidcraft/schema/features/<type>.schema.json`. The file has the keys
   `feature_type`, `properties` (the schema of the properties record) and, if needed, `definitions`.
   `json_schema.load_schema("feature")` joins the file with `schema/feature.schema.json`. The shared definitions `expression`,
   `linked_feature` and `construction_definition` are in that base file.
3. In the converter, create a mapper module in `converter/fusion2solidcraft/mappers/` with a function `register(mappers)`.
   The function sets `mappers["<Type>"]` to the mapper. The converter finds the new module by itself. A module without
   `register` is a helper and is not registered. A type that two modules register stops the converter at import.
4. Add tests for each step. The suite then shows that the three parts agree.

## Tests

Run from the repository root. No install is needed. The file `pyproject.toml` sets the import paths.

```powershell
python -m pip install pytest
python -m pytest
```

Tests marked `fusion` need Fusion and run only when `F2S_FUSION=1`. Tests marked `solidcraft` need `solidcraft-cli` on the PATH.

## Lint

Pylint checks the converter and the add-in. The rules are in `pyproject.toml`, and `.github/workflows/lint.yml` runs the same
command on GitHub. Dependabot (`.github/dependabot.yml`) looks each week for new versions of Pylint and of the GitHub actions.

```powershell
python -m pip install ".[lint]"
pylint converter/fusion2solidcraft addin/FusionBundleExport/fusion_bundle_export addin/FusionBundleExport/FusionBundleExport.py
```

## License

MIT.
