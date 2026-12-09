# Fusion spike results

Design: HexFold > Minipolis > 02 - Police Station > Body, version 13. Fusion 2707.1.23. 236 timeline items.
Scripts: `spike/rollback_cost.py`, `spike/token_stability.py`, `spike/result_step_cost.py`.
Each script records the marker position at the start and puts it back in a `finally` block. None saves the design.

## Gate verdict

The gate passes. Rollback and capture of all 96 picked items take 5.8 s in total (limit: 30 minutes).
Entity tokens do not change when the marker moves: 30 of 30 sampled entities have the same token after a round trip.
The 15 unread extrude profiles read after a rollback. The 96-item figure is the same as in the research report.

## Rollback time per feature type

Time to set `timeline.markerPosition` to the index of the item, in ascending order of index, starting at the end.
Capture is the time to read the picks of the item (bodies, faces, edges, profile) with the data the add-in records.

| Feature type | Items | Rollback median (s) | Rollback max (s) | Rollback total (s) | Capture total (s) |
|---|---:|---:|---:|---:|---:|
| Split Body | 20 | 0.058 | 0.138 | 1.270 | 0.079 |
| Remove | 24 | 0.033 | 0.072 | 0.786 | 0.028 |
| Combine | 7 | 0.115 | 0.172 | 0.684 | 0.037 |
| Fillet | 11 | 0.039 | 0.116 | 0.621 | 0.054 |
| Shell | 2 | 0.057 | 0.083 | 0.114 | 0.012 |
| Delete Face | 13 | 0.036 | 0.091 | 0.579 | 0.034 |
| Move | 2 | 0.304 | 0.455 | 0.608 | 0.005 |
| Offset Faces | 17 | 0.036 | 0.133 | 0.852 | 0.013 |
| All 8 types | 96 | - | 0.455 | 5.514 | 0.262 |
| Extrude (15 unread profiles) | 15 | 0.036 | 0.078 | 0.641 | 0.093 |

- No pick read failed after a rollback. This includes the 15 extrudes whose profile gave `InternalValidationError`
  without a rollback. Their profile read as BRepFace objects. Extrude42 (index 187) gave 2 picks without an error.
- The longest single rollback was 0.455 s. The 2-minute limit was never near.
- Jumps from the end of the timeline: to item 0 in 0.393 s, to item 118 in 0.321 s, to item 6 in 0.363 s.
- Return jumps: from item 0 to the end 0.721 s, from item 6 to the end 0.624 s, from item 118 to the end 9.288 s.
  A move forward over many items recomputes the items, so the return from the middle of the timeline is the slowest move.
- Marker restore after the last item of each run: 0.001 s to 0.351 s.

## Capture time per state

Time to read the data of a full state: the token and a signature of every body, face and edge of the design.

| Marker position | Bodies | Faces | Edges | Time (s) |
|---:|---:|---:|---:|---:|
| 236 (end) | 44 | 1,819 | 5,112 | 4.899 |
| 200 | 15 | 1,321 | 3,774 | 3.548 |
| 150 | 14 | 1,244 | 3,537 | 2.921 |
| 100 | 10 | 866 | 2,559 | 1.887 |

Time to read the check data of the bodies after one feature (token, name, face count, edge count, volume, area,
bounding box): 0.002 s to 0.007 s for 1 to 3 bodies of 10 to 62 faces, 0.031 s for the 256-face Emboss1 body and
0.046 s for the 502-face body of Move1.

## Entity token stability

10 bodies, 10 faces and 10 edges were sampled at the end of the timeline, evenly spaced in the list of all entities.
The same design was then read at marker positions 200, 150 and 100, and again after the marker returned to the end.
An entity is matched in two ways: by token, and by signature. A signature of a face is its surface type, area and
centroid. A signature of an edge is its curve type, length and end points. A signature of a body is its name, volume,
face count and edge count.

| Position | Kind | Sampled | Token present | Same signature | Signature found, same token | Signature found, other token |
|---:|---|---:|---:|---:|---:|---:|
| 200 | Body | 10 | 4 | 4 | 4 | 0 |
| 200 | Face | 10 | 5 | 5 | 5 | 2 |
| 200 | Edge | 10 | 5 | 5 | 5 | 3 |
| 150 | Body | 10 | 3 | 3 | 3 | 0 |
| 150 | Face | 10 | 4 | 4 | 4 | 2 |
| 150 | Edge | 10 | 4 | 4 | 4 | 2 |
| 100 | Body | 10 | 2 | 1 | 1 | 0 |
| 100 | Face | 10 | 4 | 4 | 4 | 1 |
| 100 | Edge | 10 | 4 | 4 | 4 | 0 |
| 236 after the round trip | Body, Face, Edge | 30 | 30 | 30 | 30 | 0 |

