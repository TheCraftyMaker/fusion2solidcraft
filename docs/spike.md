# Fusion spike results

Design: the police station "Body" design (HexFold > Minipolis > 02 - Police Station, lineage
`urn:adsk.wipprod:dm.lineage:ziHe9JMlSt-eED8tvM3Z1w`), Fusion 2707.1.23, 236 timeline items.
Scripts in `spike/`: `rollback_cost.py`, `token_stability.py`, `result_step_cost.py`, `design_facts.py`.
Each script records the marker position at the start and puts it back first in a `finally` block, then checks it.
None saves the design.

## Gate verdict

The gate stops the plan. One of its two conditions is met.

- Time: passes. Rollback and capture of all 96 picked items take 3.7 s to 5.8 s in total (limit: 30 minutes).
  The longest single rollback was 0.455 s.
- Entity tokens: the stop condition is met for faces and edges. The token of a face or edge changes when the marker
  moves forward over later features, also when its geometry does not change. Between marker positions 190 and 210,
  404 of 1,173 faces (34 %) and 1,187 of 3,460 edges (34 %) with a unique geometric signature have a different token.
  Body tokens did not change in any of 20 candidates (see "Entity token stability").

The bundle design in the spec does not use face or edge tokens across marker positions: it records a point, a type and
a size for each face and edge pick, and uses tokens for bodies only. The plan must still be re-planned with the user,
as the gate rule says.

## Rollback time per feature type

Time to set `timeline.markerPosition` to the index of the item, in ascending order of index, starting at the end.
Capture is the time to read the picks of the item (bodies, faces, edges, profile) with the data the add-in records.
The first run is the first measurement on this design. The second run was after the design was closed and opened
again, and is faster.

| Feature type | Items | Median (s) | Max (s) | Total, run 1 (s) | Total, run 2 (s) | Capture total, run 1 (s) |
|---|---:|---:|---:|---:|---:|---:|
| Split Body | 20 | 0.058 | 0.138 | 1.270 | 0.854 | 0.079 |
| Remove | 24 | 0.033 | 0.072 | 0.786 | 0.695 | 0.028 |
| Combine | 7 | 0.115 | 0.172 | 0.684 | 0.391 | 0.037 |
| Fillet | 11 | 0.039 | 0.116 | 0.621 | 0.373 | 0.054 |
| Shell | 2 | 0.057 | 0.083 | 0.114 | 0.044 | 0.012 |
| Delete Face | 13 | 0.036 | 0.091 | 0.579 | 0.463 | 0.034 |
| Move | 2 | 0.304 | 0.455 | 0.608 | 0.364 | 0.005 |
| Offset Faces | 17 | 0.036 | 0.133 | 0.852 | 0.565 | 0.013 |
| All 8 types | 96 | - | 0.455 | 5.514 | 3.749 | 0.262 |
| Extrude (15 unread profiles) | 15 | 0.036 | 0.078 | 0.641 | 0.425 | 0.093 |

Median and maximum are from run 1.

- No pick read failed after a rollback. This includes the 15 extrudes whose profile does not read at the end of the
  timeline. Their profile reads as BRepFace objects after a rollback. Extrude42 (index 187) read 2 picks without an
  error.
- Without a rollback, all 15 profile reads raise `RuntimeError` with the text `2 : InternalValidationError : res...`.
  `design_facts.py` and `rollback_cost.py` record the exception type.
- Jumps from the end of the timeline, run 1 / run 2: to item 0 in 0.393 s / 0.278 s, to item 118 in 0.321 s / 0.210 s,
  to item 6 in 0.363 s / 0.277 s.
- Return jumps to the end, run 1 / run 2: from item 0 0.721 s / 0.449 s, from item 6 0.624 s / 0.476 s,
  from item 118 9.288 s / 5.800 s. A forward move over many items recomputes them, so the return from the middle of the
  timeline is the slowest move.

## Capture time per state

Time to read the data of a full state: the token and a signature of every body, face and edge of the design.

| Marker position | Bodies | Faces | Edges | Time (s) |
|---:|---:|---:|---:|---:|
| 236 (end) | 44 | 1,819 | 5,112 | 3.3 to 4.9 |
| 210 | 17 | 1,458 | 4,172 | 2.9 |
| 200 | 15 | 1,321 | 3,774 | 2.5 to 3.8 |
| 150 | 14 | 1,244 | 3,537 | 2.4 to 2.9 |
| 100 | 10 | 866 | 2,559 | 1.7 to 2.7 |
| 50 | 7 | 743 | 2,223 | 1.8 |

The edge count at the end is 5,112 of 5,116 edges. 4 edges have no geometry (`BRepEdge.geometry` is `None`), so the
script cannot compute a signature and skips them. They are not in the counts above. No edge without vertices (closed
curve) was skipped: closed edges get their end points from the evaluator.

Time to read the check data of the bodies after one feature (token, name, face count, edge count, volume, area,
bounding box): 0.002 s to 0.007 s for 1 to 3 bodies of 10 to 62 faces, 0.031 s for the 256-face Emboss1 body and
0.046 s for the 502-face body of Move1.

## Entity token stability

