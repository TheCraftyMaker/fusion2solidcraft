"""A SolidCraft session: the commands that one `solidcraft-cli mcp` server takes while it builds the whole design."""

import logging
import os
import shutil

from .mcp_client import McpError, McpServerExited, McpTimeout
from .step_tolerance import at_fine_tolerance, only_short_edges, sound

# SolidCraft command ids, found with find_commands.
CMD_CHECKPOINT = "edit.checkpoint"
CMD_RESTORE = "edit.restore_checkpoint"
CMD_FACE_KERNEL_INFO = "inspect.face_kernel_info"
CMD_IMPORT_STEP = "file.insert_step"
CMD_REMOVE_BODY = "solid.remove"
CMD_RENAME = "body.rename"
CMD_SAVE = "file.save"
CMD_MEASURE = "inspect.measure"
CMD_COMPARE = "inspect.compare"
CMD_DISTANCE = "inspect.distance_to_body"
CMD_SKETCH_INSPECT = "sketch.inspect"
CMD_ACTIVATE = "component.activate"
CMD_COMPONENTS = "component.list"
CMD_VISIBILITY = "browser.visibility"

CMD_MOVE_FEATURES = "component.move_features"
CMD_DELETE_COMPONENT = "component.delete"
CMD_RENAME_FEATURE = "timeline.rename"

MAX_NAME_TRIES = 50

log = logging.getLogger(__name__)


class ImportRefused(Exception):
    """SolidCraft refused a STEP import. The design is back in its state before the import."""


class StepFailed(Exception):
    """A step of a batch failed. `step` is the zero-based index of that step in the batch."""

    def __init__(self, step, message):
        super().__init__(f"step {step}: {message}")
        self.step = step
        self.message = message


