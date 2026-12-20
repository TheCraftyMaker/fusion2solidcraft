"""An in-memory SolidCraft session for the converter tests."""

import copy

from fusion2solidcraft.mcp_client import McpError, McpServerExited
from fusion2solidcraft.session import StepFailed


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
        self.inspected = {}
        self.restore_error = None
        self.import_error = None
        self.components = []
        self.hidden = []
        self.hide_error = None
        self.deviations = {}
        self.import_names = None
        self.feature_names = []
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

    def sketch_inspect(self, sketch):
        self.log.append(("sketch_inspect", sketch))
        return self.inspected.get(sketch, {})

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

    def import_step(self, data, names, component=0, feature_name=None, body_index=None):
        self.feature_names.append(feature_name)
        self.log.append(("import_step", data, list(names)) + (() if component == 0 else (component,))
                        + (() if body_index is None else ({"body_index": body_index},)))
        if self.import_error is not None:
            raise self.import_error
        made = self.step_bodies[data]
        if body_index is not None:
            made = made[body_index:body_index + 1]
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
