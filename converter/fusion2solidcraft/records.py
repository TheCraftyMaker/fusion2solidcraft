"""A loaded fusion-bundle/1: the records of its root design, and where they name each Fusion body token."""
import json

_TOKEN_KEYS = ("token", "body_token", "body")


def _body_tokens(value):
    """Every string under a token key in a bundle JSON value. Face and edge tokens come too; they match no body."""
    if isinstance(value, dict):
        for key, sub in value.items():
            if key in _TOKEN_KEYS and isinstance(sub, str):
                yield sub
            else:
                yield from _body_tokens(sub)
    elif isinstance(value, list):
        for sub in value:
            yield from _body_tokens(sub)


class BodyUses:
    """The final body tokens of a bundle, and the last timeline item that names each token in its feature, sketch or
    result record."""

    def __init__(self, bundle):
        self._final_tokens = None
        if bundle.lists_bodies():
            self._final_tokens = {b["token"] for c in bundle.components()["components"] for b in c["bodies"]}
        self._last_use = {}
        for item in bundle.timeline:
            for record in bundle.item_records(item.index):
                for found in _body_tokens(record):
                    self._last_use[found] = item.index

    def gone_after(self, token, index):
        """True when Fusion no longer has the body after timeline item `index`: components.json does not list its
        token, and no later feature, sketch or result names it. False when components.json does not list the bodies
        of its components, because the final bodies are then unknown."""
        if self._final_tokens is None or token in self._final_tokens:
            return False
        return self._last_use.get(token, -1) <= index


class Bundle:
    """The records of a loaded bundle. `timeline` holds its timeline items in order. The other records are read from
    `members` when they are asked for."""

    def __init__(self, manifest, members, timeline):
        self.manifest = manifest
        self.design_id = manifest["root_design_id"]
        self._members = members
        self._body_uses = None
        self.timeline = timeline

    def _json(self, member):
        return json.loads(self._members[member])

    def _design_json(self, rel, what):
        member = "designs/%s/%s" % (self.design_id, rel)
        if member not in self._members:
            raise KeyError("bundle has no %s" % what)
        return self._json(member)

    def feature(self, index):
        return self._design_json("features/%d.json" % index, "feature %d" % index)

    def sketch(self, index):
        return self._design_json("sketches/%d.json" % index, "sketch %d" % index)

    def parameters(self):
        return self._design_json("parameters.json", "parameters")["parameters"]

    def components(self):
        return self._design_json("components.json", "components")

    def result(self, index):
        member = "designs/%s/results/%d.json" % (self.design_id, index)
        return self._json(member) if member in self._members else None

    def result_step(self, index):
        return self._members.get("designs/%s/results/%d.step" % (self.design_id, index))

    def export_step(self):
        return self._members["export.step"]

    def lists_bodies(self):
        """True when components.json lists the bodies of each component, so the final bodies are known."""
        return all("bodies" in c for c in self.components()["components"])

    def hidden_body_tokens(self):
        """The tokens of the bodies that Fusion hides, so its STEP export leaves them out. A body is hidden when
        `is_visible` is false, or when `is_visible` is missing and its light bulb (`visible`) is off. An older bundle has
        neither key, so no body is hidden."""
        return [b["token"] for c in self.components()["components"] for b in c.get("bodies", [])
                if not b.get("is_visible", b.get("visible", True))]

    def body_gone_after(self, token, index):
        """True when Fusion no longer has the body after timeline item `index` (see BodyUses.gone_after)."""
        if self._body_uses is None:
            self._body_uses = BodyUses(self)
        return self._body_uses.gone_after(token, index)

    def item_records(self, index):
        """The feature, sketch and result records of timeline item `index` that the bundle has."""
        for kind in ("features", "sketches", "results"):
            member = "designs/%s/%s/%d.json" % (self.design_id, kind, index)
            if member in self._members:
                yield self._json(member)

    def derived_step(self, design_id):
        member = "derived/%s/final.step" % design_id
        if member not in self._members:
            raise KeyError("bundle has no derived design %s" % design_id)
        return self._members[member]
