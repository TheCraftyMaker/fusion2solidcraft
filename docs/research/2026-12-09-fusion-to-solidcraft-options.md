# Fusion to SolidCraft with history: comparison of the options

Date: 2026-12-09. Brief: `docs/prompts/investigate-fusion-to-solidcraft.md`.

Labels: **measured** means a run in this session, with the command in "Measurements".
**Code** means read in the Dutchman or cadmpeg source; the file and line are in the notes listed at the end.
**Source** means a web page; the URL is in the notes. **Estimate** means a guess, not a measurement.

## Summary

- The decode stall was seen only on the scene file. The police station "Body" design, exported alone as `.f3d`,
  decodes in 63 s and converts in 130 s at 1.95 GB peak committed memory (measured).
- The feature history is what fails. Dutchman rebuilds sketches and parameters, but it stops at the first feature that it
  cannot map. On the police "Body", 2 of the 188 solid timeline items become editable SolidCraft features (measured).
  The other items stay in one imported body.
- SolidCraft 0.58 has a command for every feature type in the police "Body" inventory (checked in its command catalogue).
  The losses come from the converters, not from SolidCraft.
- Recommendation: use two options together.
  1. Now: export each design as its own `.f3d` and convert it with Dutchman. This gives parameters, sketches and
     correct final geometry for every design in minutes.
  2. For the history: a Python converter that reads each feature from the Fusion API and builds it in SolidCraft,
     with a geometry check after each feature. It reuses the exporter half of the bundle design,
     but writes SolidCraft directly instead of through a new Rust reader in Dutchman.
- Gate: before any build, measure what it costs to roll the Fusion timeline back to each feature. The converter needs it
  for 96 of the 236 items. This needs the user's approval (open question 1).

## 1. Comparison table

Efficiency is the share of timeline items that become editable features with correct geometry.

Option names: **A** bundle add-in + new Dutchman reader (the existing spec). **A2** bundle add-in + Python converter that
writes SolidCraft directly. **B** per-design `.f3d` + Dutchman as it is. **C** fix the cadmpeg scene-decode stall.
**D** fix Dutchman and cadmpeg blockers upstream. **E** new `.f3d` decoder without Fusion. **F** neutral formats.
**G** live replay, Fusion and SolidCraft side by side. **H** parallel work, for example with an actor model.

What each option keeps (police "Body" design):

| Opt. | Feature history | Parameters | Project structure |
|---|---|---|---|
| A | Limited by Dutchman's writer (code) ¹ | 444 kept; few fields use them ² | One `.sc` per design; no Derive link |
| A2 | All 15 types have a SolidCraft command | 444 kept; in every expression field | Folder tree; Derive as linked design |
| B | 69 of 254 items, 2 of them solid (measured) | 444 kept (measured) | One `.sc` per design; no Derive link |
| C | Same as B, for the whole scene | Same as B | The scene and its designs in one `.sc` |
| D | More than B; how much is unknown | Same as B | Same as B |
| E | In theory all | In theory all | In theory all |
| F | None (source) | None (source) | Assembly tree in STEP only |
| G | Same as A2 | Same as A2 | Same as A2 |
| H | No change | No change | No change |

¹ No mapping for Emboss, Offset or Derive, and the history stops at the first feature that does not map.
² Only the extrude distance and the sketch dimensions use parameter expressions (code).

Speed, reach, dependencies, work and risk:

| Opt. | Time and memory, police "Body" | Full scene | Needs | Work (estimate) | Silent change: risk, detection |
|---|---|---|---|---|---|
| A | Rollback not measured; convert about 2 min | Per design | Fusion, signed in | 12k-20k lines Rust | Low; state + STEP check |
| A2 | Read 7.8 s; 78 extrudes 10 s (measured) | Per design | Fusion, signed in | 5k-8k lines Python | Low; check per feature |
| B | 130 s, 1.95 GB, 1 core (measured) | Per design | Fusion for export | None | Low; flagged a differing body |
| C | Scene: no end in 110-170 min (brief) | The goal | Nothing | 3-7 days Rust | As B |
| D | As B | As B | Nothing | Rust, open-ended | As B |
| E | Unknown | Unknown | Nothing | Many months | Unknown |
| F | STEP export 3.5 s (measured) | Yes | Fusion for export | None | None: it is the reference |
| G | As A2 plus rollback per feature | Per design | Fusion, signed in | As A2 | Lowest; check as it builds |
| H | One design: no gain. Four designs: 3.2x (measured) | No change | Nothing | Processes only | No change |

