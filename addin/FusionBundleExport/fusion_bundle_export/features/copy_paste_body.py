"""CopyPasteBody: the source body. The type has no property reader."""


def register(readers):
    readers.add("CopyPasteBody", picks=[("sourceBody", "source")])
