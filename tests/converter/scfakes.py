"""Fakes for the converter tests: an in-memory SolidCraft session and a bundle builder."""

import copy

import pytest

from fusion2solidcraft.mcp_client import McpError, McpServerExited
from fusion2solidcraft.launch import open_session
from fusion2solidcraft.session import StepFailed
from fusion_bundle_export.zipwriter import BundleWriter

FIELDS = {
    "root_design_id": "d1",
    "fusion_version": "2707.1.23",
    "addin_version": "0.1.0",
    "exported_at": "2026-12-09T10:00:00Z",
    "design": {"name": "Body", "lineage_urn": None, "version": 1},
}
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def box_mm(x0, y0, z0, x1, y1, z1, faces=6, edges=12):
    """A body as `measure` reports it, in mm."""
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    return {
        "volume_mm3": dx * dy * dz,
        "area_mm2": 2 * (dx * dy + dy * dz + dx * dz),
        "faces": faces,
        "edges": edges,
        "bbox": {"min": [x0, y0, z0], "max": [x1, y1, z1]},
    }


def box_cm(token, name, x0, y0, z0, x1, y1, z1, component="Body"):
    """A result body as the bundle records it, in cm (input in mm)."""
    m = box_mm(x0, y0, z0, x1, y1, z1)
    return {
        "token": token,
        "name": name,
        "component": component,
        "faces": 6,
        "edges": 12,
        "volume_cm3": m["volume_mm3"] / 1000.0,
        "area_cm2": m["area_mm2"] / 100.0,
        "bbox_cm": [v / 10.0 for v in [x0, y0, z0, x1, y1, z1]],
    }


