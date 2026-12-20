"""SplitBody: whether the splitting tool is extended."""


def read(r, f):
    return {"is_splitting_tool_extended": r.get(f, "isSplittingToolExtended", bool)}


def register(readers):
    readers.add("SplitBody", read=read, picks=[("splitBodies", "bodies"), ("splittingTool", "tool")])
