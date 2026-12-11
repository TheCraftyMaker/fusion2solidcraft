"""Reads a fusion-bundle/1 file in memory and refuses a bundle that the converter must not use."""
import hashlib
import json
import zipfile
from collections import namedtuple
from importlib import resources

from .report import BUNDLE_INCOMPLETE, BUNDLE_UNHEALTHY

FORMAT = "fusion-bundle/1"
MAX_MEMBER = 32 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_MEMBERS = 4096

BrokenItem = namedtuple("BrokenItem", ["index", "name", "health", "message"])
TimelineItem = namedtuple("TimelineItem", ["index", "name", "type", "health", "health_message", "suppressed", "group"])

_HEADER = "The design has timeline items with errors or warnings. Repair them in Fusion, then export the design again."
_NO_MESSAGE = "(no message from Fusion)"


class BundleRefused(Exception):
    def __init__(self, code, message, items=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.items = items or []


def broken_message(items):
    lines = [_HEADER]
    for item in items:
        lines.append("  %d  %s  %s  %s" % (item.index, item.name, item.health, item.message or _NO_MESSAGE))
    return "\n".join(lines)


def _broken_items(timeline):
    return [BrokenItem(t.index, t.name, t.health, t.health_message) for t in timeline if t.health in ("error", "warning", "unknown")]


_TYPES = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "null": lambda v: v is None,
}


def validate(value, schema, path="$", root=None):
    """Check value against the schema subset in schema/: type, enum, required, properties, items, minItems, maxItems,
    anyOf, not and local $ref ("#/definitions/name").

    Returns a list of error strings, empty when the value is valid."""
    root = schema if root is None else root
    if "$ref" in schema:
        return validate(value, _ref_target(root, schema["$ref"]), path, root)
    errors = _combinator_errors(value, schema, path, root) or _type_errors(value, schema, path)
    if errors:
        return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r is not one of %s" % (path, value, schema["enum"]))
    errors.extend(_object_errors(value, schema, path, root))
    errors.extend(_array_errors(value, schema, path, root))
    return errors


def _ref_target(root, ref):
    """The schema that a local $ref ("#/definitions/name") points to."""
    target = root
    for part in ref[2:].split("/"):
        target = target[part]
    return target


def _combinator_errors(value, schema, path, root):
    if "anyOf" in schema:
        failures = [validate(value, sub, path, root) for sub in schema["anyOf"]]
        if all(failures):
            return ["%s: matches none of the %d allowed shapes (%s)" % (path, len(failures), "; ".join(f[0] for f in failures))]
    if "not" in schema and not validate(value, schema["not"], path, root):
        return ["%s: %r is not allowed here" % (path, value)]
    return []


def _type_errors(value, schema, path):
    wanted = schema.get("type")
    if wanted is None:
        return []
    names = wanted if isinstance(wanted, list) else [wanted]
    if any(_TYPES[n](value) for n in names):
        return []
    return ["%s: expected %s" % (path, " or ".join(names))]


def _object_errors(value, schema, path, root):
    if not isinstance(value, dict):
        return []
    errors = ["%s: missing %s" % (path, key) for key in schema.get("required", []) if key not in value]
    for key, sub in schema.get("properties", {}).items():
        if key in value:
            errors.extend(validate(value[key], sub, "%s.%s" % (path, key), root))
    return errors


def _array_errors(value, schema, path, root):
    if not isinstance(value, list):
        return []
    errors = []
    if len(value) < schema.get("minItems", 0):
        errors.append("%s: fewer than %d items" % (path, schema["minItems"]))
    if len(value) > schema.get("maxItems", len(value)):
        errors.append("%s: more than %d items" % (path, schema["maxItems"]))
    if "items" in schema:
        for n, element in enumerate(value):
            errors.extend(validate(element, schema["items"], "%s[%d]" % (path, n), root))
    return errors


def _schema_for(member):
    parts = member.split("/")
    if member == "manifest.json":
        return "manifest"
    if len(parts) == 3 and parts[0] == "designs":
        return {"timeline.json": "timeline", "parameters.json": "parameters", "components.json": "components"}.get(parts[2])
    if len(parts) == 4 and parts[0] == "designs" and parts[3].endswith(".json"):
        return {"features": "feature", "sketches": "sketch", "results": "result"}.get(parts[2])
    return None


def _load_schema(name):
    return json.loads(resources.files(__package__).joinpath("schema", "%s.schema.json" % name).read_text(encoding="utf-8"))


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


