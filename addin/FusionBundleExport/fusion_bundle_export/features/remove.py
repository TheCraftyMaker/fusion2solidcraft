"""Remove: the removed item. The type has no property reader."""


def register(readers):
    readers.add("Remove", picks=[("itemToRemove", "item")])