A2 and G are the same converter. A2 writes a bundle first and converts it later; G does both in one run.
The plan in section 5 builds A2 so that a bundle can be converted again without Fusion, and runs it like G.

### Feature availability in SolidCraft 0.58

This section reports each feature that SolidCraft does not have, with an alternative.
The table lists each feature type of the police "Body" design. "Command" comes from SolidCraft's command catalogue
(`mcp__solidcraft__find_commands`). "Dutchman today" comes from the measured run and the writer code.

| Fusion item (count) | SolidCraft command | In SolidCraft | Dutchman 0.5.1 today |
|---|---|---|---|
| Sketch (48) | `sketch.*`, `sketch.project`, `sketch.offset`, `sketch.text` | Yes, note 1 | Mapped; projections fixed (code) |
| Extrude (77) | `solid.extrude` | Yes, note 2 | 1 of 77 rebuilt (measured) |
| Remove (24) | Remove feature | Yes | Blocked: body reference (measured) |
| Split Body (20) | `solid.split_body` (plane, face, sketch, bodies) | Yes | Blocked; plane or flat face only (code) |
| Offset Faces (17) | `solid.offset_face`, `solid.press_pull` | Yes | Blocked by earlier feature (measured) |
| Delete Face (13) | `face.delete` with `heal` | Yes, note 3 | Blocked by earlier feature (measured) |
| Fillet (11) | `solid.fillet` (constant, variable, chord, more) | Yes | Constant radius only (code) |
| Emboss (10) | `solid.emboss` (flat, cylinder, other curved) | Yes, note 4 | Not mapped: a blocker (code) |
| Combine (7) | `solid.combine` | Yes | One target body only (code) |
| Move (2) | `solid.move` | Yes | Blocked: body reference (measured) |
| Shell (2) | `solid.shell` | Yes | Blocked by earlier feature (measured) |
| Occurrence (2) | components and occurrences | Yes, note 5 | Placed (measured) |
| Derive (1) | `component.insert_design`, linked | Yes, note 6 | Base body, no link (code) |
| Construction Plane (1) | `construct.plane.offset`, `.at_angle` and others | Yes | Frame only, no plane (code) |
| Copy/Paste Body (1) | `solid.move` with `copy` | Yes, note 7 | Static import (code) |

Notes on gaps and alternatives:

1. The Fusion "offset" constraint has no constraint of the same name. Alternative: `sketch.offset`, which keeps an
   editable offset dimension. Projected curves can keep a live link (`projection_link`).
2. A two-sided extrude with two non-blind ends becomes two features (code).
3. Fusion and SolidCraft can heal a deleted face differently. Check each result.
4. The Fusion API gives only generic Emboss data (depth, distances, angle, faces, profiles). Check each result.
5. `solidcraft-cli script` refuses to write a command script for a design with nested components, issue 886 (measured).
   Alternative: build through the MCP server, or one script per component and `component.insert_design`.
6. The source design ("Chassis") must be converted first.
7. A Fusion Copy/Paste Body keeps no link to its source (not checked here), so a static copy is likely equivalent.

No feature type of the police "Body" is missing from SolidCraft. Two gaps limit a script-based converter:
command scripts do not cover nested components (issue 886), and the Fusion API hides Emboss details.
Feature types that later designs add (loft, sweep, pattern, mirror, thread, hole and others) must be checked the same way.
The converter must report each one it cannot map as a named loss with the closest SolidCraft command as the suggestion.

## 2. Measurements