Method: the script takes a snapshot of every body, face and edge at an origin marker position and at later positions.
An entity is a candidate when its geometric signature is unique at the origin and unique at every later position, so the
same signature names the same geometry everywhere. A signature of a face is its surface type, area and centroid. A
signature of an edge is its curve type, length and the start, middle and end points. A signature of a body is its name,
volume, face count and edge count. A candidate whose token at a later position differs from its token at the origin is a
token change. All candidates are counted, not a sample. A change can mean that a later feature rebuilt the face or edge.
For the add-in, both cases are a token change.

Origin 100, later positions 150, 200 and 236:

| Kind | Candidates | Changed at 150 | Changed at 200 | Changed at 236 |
|---|---:|---:|---:|---:|
| Body | 6 | 0 | 0 | 0 |
| Face | 684 | 90 (13 %) | 93 (14 %) | 125 (18 %) |
| Edge | 2,185 | 346 (16 %) | 355 (16 %) | 465 (21 %) |

Origin 50, later positions 100, 150, 200 and 236:

| Kind | Candidates | Changed at 100 | Changed at 150 | Changed at 200 | Changed at 236 |
|---|---:|---:|---:|---:|---:|
| Body | 1 | 0 | 0 | 0 | 0 |
| Face | 589 | 3 (0.5 %) | 78 (13 %) | 78 (13 %) | 87 (15 %) |
| Edge | 1,898 | 40 (2 %) | 273 (14 %) | 273 (14 %) | 313 (16 %) |

Origin 190, later positions 210 and 236:

| Kind | Candidates | Changed at 210 | Changed at 236 |
|---|---:|---:|---:|
| Body | 13 | 0 | 0 |
| Face | 1,173 | 404 (34 %) | 404 (34 %) |
| Edge | 3,460 | 1,187 (34 %) | 1,187 (34 %) |

- Face and edge tokens do change. The changes happen at the features between the two positions: the counts at 210 and
  236 are equal for the candidates of origin 190.
- Body tokens did not change in 20 candidate bodies (6, 1 and 13 in the three runs). Candidate bodies are bodies whose
  name, volume and counts do not change between the positions. The runs say nothing about the token of a body that a
  later feature changed. A first version of the script (a sample of 10 entities at the end of the timeline) saw one
  body keep its token while its volume changed, and 10 cases where a face or edge signature had a different token.
- Moving the marker to a position and back to the same position gives the same tokens (30 of 30 in the first
  version). This shows that the tokens are repeatable. It does not show that they are stable between positions.

Consequence for the bundle: a face or edge token read at one marker position cannot find the same face or edge at
another position. The add-in must find the picks of a feature at the marker position just before that feature, and must
record a point, a type and a size for each pick, as the spec says. A bundle that stores face or edge tokens for the
converter to use across features does not work. A body token links a body across positions when the body does not change.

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

- Each export took 0.10 s to 0.58 s. The size is 12 KiB to 1.04 MiB. An export from a scratch document has a floor of
  about 0.1 s, which is the cost of an empty export (the Derive row).
- `DeriveFeature.bodies` is empty at item 0. The add-in must read the derived bodies another way, for example from the
  bodies of the root component at the marker after item 0.
- The copy of the bodies (`TemporaryBRepManager.copy`) took 0.000 s to 0.013 s, and their add to the scratch
  document 0.000 s to 0.028 s.
- Export of the whole root component at the end of the timeline (for `export.step`): 1.88 s to 2.39 s, 2.34 MiB.
- Estimate for the STEP of one set of bodies per solid item: the mean of the 12 times above is 0.173 s. For 188 solid
  items that is about 33 s. The 12 features are not a random sample.

## Design facts

`design_facts.py` read these values from the design.

- The design has 188 items that are not sketches and 48 sketches. One item is not healthy: Extrude42 (index 187, health
  state 4, empty message).
- The root component "Body" has 31 bodies and 2 occurrences: `Supports:1` (component `Supports`, 12 bodies) and
  `Window:1` (component `Window`, 1 body). `design.allComponents` has 3 components. The 44 bodies in the end state are
  31 + 12 + 1. The occurrences are timeline items 36 and 150. The add-in must read the bodies of each component,
  not only of the root component.
- The document is saved (`isSaved` is `True`) and `isModified` is `True` after the first marker move.

## Memory

- Fusion private memory, sampled before and after a full run: 4.11 GB before and 4.26 GB after (second run), 4.13 GB
  at the start of `design_facts.py`. The research report gives 4.03 GB.
- The peak private memory of the Fusion process since Fusion started is 6.48 GB (`PeakPagefileUsage`). It was the
  same before and after the second run, so the runs of this spike did not raise it. It is a ceiling, not a measurement
  of the add-in. The first run was not sampled before it ran.

## Document state

- `design.isModified` was `False` before the first marker move and `True` after it. It stays `True` after the
  marker goes back to the end. The spike did not save the design.
  The add-in must tell the user to close the design without saving (spec, "Selections").
- The marker position was 236 (the end) at the start and at the end of every run.
- Extrude42 (index 187) is unhealthy. The scripts read its picks at index 187 without a change to it.
