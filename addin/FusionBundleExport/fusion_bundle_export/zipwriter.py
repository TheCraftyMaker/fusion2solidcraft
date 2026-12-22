"""Writes a fusion-bundle/1 ZIP. A half-written file never has the final name."""
import hashlib
import json
import os
import zipfile

FORMAT = "fusion-bundle/1"
MANIFEST = "manifest.json"

# The limits of the converter's reader. A bundle over one of them is refused there, so the writer stops first.
MAX_MEMBER = 32 * 1024 * 1024
MAX_EXPANDED = 256 * 1024 * 1024
MAX_MEMBERS = 4096


class BundleLimitError(Exception):
    """A member would take the bundle over a limit of the reader. str() names the member and the limit."""


class BundleWriter:
    def __init__(self, path, max_member=None, max_expanded=None, max_members=None):
        self._max_member = MAX_MEMBER if max_member is None else max_member
        self._max_expanded = MAX_EXPANDED if max_expanded is None else max_expanded
        self._max_members = MAX_MEMBERS if max_members is None else max_members
        self._expanded = 0
        self._path = path
        self._tmp = path + ".tmp"
        self._zip = zipfile.ZipFile(self._tmp, "w", zipfile.ZIP_DEFLATED)  # pylint: disable=consider-using-with
        self._members = {}

    def add_json(self, member, obj):
        self.add_bytes(member, json.dumps(obj, separators=(",", ":")).encode("utf-8"))

    def add_bytes(self, member, data):
        self._check_name(member)
        self._check_limits(member, len(data))
        try:
            self._zip.writestr(member, data)
        except BaseException:
            self.abort()
            raise
        self._expanded += len(data)
        self._members[member] = {"path": member, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}

    def finish(self, complete, manifest_fields):
        try:
            manifest = dict(manifest_fields)
            manifest.update(
                format=FORMAT,
                complete=bool(complete),
                units={"length": "cm", "angle": "rad"},
                members=list(self._members.values()),
            )
            self._zip.writestr(MANIFEST, json.dumps(manifest, indent=2).encode("utf-8"))
            self._zip.close()
            os.replace(self._tmp, self._path)
        except BaseException:
            self.abort()
            raise
        return self._path

    def abort(self):
        self._zip.close()
        if os.path.exists(self._tmp):
            os.remove(self._tmp)

    def _check_limits(self, member, size):
        if size > self._max_member:
            raise BundleLimitError("%s is %d bytes. The limit for one member is %d bytes." % (member, size, self._max_member))
        if self._expanded + size > self._max_expanded:
            raise BundleLimitError("%s takes the bundle over %d bytes expanded." % (member, self._max_expanded))
        if len(self._members) + 2 > self._max_members:  # this member and the manifest
            raise BundleLimitError("%s takes the bundle over %d members." % (member, self._max_members))

    def _check_name(self, member):
        if member in self._members or member == MANIFEST:
            raise ValueError("duplicate bundle member: %s" % member)
        if member.startswith("/") or "\\" in member or ".." in member.split("/"):
            raise ValueError("unsafe bundle member name: %s" % member)