Reference machine: Windows 11, 8 logical CPUs, 15.8 GB RAM. Dutchman 0.5.1 (067860e, which bundles cadmpeg 0.6.12+8460f16),
solidcraft-cli 0.58.0, Fusion with the police "Body" design open and not modified.
Scripts are in [2026-12-09-fusion-to-solidcraft-scripts/](2026-12-09-fusion-to-solidcraft-scripts/).
`measure.ps1` starts one process and samples peak working set and peak committed memory every 0.5 s.

### M1. Dutchman on the fuel station "Body" (`.f3z`, 6.3 MB, local file)

```powershell
$D = "$env:LOCALAPPDATA\Programs\Dutchman\dutchman.exe"
$in = '"<repo>\cad\minipolis\fuel_station\car\Body.f3z"'
.\measure.ps1 -Exe $D -Log out\fuel-body `
  -Args @('convert', $in, '"out\fuel-body.sc"', '--json', '--no-memory-check', '--write-replay')
```

- 29.7 s wall, 15.9 s CPU, peak 0.84 GB working set, 1.0 GB committed.
- History: 39 of 191 items rebuilt: 31 sketches, 6 spatial sketches, 1 base feature, 1 extrude.
  Blocked: 57 extrudes, 24 Remove, 17 Offset Faces, 17 Split Body, 13 Delete Face, 10 Emboss (`wrap`), 8 Fillet and others.
- First blockers per part: "a native body reference is not supported yet: cadmpeg does not resolve it to a model body"
  (at Remove, Combine1, Move1).
- 377 parameters written with names and expressions, user parameter `detail_depth` included.

### M2. Fusion export of the police "Body" design (version 13)

`fusion_export_f3d.py` through the Fusion MCP server, read-only mode.

- `.f3d` export 1.45 s (7.0 MB), STEP export 3.49 s (2.5 MB). `isModified` stayed `False`.

### M3. Dutchman on the police "Body" (`.f3d` from M2)

```powershell
$D = "$env:LOCALAPPDATA\Programs\Dutchman\dutchman.exe"
.\measure.ps1 -Exe $D -Log m3\police-body `
  -Args @('convert', '"m3\police-body.f3d"', '"m3\police-body.sc"', '--json', '--no-memory-check', '--write-replay')
```

- 130.2 s wall, 80 s CPU, peak 1.79 GB working set, 1.95 GB committed, 1 thread used.
- Stage times from the progress lines: decode 63 s, project 6 s, map and check 59 s, write under 1 s.
- History: 69 of 254 items rebuilt (61 sketches, 6 spatial sketches, 1 base feature, 1 extrude). 178 items blocked
  "after the first blocking feature". The first blockers per part:
  - "body differs from the source after this feature: the retained features give 1 body where the source has 2 bodies"
  - "a native body reference is not supported yet" (Remove, Move1)
  - "its generated body has no earlier mapped producer" (Combine1)
  - "SolidCraft refused feature: the tool does not split the body" (1 Split Body)
- Verification status `partial`; report `ok: false`. 919 "Degraded" and 2 "Dropped" losses.
- All 444 parameters written; 18 have expressions that use other parameters, for example `-detail_depth`.
- Efficiency: 2 of 188 non-sketch items (1 %); 69 of 254 items including sketches (27 %).

### M4. Fusion API read of the police "Body"

`fusion_read_timing.py`, read-only.

- 7.76 s in total: timeline 2.0 s (236 items), sketches 4.9 s (48 sketches, 2,682 curves, 2,996 points,
  699 constraints, 97 dimensions), parameters 0.05 s (444), B-rep 0.8 s (44 bodies, 1,819 faces, 5,116 edges).
- The Fusion process held 4.03 GB private memory with this design open.

### M5. Fusion API: which feature inputs can a read-only script get?

`fusion_feature_probe.py`, read-only, 0.96 s.

| Feature type | Items | Inputs readable | Error |
|---|---:|---:|---|
| Sketch, Offset Faces, Emboss, Occurrence, Derive, Construction Plane, Copy/Paste Body | 80 | 80 | none |
| Extrude | 77 | 62 | 15 × `InternalValidationError` on `profile` |
| Split Body, Remove, Combine, Fillet, Shell, Delete Face, Move | 79 | 0 | "Didn't roll editing feature back" |

