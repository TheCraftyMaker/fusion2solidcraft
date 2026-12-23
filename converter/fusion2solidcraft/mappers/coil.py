"""Coil: it falls back. The add-in records its faces, and the sizes of a coil are in its model parameters."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped


def map_coil(ctx: FeatureContext) -> List[dict]:
    raise NotMapped(f"the coil {ctx.feature['name']} is not converted", "solid.coil")


def register(mappers: dict) -> None:
    mappers["Coil"] = map_coil
