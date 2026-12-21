"""The state of one conversion that the timeline items share: the body map, the built sketches and the session."""

from __future__ import annotations

from typing import Dict, List, Optional, Set, Tuple

from .context import BodyMap, FeatureContext, type_key
from .item_component import sketch_components
from .params import ParamMap


class ConversionState:
    """What the items of one conversion share. `sketches`, `sketch_refs` and `sketch_names` hold the sketches built so
    far; `sketch_components` the Fusion component of each sketch when the design has occurrences. `built` maps the
    timeline index of each item that converted to the SolidCraft feature ids of its steps."""

    def __init__(self, bundle, session, params: ParamMap, warnings: Optional[List[str]] = None):
        self.bundle = bundle
        self.warnings = [] if warnings is None else warnings
        self.session = session
        self.params = params
        self.bodies = BodyMap()
        self.sketches: Dict[int, Optional[str]] = {}
        self.sketch_refs: Dict[int, Tuple[int, Dict[str, str]]] = {}
        self.sketch_names: Set[str] = set()
        self.built: Dict[int, List[int]] = {}
        self.suppressed_sketches: List[Tuple[str, int]] = []
        self.bundle_sketch_names = {i.name for i in bundle.timeline if type_key(i.type) == "Sketch"}
        self.has_components = bool(bundle.components()["occurrences"])
        self.sketch_components = sketch_components(bundle) if self.has_components else {}

    def context(self, index: int, feature: dict, suppressed: bool = False) -> FeatureContext:
        return FeatureContext(bundle=self.bundle, index=index, feature=feature, bodies=self.bodies, params=self.params,
                              session=self.session, sketches=self.sketches, sketch_refs=self.sketch_refs, warnings=self.warnings,
                              suppressed=suppressed, built=self.built)