Picked bodies, faces and edges of the last group can be read only after the timeline marker is rolled back to the feature.
That changes the open document's state (not the saved design), so read-only mode refuses it.
The cost of that rollback on this design is **not measured** (open question 1, task T1).
Offset Faces returned `faces = None` without a rollback, so it also needs one: 79 + 17 = 96 items in total.
The 15 extrudes whose profile did not read may need it too (not tested).

### M6. SolidCraft build speed: 78 sketch and extrude pairs

`bench78.json`: one plate, 60 cut pockets, 17 symmetric join bosses, a user parameter in the cut depth.

```powershell
& "C:\Program Files\SolidCraft\solidcraft-cli.exe" run bench78.json --timings --quiet --save bench78.sc --json-out bench78.timings.json
```

- 14.4 s wall; 10.35 s in commands: 78 extrudes 10.1 s (average 130 ms, maximum 264 ms), 78 sketches 0.17 s.

### M7. SolidCraft parallel runs of M6

```powershell
.\parallel.ps1 -N 4 -Script bench78.json -OutDir p4
```

| Processes | Wall | Per design | Speed-up | Peak memory of all SolidCraft processes |
|---:|---:|---:|---:|---|
| 1 | 17.8 s | 17.8 s | 1.0x | 0.70 GB working set, 1.24 GB private |
| 4 | 22.5 s | 5.6 s | 3.2x | 2.14 GB, 3.11 GB |
| 8 | 33.8 s | 4.2 s | 4.2x | 3.34 GB, 4.84 GB |

The totals include about 0.24 GB working set and 0.67 GB private memory of SolidCraft processes that were already running.

### M8. SolidCraft opening the Dutchman result of M1

```powershell
& "C:\Program Files\SolidCraft\solidcraft-cli.exe" bench-open out\fuel-body.sc
```

- 5.7 s wall: evaluate 1.65 s for 44 features, import checks 3.34 s.
- `solidcraft-cli script out\fuel-body.sc` failed: "not supported yet: a command script of a design with nested components (#886)".

### What these numbers mean for the Minipolis project (estimate)

Six designs: two scenes, two "Body" designs, "Box" and "Chassis". With option B at about 2 minutes per design,
the whole project converts in about 12 minutes on one core, or 4 to 5 minutes with `convert-all --jobs 4`.
The history share limits the result, not the speed.

## 3. Findings per option

### A. Bundle add-in + new Dutchman reader

- Dutchman's writer stops at the first feature that it cannot map, and it has no arm for Emboss, Offset or Derive (code).
  A better reader does not change the writer. On the police "Body", Emboss alone (10 items) blocks the rest of the timeline
  after the first emboss, whatever the reader gives.
- Dutchman's own notes say new reading belongs in cadmpeg; the Onshape reader is moving to `cadmpeg-codec-onshape` (code).
  A Fusion reader in Dutchman may not be accepted upstream as designed.
- The Onshape reader is about 8.7k lines without tests (code). Estimate for a Fusion reader: 12k to 20k lines.
- Rust is not installed. A Dutchman build from source also needs the pinned cadmpeg revision (8460f16), not the local
  clone (3de43c0), which uses other CADIR kind names (code).

### A2 and G. Bundle or live replay into SolidCraft directly

- Every feature type has a SolidCraft command (table above), and SolidCraft feature fields take expressions,
  so a parameter can drive fillet radius, shell thickness and offset distance too. Dutchman writes those as numbers (code).
- The converter can check each feature against Fusion's state at that feature: body count, volume, area, bounding box.
  A failed check is a named loss, and the converter can replace that one feature with the body Fusion computed (STEP of that
  state) and continue. Dutchman instead imports the whole rest of the timeline.
- Costs: Fusion must run, the rollback cost is not measured, the Emboss API is generic, and 15 extrude profiles did not read.
  Command scripts refuse nested components, so the build runs through the SolidCraft MCP server or per component.

### B. Per-design `.f3d` + Dutchman

- Works today, with no build. It is the best way to get correct geometry, parameters and sketches for all six designs now.
- History efficiency is 1 % of solid features on the police "Body" (measured). The result is still useful as a fallback and
  as a second opinion for A2.

