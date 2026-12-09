"""A SolidCraft session: one `solidcraft-cli mcp` server that builds the whole design."""

import os
import shutil
import tempfile

from .mcp_client import McpClient, McpError

# SolidCraft 0.58 command ids, found with find_commands.
CMD_CHECKPOINT = "edit.checkpoint"
CMD_RESTORE = "edit.restore_checkpoint"
CMD_IMPORT_STEP = "file.insert_step"
CMD_REMOVE_BODY = "solid.remove"
CMD_RENAME = "body.rename"
CMD_SAVE = "file.save"

CONNECT_ENV = "SOLIDCRAFT_CONNECT"
TOKEN_ENV = "SOLIDCRAFT_TOKEN"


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
        reply = self._command(CMD_CHECKPOINT, {})
        self._checkpoints[name] = reply["checkpoint"]

    def restore(self, name):
        checkpoint = self._checkpoints[name]
        self._command(CMD_RESTORE, {"checkpoint": checkpoint})
        # The server uses up the restored checkpoint and every later one.
        self._checkpoints = {k: v for k, v in self._checkpoints.items() if v < checkpoint}

    def measure(self):
        return self._client.call("measure", {}, self._timeout_s)

    def topology(self, body):
        return self._client.call("body_topology", {"body": body}, self._timeout_s)

    def import_step(self, data, names):
        """Import STEP bytes as bodies and rename them, in order, to `names`. Returns the final names."""
        self._import_count += 1
        path = os.path.join(self._workdir, f"import{self._import_count}.step")
        with open(path, "wb") as handle:
            handle.write(data)
        created = self._command(CMD_IMPORT_STEP, {"path": path, "flatten": True}).get("created_bodies", [])
        if len(created) != len(names):
            raise ValueError(f"the STEP data holds {len(created)} bodies but {len(names)} names were given")
        renames = [
            {"command": CMD_RENAME, "params": {"body": old, "name": new}} for old, new in zip(created, names) if old != new
        ]
        if renames:
            self.batch(renames)
        return list(names)

    def remove_bodies(self, names):
        self.batch([{"command": CMD_REMOVE_BODY, "params": {"bodies": list(names)}}])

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
        return self._client.call("call_command", {"id": command_id, "params": params}, self._timeout_s)


def open_session(connect=False, cli="solidcraft-cli", allow_paths=()):
    """Start a SolidCraft MCP server and return a session.

    connect=True drives the running app at the address in SOLIDCRAFT_CONNECT (host:port, and SOLIDCRAFT_TOKEN if the app
    needs one). Otherwise a headless server runs. The server may read and write only the session's temp folder and
    `allow_paths`.
    """
    workdir = tempfile.mkdtemp(prefix="f2s-")
    argv = [cli, "mcp", "--structured"]
    if connect:
        address = os.environ.get(CONNECT_ENV)
        if not address:
            shutil.rmtree(workdir, ignore_errors=True)
            raise McpError(f"set {CONNECT_ENV} to the app's host:port to use connect=True")
        argv += ["--connect", address]
        if os.environ.get(TOKEN_ENV):
            argv += ["--token", os.environ[TOKEN_ENV]]
    else:
        argv.append("--headless")
    for folder in (workdir, *allow_paths):
        argv += ["--allow-path", os.path.abspath(folder)]
    client = McpClient(argv)
    try:
        client.start()
    except Exception:
        client.close()
        shutil.rmtree(workdir, ignore_errors=True)
        raise
    return SolidCraftSession(client, workdir)
