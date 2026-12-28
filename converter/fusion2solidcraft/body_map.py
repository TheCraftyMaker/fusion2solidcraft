"""The map from Fusion bodies to SolidCraft bodies."""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple


def free_name(taken: set, base: str) -> str:
    """The first of `<base> (1)`, `<base> (2)` and so on that is not in `taken`. The name goes into `taken`."""
    n = 1
    while f"{base} ({n})" in taken:
        n += 1
    taken.add(f"{base} ({n})")
    return f"{base} ({n})"


class BodyMap:
    """Fusion native body tokens to SolidCraft body names.

    Body tokens stay the same over the timeline (docs/spike.md), so a token found in a pick names the body that the
    last feature changing it reported. The component and name of each body are kept for bodies that no feature
    reports, such as a derived body. A Fusion body with more than one lump can be one SolidCraft body for each lump:
    the token names the first, and `sc_names` gives them all.
    """

    def __init__(self) -> None:
        self._names: Dict[str, str] = {}
        self._fusion: Dict[str, Tuple[Optional[str], str]] = {}
        self._lumps: Dict[str, List[str]] = {}
        self._saved: Dict[str, Tuple[dict, dict, dict]] = {}

    def has(self, token: str) -> bool:
        return token in self._names

    def sc_name(self, token: str) -> str:
        """The SolidCraft name of the body. Raises KeyError for a token that is not in the map."""
        return self._names[token]

    def sc_names(self, token: str) -> List[str]:
        """The SolidCraft names of all lumps of the body. Raises KeyError for a token that is not in the map."""
        return [self._names[token], *self._lumps.get(token, [])]

    def set_lumps(self, token: str, sc_names: List[str]) -> None:
        """Record the SolidCraft bodies that hold the other lumps of the body."""
        self._lumps[token] = list(sc_names)

    def bind(self, token: str, fusion_name: str, component: Optional[str] = None, used: Iterable[str] = ()) -> str:
        """Give the token a SolidCraft name that no other token has: the Fusion name, or the Fusion name with ` (2)`,
        ` (3)` and so on when Fusion has that name in more than one component, or when it is in `used`."""
        current = self._names.get(token)
        taken = (set(self._names.values()) - {current}) | set(used)
        taken |= {n for other, lumps in self._lumps.items() if other != token for n in lumps}
        name, n = fusion_name, 2
        while name in taken:
            name, n = f"{fusion_name} ({n})", n + 1
        self._names[token] = name
        self._fusion[token] = (component, fusion_name)
        return name

    def assign(self, token: str, sc_name: str, fusion_name: str, component: Optional[str] = None) -> None:
        """Point the token at a SolidCraft body that exists already, for example a piece that a cut split off."""
        for other in [t for t, n in self._names.items() if n == sc_name and t != token]:
            self.drop(other)
        for other, lumps in self._lumps.items():
            self._lumps[other] = [n for n in lumps if n != sc_name]
        self._names[token] = sc_name
        self._fusion[token] = (component, fusion_name)
        self._lumps.pop(token, None)

    def drop(self, token: str) -> None:
        self._names.pop(token, None)
        self._fusion.pop(token, None)
        self._lumps.pop(token, None)

    def find(self, component: Optional[str], fusion_name: str) -> Optional[str]:
        """The token of the body with this component and Fusion name, or None."""
        for token, (comp, name) in self._fusion.items():
            if name == fusion_name and (component is None or comp is None or comp == component):
                return token
        return None

    def items(self) -> List[Tuple[str, str]]:
        return list(self._names.items())

    def checkpoint(self, name: str) -> None:
        self._saved[name] = (dict(self._names), dict(self._fusion), dict(self._lumps))

    def restore(self, name: str) -> None:
        names, fusion, lumps = self._saved[name]
        self._names, self._fusion, self._lumps = dict(names), dict(fusion), dict(lumps)
