import os
import shutil

import pytest


def pytest_configure(config):
    config.addinivalue_line("markers", "fusion: needs Fusion (set F2S_FUSION=1)")
    config.addinivalue_line("markers", "solidcraft: needs the solidcraft-cli tool")


@pytest.fixture
def solidcraft_cli():
    path = shutil.which("solidcraft-cli")
    if path is None:
        pytest.skip("solidcraft-cli not found on PATH")
    return path


@pytest.fixture
def fusion_available():
    if os.environ.get("F2S_FUSION") != "1":
        pytest.skip("set F2S_FUSION=1 to run tests that need Fusion")
    return True
