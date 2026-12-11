import pytest

from fusion2solidcraft import launch
from fusion2solidcraft.mcp_client import McpError


def test_cli_version_with_a_non_zero_exit_raises(monkeypatch):
    def run(argv, **kwargs):
        return launch.subprocess.CompletedProcess(argv, 3, stdout="solidcraft-cli 0.60.1\n", stderr="licence missing\n")

    monkeypatch.setattr(launch.subprocess, "run", run)
    with pytest.raises(McpError, match="licence missing"):
        launch.cli_version("solidcraft-cli")
