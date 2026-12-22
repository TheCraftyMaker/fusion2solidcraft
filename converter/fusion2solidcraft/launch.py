"""Start a SolidCraft MCP server: the version check of the CLI, the launch arguments and the session around the server."""

import os
import re
import shutil
import subprocess
import tempfile

from .mcp_client import McpClient, McpError
from .session import SolidCraftSession

MIN_VERSION = (0, 60, 1)

CONNECT_ENV = "SOLIDCRAFT_CONNECT"
TOKEN_ENV = "SOLIDCRAFT_TOKEN"


def check_version(text):
    """Raise McpError unless `solidcraft-cli --version` output names a version of at least MIN_VERSION."""
    found = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if found is None or tuple(int(n) for n in found.groups()) < MIN_VERSION:
        needed = ".".join(str(n) for n in MIN_VERSION)
        raise McpError(f"SolidCraft {needed} or later is required, but the CLI says {text.strip()!r}")


def cli_version(cli):
    """The text that `<cli> --version` prints. Raises McpError when the CLI cannot run or exits with an error."""
    try:
        done = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as err:
        raise McpError(f"{cli} --version failed: {err}") from err
    if done.returncode != 0:
        raise McpError(f"{cli} --version exited with code {done.returncode}: {(done.stdout + done.stderr).strip()}")
    return done.stdout + done.stderr


def open_session(connect=False, cli="solidcraft-cli", allow_paths=()):
    """Start a SolidCraft MCP server and return a session.

    connect=True drives the running app at the address in SOLIDCRAFT_CONNECT (host:port, and SOLIDCRAFT_TOKEN if the app
    needs one). Otherwise a headless server runs. The server may read and write only the session's temp folder and
    `allow_paths`.
    """
    check_version(cli_version(cli))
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