def box_topology(name, x0, y0, z0, x1, y1, z1):
    """A body_topology reply for an axis-aligned box: 6 planar faces and 12 edges."""
    faces = []
    lo, hi = [x0, y0, z0], [x1, y1, z1]
    for axis in range(3):
        for side, value in ((-1, lo[axis]), (1, hi[axis])):
            centroid = [(a + b) / 2 for a, b in zip(lo, hi)]
            centroid[axis] = value
            normal = [0.0, 0.0, 0.0]
            normal[axis] = float(side)
            sizes = [b - a for a, b in zip(lo, hi)]
            area = sizes[(axis + 1) % 3] * sizes[(axis + 2) % 3]
            faces.append({"index": len(faces), "name": "F%d" % len(faces), "area": area, "centroid": centroid,
                          "point": centroid, "plane_normal": normal, "surface_type": "plane"})
    edges = []
    corners = [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    for a in corners:
        for b in corners:
            diff = [i for i in range(3) if a[i] != b[i]]
            if len(diff) == 1 and a < b:
                mid = [(p + q) / 2 for p, q in zip(a, b)]
                edges.append({"index": len(edges), "name": "Fa|Fb", "start": a, "end": b, "mid": mid,
                              "length": abs(b[diff[0]] - a[diff[0]])})
    return {"body": name, "faces": faces, "edges": edges}


class FakeSession:
    """Records every call. `effects[command](session, params)` changes `bodies` for a batch step."""

    def __init__(self, bodies=None, topology=None):
        self.bodies = copy.deepcopy(bodies or {})
        self.topo = dict(topology or {})
        self.log = []
        self.effects = {}
        self.fail = {}
        self.exit_on_batch = None
        self.step_bodies = {}
        self.dof = 0
        self.profiles = {}
        self.restore_error = None
        self.import_error = None
        self.components = []
        self.hidden = []
        self.hide_error = None
        self.deviations = {}
        self.import_names = None
        self.held_names = set()
        self._snapshots = {}
        self._batches = 0

    def batch(self, steps):
        self._batches += 1
        if self.exit_on_batch is not None and self._batches >= self.exit_on_batch:
            raise McpServerExited("the MCP server exited")
        self.log.append(("batch", copy.deepcopy(steps)))
        for i, step in enumerate(steps):
            check = self.fail.get(step["command"])
            outcome = check(step["params"]) if check is not None else None
            if isinstance(outcome, Exception):
                raise outcome
            if outcome:
                raise StepFailed(i, "refused by the fake")
        before = copy.deepcopy(self.bodies)
        self._note_sketch_lines(steps)
        results = []
        try:
            for step in steps:
                effect = self.effects.get(step["command"])
                result = effect(self, step["params"]) if effect else None
                if step["command"] == "sketch.solve":
                    result = {"dof": self.dof, "status": "solved"}
                results.append(result or {})
        except Exception:
            self.bodies = before
            raise
        return results

    def _note_sketch_lines(self, steps):
        """A fake sketch has one profile: the box around its lines, in sketch mm."""
        name = None
        for step in steps:
            if step["command"] == "sketch.create":
                name = step["params"]["name"]
            elif step["command"] == "sketch.line" and name is not None and name not in self.profiles:
                self.profiles.setdefault("_pts_" + name, []).extend(step["params"]["points"])
        pts = self.profiles.pop("_pts_" + name, None) if name else None
        if pts:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            self.profiles[name] = [{"index": 0, "area_mm2": (max(xs) - min(xs)) * (max(ys) - min(ys)),
                                    "centroid_sketch": [(max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2]}]

    def sketch_profiles(self, sketch):
        self.log.append(("sketch_profiles", sketch))
        return self.profiles.get(sketch, [])

    def checkpoint(self, name):
        self.log.append(("checkpoint", name))
        self._snapshots[name] = copy.deepcopy(self.bodies)

    def restore(self, name):
        self.log.append(("restore", name))
        if self.restore_error is not None:
            raise self.restore_error
        self.bodies = copy.deepcopy(self._snapshots.pop(name))

    def forget(self, name):
        self.log.append(("forget", name))
        del self._snapshots[name]

    def measure(self, bodies=None):
        self.log.append(("measure", None if bodies is None else list(bodies)))
        names = list(self.bodies) if bodies is None else [n for n in bodies if n in self.bodies]
        return {"bodies": [dict(self.bodies[n], name=n) for n in names], "body_count": len(names)}

    def topology(self, body):
        self.log.append(("topology", body))
        if body in self.topo:
            return self.topo[body]
        return {"body": body, "faces": [], "edges": [{"index": i, "name": "a|b", "start": [0, 0, 0], "end": [0, 0, 1],
                                                      "mid": [0, 0, 0.5], "length": 1.0}
                                                     for i in range(self.bodies.get(body, {}).get("edges", 0))]}

    def compare(self, a, b, tolerance_mm):
        """inspect.compare in the fake: bodies with the same `shape` agree, and a pair of two shapes deviates by
        `deviations[(shape of a, shape of b)]` (5 mm by default). `fail["inspect.compare"]` and
        `effects["inspect.compare"]` take the place of the answer."""
        self.log.append(("compare", a, b, tolerance_mm))
        params = {"a": a, "b": b, "tolerance": tolerance_mm}
        failure = self.fail.get("inspect.compare")
        outcome = failure(params) if failure is not None else None
        if isinstance(outcome, Exception):
            raise outcome
        if outcome:
            raise McpError("refused by the fake")
        effect = self.effects.get("inspect.compare")
        if effect is not None:
            return effect(self, params)
        shapes = (self.bodies[a].get("shape"), self.bodies[b].get("shape"))
        gap = 0.0 if shapes[0] == shapes[1] else self.deviations.get(shapes, 5.0)
        return {"deviation": {"max_mm": gap}, "identical": gap <= tolerance_mm}

    def component_names(self):
        return list(self.components)

    def activate(self, component):
        self.log.append(("activate", component))

    def import_step(self, data, names, component=0):
        self.log.append(("import_step", data, list(names)) + (() if component == 0 else (component,)))
        if self.import_error is not None:
            raise self.import_error
        made = self.step_bodies[data]
        if len(made) != len(names):
            raise ValueError("the STEP data holds %d bodies but %d names were given" % (len(made), len(names)))
        if set(names) & set(self.bodies):
            raise ValueError("body names already in use")
        final = []
        for name, body in zip(names, made):
            wanted, n = name, 2
            while name in self.held_names:
                name, n = f"{wanted} ({n})", n + 1
            self.bodies[name] = copy.deepcopy(body)
            final.append(name)
        return final

    def insert_step(self, data, component=0):
        """The bodies take the names step:<n>, as SolidCraft gives its own names to imported bodies."""
        self.log.append(("insert_step", data) + (() if component == 0 else (component,)))
        if self.import_error is not None:
            raise self.import_error
        names = []
        for n, body in enumerate(self.step_bodies[data]):
            name = self.import_names[n] if self.import_names else "step:%d" % len(self.bodies)
            self.bodies[name] = copy.deepcopy(body)
            names.append(name)
        return names

    def remove_bodies(self, names):
        self.log.append(("remove_bodies", list(names)))
        for n in names:
            del self.bodies[n]

    def body_names(self):
        return list(self.bodies)

    def hide_bodies(self, names):
        self.log.append(("hide_bodies", list(names)))
        if self.hide_error is not None:
            raise self.hide_error
        self.hidden.extend(names)

    def save(self, path):
        self.log.append(("save", path))
        with open(path, "wb") as handle:
            handle.write(b"SC")

    def close(self):
        self.log.append(("close",))

    def calls(self, kind):
        return [c for c in self.log if c[0] == kind]


def timeline_item(index, name, type_, health="ok", suppressed=False):
    return {"index": index, "name": name, "type": type_, "health": health, "health_message": "",
            "suppressed": suppressed, "group": None}


def rect_sketch(index, name="Sketch1", w=2.0, h=1.0):
    """A sketch of one w x h cm rectangle on the XY plane."""
    pts = [[0, 0, 0], [w, 0, 0], [w, h, 0], [0, h, 0]]
    curves = [{"id": "l%d" % i, "type": "SketchLine", "construction": False, "reference": False,
               "geometry": {"start": pts[i], "end": pts[(i + 1) % 4]}, "projected_from": None} for i in range(4)]
    return {"index": index, "name": name, "plane": {"type": "ConstructionPlane", "name": "XY"}, "transform": IDENTITY,
            "curves": curves, "points": [], "constraints": [], "dimensions": []}


def extrude_feature(index, name, operation="NewBody", extent="OneSide", one=("5 mm", 0.5), two=None, sketch=0,
                    point=(1.0, 0.5, 0.0), area=2.0, picks=(), **extra):
    """An Extrude record as the add-in writes it (schema/feature.schema.json). The default profile is the whole
    rect_sketch(0): its area centroid in world cm and its area in cm2."""
    props = {
        "operation": operation,
        "extent_type": extent,
        "has_two_extents": two is not None,
        "extent_one": {"type": "DistanceExtentDefinition", "distance": {"expression": one[0], "value": one[1]}},
        "extent_two": None,
        "taper_angle_one": {"expression": "0 deg", "value": 0.0},
        "taper_angle_two": None,
        "start_extent": {"type": "ProfilePlaneStartDefinition"},
        "is_solid": True,
        "is_thin_extrude": False,
    }
    if two is not None:
        props["extent_two"] = {"type": "DistanceExtentDefinition", "distance": {"expression": two[0], "value": two[1]}}
        props["taper_angle_two"] = {"expression": "0 deg", "value": 0.0}
    props.update(extra)
    profile = {"kind": "profile", "sketch_index": sketch, "point_cm": list(point), "area_cm2": area, "role": "profile"}
    return {"index": index, "name": name, "type": "Extrude", "properties": props, "picks": [profile] + list(picks)}


@pytest.fixture
def make_bundle(tmp_path):
    """Write a bundle and return its path. Arguments are dicts keyed by timeline index."""
    count = [0]

    def make(timeline, features=None, sketches=None, results=None, steps=None, parameters=None,
             export=b"STEP-ALL", complete=True, components=None):
        count[0] += 1
        path = tmp_path / ("b%d.fusion-bundle" % count[0])
        writer = BundleWriter(str(path))
        writer.add_json("designs/d1/timeline.json", {"items": timeline})
        for i, f in (features or {}).items():
            writer.add_json("designs/d1/features/%d.json" % i, f)
        for i, s in (sketches or {}).items():
            writer.add_json("designs/d1/sketches/%d.json" % i, s)
        for i, r in (results or {}).items():
            writer.add_json("designs/d1/results/%d.json" % i, {"index": i, "bodies": r})
        for i, data in (steps or {}).items():
            writer.add_bytes("designs/d1/results/%d.step" % i, data)
        writer.add_json("designs/d1/parameters.json", {"parameters": parameters or []})
        writer.add_json("designs/d1/components.json",
                        {"components": components or [{"id": "c1", "name": "Body"}], "occurrences": []})
        writer.add_bytes("export.step", export)
        return writer.finish(complete, FIELDS)

    return make


def live_step(cli, folder, boxes):
    """STEP bytes of the joined boxes ([length, width, height, corner] in mm), written by SolidCraft itself."""
    session = open_session(cli=cli, allow_paths=[str(folder)])
    try:
        steps = []
        for i, (length, width, height, corner) in enumerate(boxes):
            params = {"length": length, "width": width, "height": height, "corner": corner, "body_name": "B"}
            if i:
                params.update(operation="join", targets=["B"])
            steps.append({"command": "solid.box", "params": params})
        session.batch(steps)
        path = folder / ("export%d.step" % len(list(folder.glob("export*.step"))))
        session._command("file.export_step", {"path": str(path)})
        return path.read_bytes()
    finally:
        session.close()


HOLED_BOX = [{"command": "solid.box", "params": {"length": 40, "width": 40, "height": 10, "body_name": "Plate"}}]


def holed_box_steps(hole_x):
    """A 40 x 40 x 10 mm plate named Plate with a 6 mm hole through it at (hole_x, 20)."""
    return HOLED_BOX + [
        {"command": "solid.cylinder", "params": {"radius": 3, "height": 10, "base": [hole_x, 20, 0], "body_name": "Pin"}},
        {"command": "solid.combine", "params": {"target": "Plate", "tools": ["Pin"], "operation": "cut"}},
    ]


def holed_box_step(cli, folder, hole_x):
    """STEP bytes of the holed plate, written by SolidCraft itself."""
    session = open_session(cli=cli, allow_paths=[str(folder)])
    try:
        session.batch(holed_box_steps(hole_x))
        path = folder / ("holed%d.step" % len(list(folder.glob("holed*.step"))))
        session._command("file.export_step", {"path": str(path)})
        return path.read_bytes()
    finally:
        session.close()