class Bundle:
    def __init__(self, manifest, members):
        self.manifest = manifest
        self.design_id = manifest["root_design_id"]
        self._members = members
        self._last_use = None
        self._final_tokens = None
        timeline = self._json("designs/%s/timeline.json" % self.design_id)
        self.timeline = [TimelineItem(**{f: i[f] for f in TimelineItem._fields}) for i in timeline["items"]]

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
        """True when Fusion no longer has the body after timeline item `index`: components.json does not list its
        token, and no later feature, sketch or result names it. False when components.json does not list the bodies
        of its components, because the final bodies are then unknown."""
        if self._last_use is None:
            self._index_body_uses()
        if self._final_tokens is None or token in self._final_tokens:
            return False
        return self._last_use.get(token, -1) <= index

    def _index_body_uses(self):
        """Find the final body tokens, and the last timeline item that names each token."""
        if self.lists_bodies():
            self._final_tokens = {b["token"] for c in self.components()["components"] for b in c["bodies"]}
        self._last_use = {}
        for item in self.timeline:
            for found in self._item_tokens(item.index):
                self._last_use[found] = item.index

    def _item_tokens(self, index):
        """The token strings in the feature, sketch and result records of timeline item `index`."""
        for kind in ("features", "sketches", "results"):
            member = "designs/%s/%s/%d.json" % (self.design_id, kind, index)
            if member in self._members:
                yield from _body_tokens(self._json(member))

    def derived_step(self, design_id):
        member = "derived/%s/final.step" % design_id
        if member not in self._members:
            raise KeyError("bundle has no derived design %s" % design_id)
        return self._members[member]


def _read_members(path):
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise BundleRefused("bundle.invalid", "Cannot read the bundle as a ZIP file: %s" % exc)
    with z:
        infos = z.infolist()
        if len(infos) > MAX_MEMBERS:
            raise BundleRefused("bundle.limit", "The bundle has more than %d members." % MAX_MEMBERS)
        if any(i.file_size > MAX_MEMBER for i in infos):
            raise BundleRefused("bundle.limit", "The bundle has a member over %d MiB." % (MAX_MEMBER >> 20))
        if sum(i.file_size for i in infos) > MAX_EXPANDED:
            raise BundleRefused("bundle.limit", "The bundle expands to more than %d MiB." % (MAX_EXPANDED >> 20))
        members = {}
        expanded = 0
        for info in infos:
            with z.open(info) as f:
                data = f.read(MAX_MEMBER + 1)
            expanded += len(data)
            if len(data) > MAX_MEMBER or expanded > MAX_EXPANDED:
                raise BundleRefused("bundle.limit", "A bundle member is larger than its header says.")
            members[info.filename] = data
    return members


def load_bundle(path):
    members = _read_members(path)
    if "manifest.json" not in members:
        raise BundleRefused("bundle.invalid", "The bundle has no manifest.json.")
    try:
        manifest = json.loads(members.pop("manifest.json"))
    except ValueError as exc:
        raise BundleRefused("bundle.invalid", "manifest.json is not valid JSON: %s" % exc)
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        found = manifest.get("format") if isinstance(manifest, dict) else None
        raise BundleRefused("bundle.format", "Unsupported bundle format %r. This converter reads %s." % (found, FORMAT))
    if manifest.get("complete") is False:
        raise BundleRefused(
            BUNDLE_INCOMPLETE,
            "The export was stopped before it finished. Export the design again and let it complete.",
        )
    _check(manifest, "manifest.json")
    _check_listed_members(manifest, members)
    for member, data in members.items():
        schema = _schema_for(member)
        if schema is not None:
            try:
                _check(json.loads(data), member, schema)
            except ValueError as exc:
                raise BundleRefused("bundle.invalid", "%s is not valid JSON: %s" % (member, exc))
    design_id = manifest["root_design_id"]
    for required in ("designs/%s/timeline.json" % design_id, "export.step"):
        if required not in members:
            raise BundleRefused("bundle.invalid", "The bundle has no %s." % required)
    bundle = Bundle(manifest, members)
    broken = _broken_items(bundle.timeline)
    if broken:
        raise BundleRefused(BUNDLE_UNHEALTHY, broken_message(broken), broken)
    return bundle


def _check(value, member, schema=None):
    errors = validate(value, _load_schema(schema or _schema_for(member)))
    if errors:
        raise BundleRefused("bundle.invalid", "%s does not match its schema: %s" % (member, "; ".join(errors[:5])))


def _check_listed_members(manifest, members):
    listed = {m["path"]: m for m in manifest["members"]}
    for name in sorted(set(members) - set(listed)):
        raise BundleRefused("bundle.invalid", "The member %s is not in the manifest." % name)
    for name, entry in listed.items():
        if name not in members:
            raise BundleRefused("bundle.invalid", "The member %s is in the manifest but not in the bundle." % name)
        if hashlib.sha256(members[name]).hexdigest() != entry["sha256"]:
            raise BundleRefused("bundle.invalid", "The SHA-256 of %s does not match the manifest." % name)
