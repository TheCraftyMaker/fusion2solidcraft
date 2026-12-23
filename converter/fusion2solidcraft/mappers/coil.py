"""Coil: it falls back. The Fusion API does not give the section, the section position or the turn direction of a coil."""

from __future__ import annotations

from typing import List

from ..context import FeatureContext, NotMapped


def map_coil(ctx: FeatureContext) -> List[dict]:
    raise NotMapped(f"Fusion does not give the section or the turn direction of the coil {ctx.feature['name']}",
                    "solid.coil")


def register(mappers: dict) -> None:
    mappers["Coil"] = map_coil