### C. cadmpeg scene-decode stall

See the section "cadmpeg stall" below. Option B removes the need for this fix for this project,
because each design decodes on its own in about a minute.

### D. Upstream blocker fixes

- Each blocker hides the ones after it. The measured first blockers are body references that cadmpeg does not resolve.
  Nobody can say from these runs how many blockers come next.
- cadmpeg already decodes Emboss, Offset Faces and Derive into CADIR (code). The missing parts are in the middle:
  body-reference resolution in cadmpeg, and mapping arms plus a "continue after a failed feature" rule in Dutchman's writer.
- D is the route that needs no Fusion at conversion time. It is upstream Rust work in two projects, and the order and
  size of the fixes are unknown until each blocker is removed.
- The right place to report them is an issue for each one. Drafts are task T11; nothing is posted.

### E. New `.f3d` decoder

- cadmpeg is this decoder (32 crates), and it already decodes the "Body" designs (M1, M3). A second decoder repeats that
  work. Not recommended.

### F. Neutral formats

- Only `.f3d` and `.f3z` keep history (source: Autodesk export help). STEP is the geometry reference for every check.
- The Manufacturing Data Model API (GraphQL) and the Fusion Automation API are cloud services, need an account and Flex tokens
  for automation, and do not give the timeline with feature inputs as far as the documentation shows (source). They also send
  the design through Autodesk's cloud, which needs the user's approval.

### H. Parallel work

- Inside one design, each feature needs the one before it, so the timeline is serial. Dutchman uses 1 thread for one part
  (measured, code).
- Across designs, plain processes give 3.2x with 4 and 4.2x with 8 (measured, M7). Memory stays under 5 GB.
- Fusion runs scripts on its main thread, so the Fusion side cannot run in parallel in one Fusion process.
- An actor model such as Akka.NET adds nothing that process-level parallel work does not give here (no measured gain).
  With six designs, parallel work saves a few minutes in total.

## cadmpeg stall

This section comes from reading the cadmpeg 0.7.0 source (3de43c0). Nothing was built or profiled, because Rust is not
installed. Details and file references are in `cadmpeg-stall-analysis.md` (see "Sources and notes").

- **Where it stalls (code, plus inference).** Dutchman makes one blocking cadmpeg decode call at `Design` depth. The f3d
  decode runs on one core and reports no progress inside that call. The likely hot loops are all in the history and
  design-intent phase, which runs only at `Design` depth. The best match for the memory profile (a rise, a drop, then flat
  memory and full CPU) is the stored-state reader. Its work budget counts table entries, not decode cost, and it grows with
  file size. So on a 98 MB file it can re-decode about a thousand full B-reps (inference). Uncharged history replays,
  which restart from the oldest state when the cache is dropped above 256 states, come second.
- **Why nothing stops it (code).** cadmpeg decode has no time limit. Its work caps skip an item and never stop the session.
  Dutchman's 900 s timeout works only in its batch worker, not in a direct `convert`.
- **Options without a fix.** A geometry-depth decode skips the history phase, but then there is no history either.
  There is no option to decode one stream or one component. Per-component decode is estimated at 1 to 2 weeks,
  because components share the design records and the history.
- **Newer version.** cadmpeg 0.7.1 came out on 2026-12-09 with a change to stop binding plans at the work limit (source).
  It is not tested here: no cadmpeg binary is installed and Rust is not installed.
- **Cost of a fix (estimate).** 3 to 7 working days for someone who knows Rust: toolchain, a profile to name the loop,
  a fix, and goldens.
- **What matters for this project.** The history comes from the Fusion design records. The `.smbh` streams only bind
  picks and stored states (code). cadmpeg already maps Emboss, Offset Faces, Remove, Move, Combine, Split, Derive and
  Copy/Paste into CADIR (code). So for the "Body" designs the losses in M3 do not come from decoding. They come from
  unresolved body references and from Dutchman's writer. A stall fix does not change the history share. Exporting each
  design alone (M2, M3) already avoids the stall.

## 4. Recommendation

Use B now and build A2 for the history.