- Every sampled face and edge whose token exists at an earlier position has the same signature there (26 of 26).
  For bodies it is 8 of 9. The exception is described below.
- After the marker returned to the end, the set of tokens of all bodies, faces and edges equals the set from before
  the move. `Design.findEntityByToken` found the token in 30 of 30 cases.
- A token can exist at an earlier position with a changed signature. This happened for one body at position 100:
  the body token stays, and the geometry of the body is different because a later feature changed it.
- In 8 cases (faces and edges) a different token had the same signature as the sampled entity. The script cannot tell
  if this is a symmetric duplicate or a rebuilt entity. The add-in must not use a signature alone to find an entity.
- Entities that do not exist at an earlier position have no token there. The sample is from the end of the
  timeline, so most absent entities were made by a later feature.

Consequence for the bundle: a token read at one marker position names the same entity at another position when
the entity exists at both. The add-in can record tokens for the converter to link a pick to a body at a different
position. The add-in still records a point and a size for each face and edge pick, because the converter has no
Fusion token in SolidCraft.

## STEP export of the bodies after one feature

`ExportManager.createSTEPExportOptions` accepts only a Component. The script copies the bodies that
`feature.bodies` gives with `TemporaryBRepManager` into a scratch direct-design document, exports its root
component, and closes the scratch document without saving. The marker is at the position after the feature.

| Index | Feature | Bodies | Faces | STEP time (s) | STEP size (KiB) |
|---:|---|---:|---:|---:|---:|
| 3 | Extrude1 | 1 | 10 | 0.109 | 14.5 |
| 6 | Split1 | 2 | 10 | 0.102 | 12.6 |
| 10 | Combine1 | 1 | 12 | 0.110 | 16.4 |
| 22 | Fillet1 | 1 | 38 | 0.119 | 51.4 |
| 23 | Shell1 | 1 | 62 | 0.141 | 87.1 |
| 24 | OffsetFaces10 | 1 | 62 | 0.143 | 87.2 |
| 74 | DeleteFace1 | 1 | 14 | 0.109 | 20.9 |
| 102 | Emboss1 | 1 | 256 | 0.273 | 425.7 |
| 235 | Combine10 | 1 | 11 | 0.114 | 15.5 |
| 1 | Move1 | 1 | 502 | 0.579 | 1,062.6 |
| 154 | Split3 | 3 | 57 | 0.175 | 80.2 |
| 0 | Derived from Chassis v26 | 0 | 0 | 0.105 | 3.4 |

- Each export took 0.10 s to 0.58 s. The size is 12 KiB to 1.04 MiB. A scratch-document export has a floor of about
  0.1 s, which is the cost of an empty export.
- `DeriveFeature.bodies` is empty at item 0. The derived geometry is not in `feature.bodies`. The add-in must read
  the derived bodies another way, for example from the bodies of the root component at the marker after item 0.
- The copy of the bodies (`TemporaryBRepManager.copy`) took 0.000 s to 0.013 s, and their add to the scratch
  document 0.000 s to 0.028 s.
- Export of the whole root component at the end of the timeline (for `export.step`): 2.39 s, 2.34 MiB.
- Estimate for the export of the 188 solid items: about 188 x 0.15 s = 28 s for STEP, about 6 s for rollback.

## Sub-components

The "Body" design has bodies in sub-components. The root component "Body" has 31 bodies and 2 occurrences:
`Supports:1` (component `Supports`, 12 bodies) and `Window:1` (component `Window`, 1 body).
`design.allComponents` has 3 components. The 44 bodies in the end state are 31 + 12 + 1.
The occurrences are timeline items 36 and 150. The add-in must read the bodies of each component, not only
of the root component.

## Memory

- Fusion private memory with the design open: 4.10 GB to 4.28 GB during the runs (4.03 GB in the research report).
- Peak private memory of the Fusion process since it started: 6.48 GB (`PeakPagefileUsage`). The peak was set
  during the first run of `rollback_cost.py` and did not change in the later runs.

## Document state

- `design.isModified` was `False` before the first marker move and `True` after it. It stays `True` after the
  marker goes back to the end. The design is saved (`isSaved` is `True`) and was not saved by the spike.
  The add-in must tell the user to close the design without saving (spec, "Selections").
- The marker position was 236 (the end) at the start and at the end of every run.
- Extrude42 (index 187) is unhealthy. The scripts read its picks at index 187 without a change to it.
