"""A fake MCP server for tests. Modes (argv[1]): normal, silent (never replies), exit-after-first."""

import json
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
state = {
    "initialized": False, "client": None, "checkpoints": 0, "snapshots": {}, "bodies": ["B", "C"], "held": [],
    "refuse_insert": False, "insert_replies": [], "refuse_move": False, "refuse_rename": False, "feature_names": [], "components": [], "exit_on_rename": False, "log": [],
}


def reply(request_id, result=None, error=None):
    message = {"jsonrpc": "2.0", "id": request_id}
    message.update({"error": error} if error else {"result": result})
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def text_result(payload, is_error=False, structured=False):
    out = {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": is_error}
    if structured:
        out["structuredContent"] = {"result": payload}
    return out


def tool_flags(args):
    state.update(args)
    return text_result({})


def tool_hold(args):
    state["held"] = list(args["names"])
    return text_result({})


def failed_step(command, error, index):
    body = {"ok": False, "failed": {"command": command, "error": error, "index": index}, "rolled_back": True}
    return text_result(body, is_error=True)


def renames_to_final_name(step):
    return step["command"] == "body.rename" and not step["params"]["name"].startswith("__f2s_tmp_")


def apply_renames(steps):
    for step in steps:
        if step["command"] == "body.rename":
            p = step["params"]
            new = p["name"] + " (2)" if p["name"] in state["bodies"] else p["name"]
            state["bodies"] = [new if b == p["body"] else b for b in state["bodies"]]


def tool_batch(args):
    steps = args["commands"]
    state["log"].append(["batch", args])
    for index, step in enumerate(steps):
        if step["command"] == "fail":
            return failed_step("fail", "boom", index)
    if state["exit_on_rename"] and any(renames_to_final_name(step) for step in steps):
        sys.exit(0)
    for index, step in enumerate(steps):
        if step["command"] == "body.rename" and step["params"]["name"] in state["held"]:
            return failed_step("body.rename", f"the name {step['params']['name']} is held by a removed body", index)
    apply_renames(steps)
    return text_result({"ok": True, "completed": len(steps), "results": steps})


def command_checkpoint(params):
    state["checkpoints"] += 1
    state["snapshots"][state["checkpoints"]] = list(state["bodies"])
    return text_result({"checkpoint": state["checkpoints"]})


def command_restore(params):
    snapshot = state["snapshots"].get(params["checkpoint"])
    if snapshot is None:
        return text_result("no such checkpoint", is_error=True)
    if not params.get("forget"):
        state["bodies"] = list(snapshot)
    return text_result({})


def command_insert_step(params):
    if state["refuse_insert"]:
        return text_result("the STEP file is refused", is_error=True)
    planned = state["insert_replies"].pop(0) if state["insert_replies"] else {}
    if planned.get("exit"):
        sys.exit(0)
    if planned.get("refused"):
        return text_result("the STEP file is refused", is_error=True)
    created = planned.get("bodies", ["X1", "X2"])
    state["bodies"] += created
    return text_result({"created_bodies": created, "component": 7, "feature": 9, "warnings": planned.get("warnings", [])})


def command_move_features(params):
    if state["refuse_move"]:
        return text_result("refused for a component placed more than once", is_error=True)
    return text_result({"moved": params["features"]})


def command_component_list(params):
    return text_result({"components": [{"id": 0, "name": "Untitled"}] + [
        {"id": i + 1, "name": n} for i, n in enumerate(state["components"])]})


def command_rename_feature(params):
    if state["refuse_rename"]:
        return text_result("the name is refused", is_error=True)
    return text_result({})


COMMANDS = {
    "timeline.rename": command_rename_feature,
    "component.list": command_component_list,
    "component.move_features": command_move_features,
    "edit.checkpoint": command_checkpoint,
    "edit.restore_checkpoint": command_restore,
    "file.insert_step": command_insert_step,
}


def tool_call_command(args):
    state["log"].append([args["id"], args["params"]])
    handler = COMMANDS.get(args["id"])
    return handler(args["params"]) if handler else text_result({})


TOOLS = {
    "state": lambda args: text_result({"initialized": state["initialized"], "client": state["client"]}),
    "echo": lambda args: text_result(args, structured=True),
    "log": lambda args: text_result({"calls": state["log"]}),
    "fail": lambda args: text_result("plain failure", is_error=True),
    "flags": tool_flags,
    "hold": tool_hold,
    "measure": lambda args: text_result({"bodies": [], "body_count": 0}),
    "inspect_design": lambda args: text_result({"bodies": list(state["bodies"]),
                                                "timeline": [{"id": i, "name": n} for i, n in enumerate(state["feature_names"], 1)]}),
    "batch": tool_batch,
    "call_command": tool_call_command,
}


def run_tool(name, args):
    tool = TOOLS.get(name)
    return tool(args) if tool else text_result("unknown tool", is_error=True)


for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    message = json.loads(line)
    method = message.get("method")
    if method == "notifications/initialized":
        state["initialized"] = True
        continue
    if mode == "silent" and method == "tools/call":
        continue
    request_id = message.get("id")
    sys.stdout.write('{"jsonrpc":"2.0","method":"notifications/resources/list_changed"}\n\n')
    if method == "initialize":
        state["client"] = message["params"]["clientInfo"]["name"]
        reply(request_id, {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "fake"}})
    elif method == "tools/call":
        reply(request_id, run_tool(message["params"]["name"], message["params"]["arguments"]))
        if mode == "exit-after-first":
            sys.exit(0)
    else:
        reply(request_id, error={"code": -32601, "message": "unknown method"})