1. **B now.** Export each Minipolis design from Fusion as its own `.f3d` (1.5 s each) and convert with Dutchman
   (about 2 minutes each, under 2 GB). This gives every design with correct geometry, all parameters and all sketches
   today, and it avoids the scene stall.
2. **A2 for the history.** Keep the exporter half of the bundle design (`docs/specs/2026-12-09-fusion-bundle-design.md`):
   the add-in, the bundle layout, the states for picks and the "do not save" rules. Replace the Rust Dutchman reader with a
   Python converter that maps each bundle feature to a SolidCraft command and checks it against the state that Fusion recorded.

Reasons:

- **Efficiency ceiling.** A2 is limited by SolidCraft, which has all 15 feature types. A is limited by Dutchman's writer,
  which stops at the first blocker and has no Emboss, Offset or Derive mapping (code). B is at 1 % today (measured).
- **Silent geometry change.** A2 checks each feature against Fusion's own result. A failed check becomes a named loss with
  that feature's body imported. A wrong shape is found at the feature that made it, and later features still convert.
- **Cost.** Python only, no Rust toolchain, about half the code of A (estimate). Fusion add-ins are Python, so the exporter
  and the converter share one language and one data model.
- **Speed.** The Fusion read is 7.8 s and the SolidCraft build of 78 extrudes is about 10 s (measured). The unknown is the
  rollback cost (T1). If T1 shows that rollback is too slow, A and A2 fail together, and option D becomes the main route.

If a conversion without a running Fusion is a requirement, choose D instead of A2. D keeps the `.f3d` route and fixes the
blockers in cadmpeg and Dutchman, but its size is unknown (section 3, D).

A2 does not give an upstream Dutchman format. If a reusable tool for other people is a goal, the bundle stays the same,
and a Dutchman reader can come later from the same bundle (open question 2).

## 5. Open questions for the user

Most important first.

1. **May the exporter roll the timeline marker back in an open design?** The picks of 96 of 236 items can only be read
   that way (M5). The design is not saved: the exporter closes it without saving. Without this, A and A2 cannot read Remove,
   Split Body, Combine, Fillet, Shell, Delete Face, Move or Offset Faces inputs, and only option D is left.
2. **Do you keep approach A, or switch to A2?** The spec records that you picked A. The measurements show that A's result is
   limited by Dutchman's writer. A2 reuses the same exporter.
3. **Is a publishable, reusable converter a goal, or is converting Minipolis enough?** This decides between a Dutchman reader
   later and a personal tool.
4. **May Fusion stay online and signed in during export?** The project walk (folders, designs, Derive links) needs the Fusion
   Data API, which is online only (source).
5. **When a feature cannot convert, what do you want?** Recommended: import Fusion's body for that one feature, record a named
   loss with the closest SolidCraft command, and continue.
6. **Should a derived body link to the converted "Chassis" design (`component.insert_design`, linked), or be a plain copy?**
7. **May I draft upstream issues for the measured Dutchman blockers (T11)?** Drafts only; you post them.

## 6. Task plan

Model rule: sonnet by default, haiku for lookups, opus for design or hard debugging.
Each prompt runs in a fresh session. The working folder is the user's converter repository (spec: `C:\source\personal\`),
which does not exist yet; T3 creates it.

| Task | Model | Depends on | Status |
|---|---|---|---|
| T1 Measure rollback and state capture cost | sonnet | user answer to question 1 | Not Started |
| T2 Baseline: every design through Dutchman | sonnet | none | Not Started |
| T3 Exporter add-in v0 | sonnet | T1 | Not Started |
| T4 Converter core: parameters, sketches, extrudes | sonnet | bundle schema from T3 (can start from fixtures) | Not Started |
| T5 Pick matching and per-feature check | opus | T3, T4 | Not Started |
| T6 Body operations | sonnet | T5 | Not Started |
| T7 Emboss, planes, copies, Derive | sonnet | T5 | Not Started |
| T8 Fallback per feature and loss report | sonnet | T5 | Not Started |
| T9 Project walk and parallel runs | sonnet | T3 | Not Started |
| T10 Acceptance on both "Body" designs | sonnet | T2, T6, T7, T8, T9 | Not Started |
| T11 Draft upstream issues for Dutchman blockers | haiku | T2 | Not Started |

