"""Parameters: user parameters become SolidCraft user parameters, model parameters become feature field expressions."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple

from .units import _IDENT, _after_digit, identifiers, is_formula, is_number, unit_for_parameter, with_unit

CMD_ADD_PARAMETER = "parameters.add"

_BAD_CHARS = re.compile(r"[^\w]")


class ParamMap:
    """Fusion parameters seen from SolidCraft.

    A user parameter keeps its name (changed only when SolidCraft cannot use it). A model parameter is not written to
    SolidCraft: `expr_for` gives its expression, with the names of the parameters that it uses.
    """

    def __init__(self, parameters: List[dict]):
        self._user: List[dict] = [p for p in parameters if p["kind"] == "user"]
        self._model: Dict[str, dict] = {p["name"]: p for p in parameters if p["kind"] != "user"}
        self._owned: Dict[Tuple[int, str], dict] = {
            (p["owner"], p["role"]): p
            for p in parameters
            if p["kind"] != "user" and p.get("owner") is not None and p.get("role")
        }
        self._names: Dict[str, str] = {}
        # Names that SolidCraft accepts keep their spelling, so a renamed one cannot take their place.
        taken: Set[str] = {p["name"] for p in self._user if not _BAD_CHARS.search(p["name"]) and not p["name"][:1].isdigit()}
        for p in self._user:
            if p["name"] in taken:
                self._names[p["name"]] = p["name"]
                continue
            name = _BAD_CHARS.sub("_", p["name"])
            if not name or name[0].isdigit():
                name = "_" + name
            base, n = name, 2
            while name in taken:
                name, n = f"{base}_{n}", n + 1
            taken.add(name)
            self._names[p["name"]] = name

    def sc_name(self, fusion_name: str) -> str:
        return self._names.get(fusion_name, fusion_name)

    def user_parameters(self) -> List[dict]:
        """The user parameters, each after the user parameters that its expression uses."""
        ordered: List[dict] = []
        done: Set[str] = set()
        by_name = {p["name"]: p for p in self._user}

        def visit(p: dict, path: Set[str]) -> None:
            if p["name"] in done or p["name"] in path:
                return
            for ident in identifiers(p["expression"]):
                if ident in by_name:
                    visit(by_name[ident], path | {p["name"]})
            done.add(p["name"])
            ordered.append(p)

        for p in self._user:
            visit(p, set())
        return ordered

    def convert(self, expr: str, unit: str = "") -> str:
        """An expression for a SolidCraft field: names renamed, model parameters replaced by their expressions."""
        return self._convert(expr, unit, frozenset())

    def expr_for(self, owner_index: int, role: str) -> Optional[str]:
        p = self._owned.get((owner_index, role))
        if p is None:
            return None
        return self._convert(p["expression"], unit_for_parameter(p.get("unit")), frozenset({p["name"]}))

    def _convert(self, expr: str, unit: str, seen: frozenset) -> str:
        text = expr.strip()
        if is_formula(text):
            return with_unit(text, unit)

        def swap(m: "re.Match[str]") -> str:
            name = m.group(0)
            if _after_digit(text, m.start()):
                return name
            if name in self._names:
                return self._names[name]
            model = self._model.get(name)
            if model is not None and name not in seen:
                inner = self._convert(model["expression"], unit_for_parameter(model.get("unit")), seen | {name})
                return f"({inner})"
            return name

        return _IDENT.sub(swap, text)


def write_parameters(bundle, session) -> ParamMap:
    """Write the user parameters, in dependency order, in one batch. Returns the map for the features."""
    pmap = ParamMap(bundle.parameters())
    steps = [
        {
            "command": CMD_ADD_PARAMETER,
            "params": {
                "name": pmap.sc_name(p["name"]),
                "expression": pmap.convert(p["expression"], unit_for_parameter(p.get("unit")))
                if is_formula(p["expression"]) and not is_number(p["expression"])
                else pmap.convert(p["expression"]),
                "unit": unit_for_parameter(p.get("unit")),
            },
        }
        for p in pmap.user_parameters()
    ]
    if steps:
        session.batch(steps)
    return pmap
