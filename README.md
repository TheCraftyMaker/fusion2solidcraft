# fusion2solidcraft

## What it does

fusion2solidcraft moves a design from Autodesk Fusion to SolidCraft and keeps its feature history. You get sketches, parameters and
features that you can still edit, not one fixed solid.

It has two parts:

- A Fusion add-in exports the open design to a `.fusion-bundle` file.
- A command-line converter builds the design again in SolidCraft, one timeline item at a time, and saves a `.sc` file.

The converter compares each rebuilt feature with the result in Fusion. When it cannot rebuild a feature, it imports the bodies that
Fusion made at that point. This is a fallback: the shape is there, but you cannot edit that feature in SolidCraft. A report lists what
happened to each timeline item.

## Prerequisites

You can convert on Windows, macOS and Linux. You need:

- Autodesk Fusion on Windows or macOS, to export the design. Fusion does not run on Linux. There, export the design on another computer
  and copy the bundle.
- [SolidCraft](https://github.com/tangency-labs/solidcraft/blob/HEAD/docs/downloads.md) 0.60.1 or later. The tests use 0.76.0.
- `solidcraft-cli`, the command-line program of SolidCraft. If your installation does not have it, get the `solidcraft-cli` archive for
  your system from the [releases page](https://github.com/tangency-labs/solidcraft/releases). Put it on your `PATH`, or give its
  location with `--cli`.
- Python 3.9 or later. The converter needs no other Python packages.

Complete conversions are tested on Windows only.

## How to use it

### Install

1. Download or clone this repository.
2. Open a terminal in the repository folder and install the converter.

   On Windows, in PowerShell:

   ```powershell
   python -m pip install .
   ```

   On macOS and Linux, in a virtual environment:

   ```sh
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install --upgrade pip
   python -m pip install .
   ```

   Some older versions of pip install an empty package, so do not skip the upgrade. On Debian and Ubuntu, first install the package
   `python3-venv`. In each new terminal, run the `source` line again before you use the converter.

3. In Fusion, press Shift+S to open Scripts and Add-Ins.
4. On the Add-Ins tab, click the green plus icon and choose "Script or add-in from device".
5. Select the folder `addin/FusionBundleExport`.
6. Select the add-in in the list and click Run. To load it each time Fusion starts, select "Run on Startup".

### In Fusion: export the design

1. Open the design.
2. Fix each timeline item that shows an error or a warning. The add-in refuses a design with a broken item.
3. In the Design workspace, open the Scripts and Add-Ins panel and click "Export Fusion bundle".
4. Choose a file name and wait until the progress dialog closes. If you click Cancel, the bundle is incomplete and the converter
   refuses it.
5. Close the design without saving. Fusion shows it as changed because the add-in moved the timeline marker.

### In a terminal: convert the bundle

Run the converter with the bundle and the name of the new SolidCraft file. The command is the same on each system:

```sh
fusion2solidcraft convert my-design.fusion-bundle my-design.sc
```

The converter prints each timeline item, then a summary. It writes two files:

- `my-design.sc` is the SolidCraft design.
- `my-design.sc.report.json` is the report.

These options are available:

| Option | Use |
| --- | --- |
| `--report <file>` | Write the report to a different file. |
| `--cli <program>` | Use a `solidcraft-cli` that is not on your `PATH`. |
| `--connect` | Build the design in the SolidCraft app that is open. See [Use the open app](docs/conversion-rules.md#use-the-open-app). |

### In SolidCraft: check the result

1. Open `my-design.sc`.
2. Look at the end of the converter output. "final compare with export.step: agrees" means that the bodies match the ones in Fusion.
   "differs" means that a body is missing or has another shape, and the converter prints the reason.
3. Read the warnings, and find the items with the status `fallback` in the report. In SolidCraft, a fallback is an import with the name
   of the Fusion timeline item.
4. If you need to edit a fallback, model that feature again in SolidCraft.

[Conversion rules](docs/conversion-rules.md) explains the report, the exit codes and how the converter treats each kind of feature.

## Not supported yet

These features become a fallback. SolidCraft can refuse a fallback import. The body is then missing, and the converter tells you.

- Solid features: box, cylinder, sphere, torus, coil, pipe, draft, scale, split face, replace face, thicken,
  boundary fill, plastic boss and rule fillet.
- Surface features, except some surface extrudes.
- Sheet metal.
- Form (T-spline), mesh and volumetric features. There is no plan to convert these.

These features convert, but some of their options fall back:

- Hole and thread: modeled threads.
- Sweep: partial paths, most tapers and guide surfaces.
- Loft: rails, closed lofts, and tangent or direction end conditions.
- Rib and web: a draft angle, or the thickness on one side of the curves.
- Fillet: full round, G2, setback corners, and a variable radius with points between the ends.
- Shell: rounded, or a different thickness inside and outside.
- Emboss: a simple emboss converts, but the ones in larger designs often fall back.

These parts of a design are left out:

- Joints, rigid groups, motion links and contact sets.
- Materials and appearances.
- Configurations.
- Timeline groups, text parameters and driven dimensions.
- The nesting of components inside components, and external components that are not a Derive.

A design without a timeline (direct design) is not supported. Fusion can also stop responding during the export of a very large sketch.

[Coverage](docs/coverage.md) lists every feature and option with its status.

## Contributing

Bug reports and pull requests are welcome. In a bug report, give the Fusion feature, the message from the report and, if you can share
it, a small bundle that shows the problem.

The commands are the same on each system. On macOS and Linux, activate the virtual environment first. To change the code:

1. Create a branch.
2. Write a test that fails, then make the change. To add a feature, follow [Add a feature type](docs/add-a-feature-type.md).
3. Run the tests from the repository folder:

   ```sh
   python -m pip install ".[test]"
   python -m pytest
   ```

   Tests that need `solidcraft-cli` run only when it is on your `PATH`. Tests that need Fusion run only when `F2S_FUSION` is `1`.
   GitHub runs the other tests on each pull request, on Linux with Python 3.9 and 3.12.

4. Run Pylint, which also runs on GitHub:

   ```sh
   python -m pip install ".[lint]"
   pylint converter/fusion2solidcraft addin/FusionBundleExport/fusion_bundle_export addin/FusionBundleExport/FusionBundleExport.py
   ```

5. If a feature or an option now converts, update [Coverage](docs/coverage.md). [Test corpus](docs/test-corpus.md) explains how to add a
   test design.
6. Open a pull request.

The add-in is in `addin/`, the converter in `converter/` and the tests in `tests/`. The project has the [MIT license](LICENSE).
