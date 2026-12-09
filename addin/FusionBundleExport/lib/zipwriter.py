"""Writes a fusion-bundle/1 ZIP. A half-written file never has the final name."""
import hashlib
import json
import os
import zipfile

FORMAT = "fusion-bundle/1"
MANIFEST = "manifest.json"


class BundleWriter:
    def __init__(self, path):
        self._path = path
        self._tmp = path + ".tmp"
        self._zip = zipfile.ZipFile(self._tmp, "w", zipfile.ZIP_DEFLATED)
        self._members = {}

    def add_json(self, member, obj):
        self.add_bytes(member, json.dumps(obj, separators=(",", ":")).encode("utf-8"))

    def add_bytes(self, member, data):
        self._check_name(member)
        try:
            self._zip.writestr(member, data)
        except BaseException:
            self.abort()
            raise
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

    def _check_name(self, member):
        if member in self._members or member == MANIFEST:
            raise ValueError("duplicate bundle member: %s" % member)
        if member.startswith("/") or "\\" in member or ".." in member.split("/"):
            raise ValueError("unsafe bundle member name: %s" % member)
