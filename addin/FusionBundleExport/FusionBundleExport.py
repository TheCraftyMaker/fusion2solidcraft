"""Entry point of the Export Fusion bundle add-in."""
# pylint: disable=invalid-name
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fusion_bundle_export import ui  # noqa: E402  pylint: disable=wrong-import-position


def run(context):
    ui.start()


def stop(context):
    ui.stop()