class SolidCraftSession:
    def __init__(self, client, workdir, timeout_s=300):
        self._client = client
        self._workdir = workdir
        self._timeout_s = timeout_s
        self._checkpoints = {}
        self._import_count = 0
        self._last_checkpoint_id = None

    def batch(self, steps):
        try:
            reply = self._client.call("batch", {"commands": steps, "verbose": False}, self._timeout_s)
        except McpError as err:
            failed = err.payload.get("failed") if isinstance(err.payload, dict) else None
            if failed is not None:
                raise StepFailed(failed.get("index", -1), failed.get("error", str(err))) from err
            raise
        return reply.get("results", [])

    def checkpoint(self, name):
        self._command(CMD_CHECKPOINT, {})
        self._checkpoints[name] = self._last_checkpoint_id

    def restore(self, name):
        checkpoint = self._checkpoints[name]
        self._command(CMD_RESTORE, {"checkpoint": checkpoint})
        # The server uses up the restored checkpoint and every later one.
        self._checkpoints = {k: v for k, v in self._checkpoints.items() if v < checkpoint}

    def forget(self, name):
        """Drop a checkpoint without going back to it."""
        checkpoint = self._checkpoints.pop(name)
        self._command(CMD_RESTORE, {"checkpoint": checkpoint, "forget": True})

    def measure(self, bodies=None):
        """Measure every body, or only the named ones."""
        if bodies is None:
            return self._client.call("measure", {}, self._timeout_s)
        return self._command(CMD_MEASURE, {"bodies": list(bodies)})

    def compare(self, a, b, tolerance_mm):
        """The raw reply of inspect.compare for the bodies `a` and `b`: the surface deviation both ways."""
        return self._command(CMD_COMPARE, {"a": a, "b": b, "tolerance": tolerance_mm})

    def distances(self, body, points):
        """The distance in mm of each world point (mm) to the body: negative inside the material."""
        reply = self._command(CMD_DISTANCE, {"body": body, "points": points})
        return [r["distance_mm"] for r in reply["results"]]

    def topology(self, body):
        return self._client.call("body_topology", {"body": body}, self._timeout_s)

    def face_kernel_info(self, body, face):
        """inspect.face_kernel_info (SolidCraft 0.63): the kernel's kind, edge counts and curve types of a face."""
        return self._command(CMD_FACE_KERNEL_INFO, {"body": body, "face": face})

    def sketch_profiles(self, sketch):
        """The regions of a sketch: index, area_mm2 and centroid_sketch (mm, sketch space) of each."""
        return self._command(CMD_SKETCH_INSPECT, {"sketch": sketch}).get("profiles", [])

    def sketch_inspect(self, sketch):
        """The raw reply of sketch.inspect: the curves, points and profiles of a sketch, with the link of each text curve."""
        return self._command(CMD_SKETCH_INSPECT, {"sketch": sketch})

    def component_names(self):
        """The names of the components of the design, without the root."""
        listed = self._command(CMD_COMPONENTS, {"compact": True}).get("components", [])
        return [c["name"] for c in listed if c.get("id") != 0]

    def activate(self, component=0):
        """Make a component the active one, by name. 0 is the root. New bodies, sketches and imports go into it."""
        self._command(CMD_ACTIVATE, {"component": component})

    def import_step(self, data, names, component=0, feature_name=None, body_index=None, pick=None):
        """Import STEP bytes as bodies into a component (the root by default) and rename them, in order, to `names`.
        Returns the final names. SolidCraft puts an import in a new component of the active component, named after the
        file, so the component is activated first. The import feature then moves into `component` itself, and the new
        component is deleted: the bodies belong to `component`, as they do in Fusion, with no `importN` component.
        The import feature takes `feature_name` (the Fusion timeline item), or `<name> (2)`, `<name> (3)` and so on when a
        feature, a sketch or a component has that name. SolidCraft allows repeated names, so the converter avoids them.
        A refused rename keeps the name that SolidCraft gave. With `body_index` only that STEP body (zero-based, in the
        reader's order) is imported, and `names` holds one name.

        `pick(created, warnings)` sees the imported bodies before they are renamed, with the warnings of the STEP reader.
        It returns None to name them in order, or one name for each body in `created`, where None removes that body. The
        returned list then has None for a removed body. An exception from `pick` undoes the import.

        On any failure the design goes back to its state before the call.
        """
        taken = sorted(set(names) & set(self.body_names()))
        if taken or len(set(names)) != len(names):
            raise ValueError(f"body names already in use or repeated: {taken or list(names)}")
        self._command(CMD_CHECKPOINT, {})
        guard = self._last_checkpoint_id
        try:
            reply = self._insert_sound(data, component, body_index)
            created = reply.get("created_bodies", [])
            chosen = pick(created, reply.get("warnings") or []) if pick else None
            if chosen is None:
                if len(created) != len(names):
                    raise ValueError(f"the STEP data holds {len(created)} bodies but {len(names)} names were given")
                chosen = names
            self._move_import(reply, component)
            if feature_name and reply.get("feature") is not None:
                self._name_feature(reply["feature"], feature_name)
            # Two phases through unique temporary names, so a swap such as [A, B] -> [B, A] cannot collide.
            temps = [f"__f2s_tmp_{self._import_count}_{i}" for i in range(len(created))]
            self.batch([{"command": CMD_RENAME, "params": {"body": o, "name": t}} for o, t in zip(created, temps)])
            unwanted = [t for t, name in zip(temps, chosen) if name is None]
            if unwanted:
                self.remove_bodies(unwanted)
            kept = [(t, name) for t, name in zip(temps, chosen) if name is not None]
            final = self._rename_to_free_names([t for t, _ in kept], [name for _, name in kept])
            present = self.body_names()
            missing = [n for n in final if n not in present]
            if missing:
                raise ValueError(f"the imported bodies could not take the names {missing}")
        except (McpServerExited, McpTimeout):
            # The server cannot restore after it stopped or hung, and a second wait gains nothing.
            raise
        except Exception as err:
            self._command(CMD_RESTORE, {"checkpoint": guard})
            if isinstance(err, (StepFailed, McpError)):
                raise ImportRefused(str(err)) from err
            raise
        self._command(CMD_RESTORE, {"checkpoint": guard, "forget": True})
        taken = iter(final)
        return [None if name is None else next(taken) for name in chosen]

    def _rename_to_free_names(self, temps, names):
        """Rename each temporary body to its wanted name. SolidCraft keeps the name of a body that a feature removed
        and refuses a rename to it, and it does not list that name, so a refused name gives way to `<name> (2)`,
        `<name> (3)` and so on. Every attempt runs between two checkpoints, because a refusal can leave the design
        changed. Returns the names that the bodies took."""
        used = set(self.body_names())
        final = []
        for temp, wanted in zip(temps, names):
            candidate, n, last = wanted, 2, None
            while n <= MAX_NAME_TRIES + 1:  # the wanted name, then the numbered names (2) to (MAX_NAME_TRIES)
                if candidate not in used and candidate not in names[len(final) + 1:]:
                    self._command(CMD_CHECKPOINT, {})
                    attempt = self._last_checkpoint_id
                    try:
                        self.batch([{"command": CMD_RENAME, "params": {"body": temp, "name": candidate}}])
                    except (McpServerExited, McpTimeout):
                        raise
                    except (StepFailed, McpError) as err:
                        last = err
                        self._command(CMD_RESTORE, {"checkpoint": attempt})
                    else:
                        self._command(CMD_RESTORE, {"checkpoint": attempt, "forget": True})
                        break
                candidate, n = f"{wanted} ({n})", n + 1
            else:
                raise last or ValueError(f"no free name for {wanted!r} after {MAX_NAME_TRIES} tries")
            used.add(candidate)
            final.append(candidate)
        return final

    def insert_step(self, data, component=0):
        """Import STEP bytes as bodies into a component and return the names that SolidCraft gives them. Nothing is
        renamed: body.rename also renames a removed body of the same name in the features that use it. The bodies stay
        in the import's own component."""
        return self._insert(data, component).get("created_bodies", [])

    def _insert_sound(self, data, component, body_index):
        """Like _insert, but a body that is faulty only because its edges are shorter than the tolerance of the file is
        read again at a finer tolerance. The import stays as the file states it when that gives no sound bodies."""
        self._command(CMD_CHECKPOINT, {})
        before = self._last_checkpoint_id
        reply = self._insert(data, component, body_index)
        finer = at_fine_tolerance(data) if only_short_edges(reply.get("warnings") or []) else None
        if finer is None:
            self._command(CMD_RESTORE, {"checkpoint": before, "forget": True})
            return reply
        self._command(CMD_RESTORE, {"checkpoint": before})
        self._command(CMD_CHECKPOINT, {})
        before = self._last_checkpoint_id
        try:
            second = self._insert(finer, component, body_index)
        except (McpServerExited, McpTimeout):
            raise
        except McpError as err:
            log.info("the import at a finer tolerance was refused: %s", err)
        else:
            same_count = len(second.get("created_bodies", [])) == len(reply.get("created_bodies", []))
            if same_count and sound(second.get("warnings") or []):
                self._command(CMD_RESTORE, {"checkpoint": before, "forget": True})
                return second
        self._command(CMD_RESTORE, {"checkpoint": before})
        return self._insert(data, component, body_index)

    def _insert(self, data, component, body_index=None):
        """Run file.insert_step on STEP bytes in a component. The reply names the import's feature and component.
        The copy is independent (no source link), because the temporary file goes away with the session."""
        self._import_count += 1
        path = os.path.join(self._workdir, f"import{self._import_count}.step")
        with open(path, "wb") as handle:
            handle.write(data)
        self.activate(component)
        params = {"path": path, "flatten": True, "link": False}
        if body_index is not None:
            params["body_index"] = body_index
        return self._command(CMD_IMPORT_STEP, params)

    def _name_feature(self, feature, wanted):
        """Rename a feature to `wanted`, or to the first free `wanted (n)`. Done after the move, because the name of the
        import feature is also the name of the import component, and a repeated component name is ambiguous."""
        try:
            timeline = self._client.call("inspect_design", {"measure": False, "sketches": False}, self._timeout_s)
            used = {t.get("name") for t in timeline.get("timeline", []) if t.get("id") != feature}
            used |= set(self.component_names())
            name, n = wanted, 2
            while name in used:
                name, n = f"{wanted} ({n})", n + 1
            self._command(CMD_RENAME_FEATURE, {"feature": feature, "name": name})
        except (McpServerExited, McpTimeout):
            raise
        except McpError as err:
            log.warning("the import feature keeps its SolidCraft name, not %r: %s", wanted, err)

    def _move_import(self, reply, component):
        """Move the import feature, with its bodies, from the import's own component into `component` and delete the
        empty import component. The geometry stays where it is in the world. SolidCraft refuses the move for a component
        that has more than one placement and changes nothing then, so the import stays in its own component. A failed
        move or delete never costs the import itself."""
        feature, own = reply.get("feature"), reply.get("component")
        if feature is None or own is None:
            return
        try:
            self._command(CMD_MOVE_FEATURES, {"features": [feature], "component": component})
            self._command(CMD_DELETE_COMPONENT, {"component": own})
        except (McpServerExited, McpTimeout):
            raise
        except McpError as err:
            log.warning("the import stays in its own component %r: %s", reply.get("component_name"), err)

    def remove_bodies(self, names):
        self.batch([{"command": CMD_REMOVE_BODY, "params": {"bodies": list(names)}}])

    def hide_bodies(self, names):
        """Hide bodies in the design, as the light bulb does in Fusion. Returns the names that are hidden."""
        reply = self.batch([{"command": CMD_VISIBILITY, "params": {"visible": False, "items": list(names)}}])
        hidden = (reply[0] if reply and isinstance(reply[0], dict) else {}).get("visibility", {})
        return list(hidden.get("hidden_bodies", []))

    def body_names(self):
        reply = self._client.call(
            "inspect_design", {"measure": False, "sketches": False, "bodies": "names"}, self._timeout_s
        )
        return list(reply.get("bodies", []))

    def save(self, path):
        self._command(CMD_SAVE, {"path": os.path.abspath(path), "overwrite": True})

    def close(self):
        self._client.close()
        shutil.rmtree(self._workdir, ignore_errors=True)

    def _command(self, command_id, params):
        reply = self._client.call("call_command", {"id": command_id, "params": params}, self._timeout_s)
        if command_id == CMD_CHECKPOINT:
            self._last_checkpoint_id = reply["checkpoint"]
        return reply