Parallel groups: T2 and T11 run at any time. After T3: T4 and T9 run in parallel. After T5: T6, T7 and T8 run in parallel.
T5 blocks T6 to T8 because they all use its pick matching and check. T1 is a gate: if rollback is too slow, stop and re-plan.

### T1. Measure rollback and state capture cost

```text
Goal: measure, on the Fusion design "Body" (HexFold > Minipolis > 02 - Police Station), how long it takes to roll the
timeline marker to each item that has picked inputs and to capture its state.
Rules: never save the design. Use one Fusion script through the Fusion MCP server. Before you start, record the marker
position. At the end, put the marker back and close the design without saving (userConfirmedCloseWithoutSave only if the
user agreed). Write nothing outside the scratch folder.
Steps: for each timeline item of type Split Body, Remove, Combine, Fillet, Shell, Delete Face, Move or Offset Faces:
roll to just before it (TimelineObject.rollTo(True)), time the roll, then read the feature inputs (bodies, faces, edges,
tool) and, for each body, the face count, edge count, volume, area and bounding box. Time each part.
Report: a table per feature type with count, median and maximum roll time and capture time, the total, Fusion's peak
memory, and every input that still cannot be read. Say if the total is under 10 minutes.
```

### T2. Baseline: every design through Dutchman

```text
Goal: convert each Minipolis design (Box, Chassis, both scenes, both "Body" designs) with Dutchman 0.5.1, one design per
.f3d, and record wall time, peak memory and history counts.
Read C:\Users\chris\AppData\Local\Programs\Dutchman\AGENTS.md first.
Steps: open each design in Fusion through the Fusion MCP server, export it as .f3d and .step with a read-only script
(exportManager; do not save), close it without saving. Then run `dutchman convert-all <folder> --out-dir <new> --json
--jobs 4`. Use the measure.ps1 script in docs\reports\2026-12-09-fusion-to-solidcraft-scripts for single runs.
Report: per design: wall time, peak committed memory, items rebuilt per kind, first blocker per part, parameter count.
Keep all files local. Do not send reports anywhere.
```

### T3. Exporter add-in v0

```text
Goal: build the Fusion add-in "Export Fusion bundle" from docs\specs\2026-12-09-fusion-bundle-design.md (sections
"Bundle format", "Selections", "Add-in behavior"), in Python, in a new repository at C:\source\personal\fusion-bundle.
Use the rollback method and timings from task T1's report.
Scope v0: manifest, timeline.json, parameters.json, components.json, sketches, feature files for the 15 feature types of
the police "Body" inventory, states for every feature with picks, export.step. Progress by timeline index, a stop
button, write to a temporary name then rename, close without saving.
Done: the police "Body" exports in one run; the design shows isModified False after the marker is reset, or the add-in
tells the user to close without saving; a JSON schema file for each member; three small test designs (one feature type each)
exported into tests\fixtures.
```

### T4. Converter core: parameters, sketches, extrudes

```text
Goal: a Python package `fusion2solidcraft` that reads a fusion-bundle and builds the design in SolidCraft through the
SolidCraft MCP server (batch calls), or as solidcraft-cli command scripts for designs without nested components.
First run `solidcraft-cli skill solidcraft-modeling` and read SKILL.md and reference.md in full.
Scope: user and model parameters with names and expressions (unit cm in the bundle, mm in SolidCraft); sketches with lines,
arcs, circles, ellipses, elliptical arcs, splines, text, construction flags, constraints and dimensions as parameter
expressions; extrudes with distance extents, one or two sides, new, join, cut.
Done: the fixtures from T3 (or hand-written fixtures that follow its schema) convert, `sketch.solve` gives the same
degrees of freedom as Fusion reported, and changing a user parameter in SolidCraft moves the dependent features.
```

### T5. Pick matching and per-feature check

