# Fusion spike results

Design: the police station "Body" design (HexFold > Minipolis > 02 - Police Station, lineage
`urn:adsk.wipprod:dm.lineage:ziHe9JMlSt-eED8tvM3Z1w`), Fusion 2707.1.23, 236 timeline items.
Scripts in `spike/`: `rollback_cost.py`, `token_stability.py`, `body_token_chain.py`, `result_step_cost.py`,
`design_facts.py`.
The scripts share helpers from `spike_common.py` in the same folder, so that folder must be on `sys.path` when the
Fusion MCP server runs a script.
Each script records the marker position at the start and puts it back first in a `finally` block, then checks it.
None saves the design.

## Gate verdict

- Time: passes. Rollback and capture of all 96 picked items take 3.4 s to 5.8 s in total (limit: 30 minutes).
  The longest single rollback was 0.455 s.
- Face and edge tokens: not stable. The token of a face or edge changes when the marker moves forward over later
  features, also when its geometry does not change (34 % of faces and edges between positions 190 and 210).
  The bundle picks faces and edges by world point.
- Body tokens: stable. 163 of 164 picked-body cases match, 0 changed, 1 has no earlier feature to compare (the derived
  body "Chassis"). The match needs the token of the native body: a body that is read through an occurrence has a
  different token (see "Body tokens across modifying features").

## Rollback time per feature type

Time to set `timeline.markerPosition` to the index of the item, in ascending order of index, starting at the end.
Capture is the time to read the picks of the item (bodies, faces, edges, profile) with the data the add-in records.
The table is the last of several passes. The totals of the 96 rollbacks over all passes were 3.2 s to 5.5 s, and the
longest single rollback was 0.455 s (Move1).

| Feature type | Items | Rollback median (s) | Rollback max (s) | Rollback total (s) | Capture total (s) | Items with no picks |
|---|---:|---:|---:|---:|---:|---:|
| Split Body | 20 | 0.023 | 0.079 | 0.657 | 0.049 | 0 |
| Remove | 24 | 0.021 | 0.054 | 0.623 | 0.026 | 0 |
| Combine | 7 | 0.048 | 0.075 | 0.339 | 0.019 | 0 |
| Fillet | 11 | 0.028 | 0.061 | 0.360 | 0.039 | 0 |
| Shell | 2 | 0.021 | 0.022 | 0.043 | 0.009 | 0 |
| Delete Face | 13 | 0.023 | 0.054 | 0.358 | 0.023 | 0 |
| Move | 2 | 0.186 | 0.300 | 0.373 | 0.004 | 0 |
| Offset Faces | 17 | 0.024 | 0.081 | 0.493 | 0.031 | 0 |
| All 8 types | 96 | - | 0.300 | 3.246 | 0.200 | 0 |
| Extrude (15 unread profiles) | 15 | 0.022 | 0.051 | 0.412 | 0.033 | 0 |

- The picks of Offset Faces are in `OffsetFacesFeature.inputFaces`. The property `faces` holds the result faces and is
  empty at the marker position before the feature.
- No pick read failed after a rollback. This includes the 15 extrudes whose profile does not read at the end of the
  timeline. Their profile reads as BRepFace objects after a rollback. Extrude42 (index 187) read 2 picks without an
  error.
- Without a rollback, all 15 profile reads raise `RuntimeError` with the text `2 : InternalValidationError : res...`.
  `design_facts.py` and `rollback_cost.py` record the exception type.
- Jumps from the end of the timeline (two passes): to item 0 in 0.28 s to 0.39 s, to item 118 in 0.21 s to 0.32 s,
  to item 6 in 0.28 s to 0.36 s.
- Return jumps to the end (two passes): from item 0 0.45 s to 0.72 s, from item 6 0.48 s to 0.62 s,
  from item 118 5.8 s to 9.3 s. A forward move over many items recomputes them, so the return from the middle of the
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
- A move to a position and back to the same position gives the same tokens (30 of 30 sampled entities). This shows
  that tokens are repeatable. It does not show that they are stable between positions.

### Features that change face and edge tokens between positions 190 and 210

Origin 190, one snapshot at each position from 191 to 210 (1,208 face candidates and 3,511 edge candidates).
Position p is the state after timeline item p-1. The table lists the positions where the number of changed tokens grows.

| Position | Item that ran last | Faces changed (total) | Edges changed (total) |
|---:|---|---:|---:|
| 192 | 191 Extrude43 | 21 | 57 |
| 193 | 192 OffsetFaces10 | 28 | 81 |
| 195 | 194 Fillet12 | 31 | 90 |
| 197 | 196 Extrude45 | 63 | 171 |
| 210 | 209 Extrude53 | 439 | 1,238 |

