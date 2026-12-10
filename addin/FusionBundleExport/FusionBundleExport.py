"""Entry point of the Export Fusion bundle add-in."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fusion_bundle_export import ui  # noqa: E402


def run(context):
    ui.start()


def stop(context):
    ui.stop()