```text
Goal: design and build the part of fusion2solidcraft that (1) finds, in the SolidCraft model, the face, edge or body that
each Fusion pick names, using the state snapshots of the bundle, and (2) checks each converted feature against the Fusion
state after it: body count, and per body face count, edge count, volume (relative 1e-4), area (1e-3) and bounding box
(0.01 mm). Use measure and body_topology from the SolidCraft MCP server.
Rules: no match or more than one match is a loss `fusion/selection.ambiguous`; a failed check is a loss
`fusion/feature.geometry-differs`. Never accept a feature that fails its check.
Done: unit tests with the T3 fixtures, and a report of matches and checks for the first 30 items of the police "Body".
```

### T6. Body operations

```text
Goal: map Remove, Split Body, Combine, Move, Delete Face, Offset Faces, Shell and Fillet from the bundle to SolidCraft
(Remove feature, solid.split_body, solid.combine, solid.move, face.delete, solid.offset_face, solid.shell, solid.fillet),
using T5's pick matching and check after each feature. Put parameter expressions in every field that takes one.
Done: each type converts on a one-feature fixture and on its items in the police "Body", or produces a named loss that says
why and which SolidCraft command is closest.
```

### T7. Emboss, planes, copies, Derive

```text
Goal: map Emboss (solid.emboss), Construction Plane (construct.plane.*), Copy/Paste Body (solid.move with copy) and
Derive (component.insert_design linked to the converted source design; convert the source first) with T5's check.
The Fusion API gives only generic Emboss data: record what it gives and check each result.
Done: the 10 Emboss items of the police "Body" convert or produce a named loss each; the "Body" design links to the
converted "Chassis" design.
```

### T8. Fallback per feature and loss report

```text
Goal: when a feature cannot convert or fails its check, import Fusion's body for that state (STEP from the bundle state),
record a named loss with the closest SolidCraft command as the suggestion, and continue with the next feature.
Write a conversion report per design: each timeline item as converted, converted-with-fallback or lost, with the reason.
Done: the police "Body" converts end to end with no stop; the report counts match the timeline (236 items).
```

### T9. Project walk and parallel runs

```text
Goal: export every design of the Fusion project folder "Minipolis" with the T3 add-in, keep the folder tree, and record the
Derive and external-reference links (DataFile.childReferences and parentReferences, plus the Derive features). Convert in
dependency order (a source before the designs that derive from it), with independent designs in parallel processes
(at most 4 at once; M7 measured 3.2x at 4).
Done: a SolidCraft folder tree that mirrors the Fusion folders, one .sc per design, links in place, and a run log with
wall time and peak memory per design.
```

### T10. Acceptance on both "Body" designs

```text
Goal: convert the police "Body" (v13) and the gas station "Body" (v58) with fusion2solidcraft, and compare with the
Dutchman baseline from T2.
Report: efficiency (items converted with a passed check, divided by all items), losses by code, wall time and peak memory,
and the final STEP comparison. Accept when every item is converted or a named loss, the final geometry matches export.step,
and changing body_wall_thickness and detail_depth in SolidCraft rebuilds without errors.
```

### T11. Draft upstream issues for Dutchman blockers

```text
Goal: draft (do not post) one GitHub issue per measured Dutchman 0.5.1 blocker on the Minipolis "Body" designs:
unresolved native body references (Remove, Move), Combine "no earlier mapped producer", Split Body refused, no mapping for
Emboss, Offset and Derive. Use only anonymous facts: no file names, paths, part names or sizes. Follow
the procedure in C:\Users\chris\AppData\Local\Programs\Dutchman\AGENTS.md. Put the drafts in docs\drafts\ for the user.
```

## Sources and notes

- Dutchman writer coverage with file and line references:
  `C:\Users\chris\AppData\Roaming\Claude\side-session-notes\local_074b06bf-e94f-4566-860f-c840d4a8a6be\dutchman-writer-coverage.md`
- Web research with URLs: `...\local_074b06bf-e94f-4566-860f-c840d4a8a6be\web-research-fusion-export.md`
- cadmpeg stall analysis: `...\local_074b06bf-e94f-4566-860f-c840d4a8a6be\cadmpeg-stall-analysis.md`
- Raw run output (JSON reports, timings) is in the session scratch folder and is not kept.