The other items between 190 and 209 (Extrude44, 47, 48, 49, 50, 51 and 52, Fillet14, Fillet15, and the sketches) change
no token of the candidates. Extrude53 changes 376 faces and 1,067 edges, which is most of the 36 % at position 210.
Body tokens do not change at any of these positions (13 of 13 candidates).

Consequence for the bundle: faces and edges are picked by world point. The add-in records a point, a type and a size
for each face and edge pick at the marker position just before the feature, and the converter resolves the point in
SolidCraft. A face or edge token read at one marker position cannot find the same face or edge at another position.

## Body tokens across modifying features

`body_token_chain.py` tests what the converter needs: a picked body keeps the token that the feature that last changed
it reported.

Method:

- Phase A. For each of the 236 timeline items i, the marker goes to i+1 and the script records result(i): the bodies in
  `feature.bodies` with token, name, component, volume, face count and edge count. 185 items have a `bodies` property
  (25 of them return no body, for example Derive and Remove). 51 items have none (sketches, planes, occurrences).
- Phase B. For each of the 96 picked items k (Split Body, Remove, Combine, Fillet, Shell, Delete Face, Move,
  Offset Faces), the marker goes to k. The script takes every picked body: targets, tools and the owner bodies of picked
  faces and edges. T is the token of that body.
- j is the latest item before k whose result(j) holds a body with the same name and component. Match: T equals the token
  in result(j). Changed: T is different. Unknown: no such j.

Results for 164 picked-body cases (all 96 items read, 0 read errors):

| Item k | Match | Changed | Unknown |
|---|---:|---:|---:|
| Split Body | 50 | 0 | 0 |
| Remove | 24 | 0 | 0 |
| Combine | 37 | 0 | 0 |
| Fillet | 11 | 0 | 0 |
| Shell | 2 | 0 | 0 |
| Delete Face | 13 | 0 | 0 |
| Move | 6 | 0 | 1 |
| Offset Faces | 20 | 0 | 0 |
| Total | 163 | 0 | 1 |

| Item j that last changed the body | Match | Changed | Unknown |
|---|---:|---:|---:|
| Extrude | 48 | 0 | 0 |
| Split Body | 64 | 0 | 0 |
| Combine | 14 | 0 | 0 |
| Offset Faces | 11 | 0 | 0 |
| Delete Face | 10 | 0 | 0 |
| Copy/Paste Body | 6 | 0 | 0 |
| Move | 6 | 0 | 0 |
| Fillet | 2 | 0 | 0 |
| Shell | 1 | 0 | 0 |
| Emboss | 1 | 0 | 0 |
| none | 0 | 0 | 1 |

- The unknown case is item 1 (Move1) with the body "Chassis" in the component "Body". `DeriveFeature.bodies` is empty, so
  no earlier feature reports it. The state holds one token for this body at every position up to k.
- Occurrence bodies: 37 of the 164 picks are bodies of the sub-components `Supports` and `Window`. The API returns
  them as proxies in the context of an occurrence, and the proxy token differs from the native token in all 37 cases.
  Compared with the token of the proxy, these 37 cases are "changed". Compared with the token of `nativeObject`, they
  match. The native token of such a body does not change between j+1 and k (1 distinct token in the state at each of those
  positions, 37 of 37). The add-in must record `nativeObject.entityToken` for a body that has an assembly context.
- Body names are unique per component. At the marker position after each of the 236 items, and at each of the 96 picked
  positions, the number of component and name pairs that occur more than once is 0.
- Phase A took 16 s and phase B 8 s for the whole timeline.

Verdict for bodies: stable. 163 of 164 cases match, 0 changed, 1 unknown. The condition is that the add-in records the
token of the native body.

Consequence for the bundle: the converter can map a Fusion body to a SolidCraft body by the token of the native body.
The add-in records, in each `results/<index>.json`, the token and the name of every body that the feature reports, and,
for each pick, the token of the native owner body. For the derived body and for any body that no feature reports, the
converter falls back to the component and the name, which are unique per component at every position of this design.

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

- Fusion private memory, sampled before and after a full `rollback_cost.py` run: 4.11 GB before and 4.26 GB after in
  one run, 4.38 GB and 4.38 GB in another. At the start of `design_facts.py` it was 4.13 GB. The research report gives
  4.03 GB.
- The peak private memory of the Fusion process since Fusion started is 6.48 GB (`PeakPagefileUsage`). It was the same
  before and after every run, so the runs of this spike did not raise it. It is a ceiling, not a measurement of the add-in.

## Document state

- `design.isModified` was `False` before the first marker move and `True` after it. It stays `True` after the
  marker goes back to the end. The spike did not save the design.
  The add-in must tell the user to close the design without saving (spec, "Selections").
- The marker position was 236 (the end) at the start and at the end of every run.
- Extrude42 (index 187) is unhealthy. The scripts read its picks at index 187 without a change to it.
