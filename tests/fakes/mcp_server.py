"""A fake MCP server for tests. Modes (argv[1]): normal, silent (never replies), exit-after-first."""

import json
import sys

mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
state = {
    "initialized": False, "client": None, "checkpoints": 0, "snapshots": {}, "bodies": ["B", "C"], "held": [],
    "refuse_insert": False, "exit_on_rename": False, "log": [],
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


def run_tool(name, args):
    if name == "state":
        return text_result({"initialized": state["initialized"], "client": state["client"]})
    if name == "echo":
        return text_result(args, structured=True)
    if name == "log":
        return text_result({"calls": state["log"]})
    if name == "fail":
        return text_result("plain failure", is_error=True)
    if name == "flags":
        state.update(args)
        return text_result({})
    if name == "hold":
        state["held"] = list(args["names"])
        return text_result({})
    if name == "measure":
        return text_result({"bodies": [], "body_count": 0})
    if name == "inspect_design":
        return text_result({"bodies": list(state["bodies"])})
    if name == "batch":
        state["log"].append(["batch", args])
        for index, step in enumerate(args["commands"]):
            if step["command"] == "fail":
                body = {"ok": False, "failed": {"command": "fail", "error": "boom", "index": index}, "rolled_back": True}
                return text_result(body, is_error=True)
        if state["exit_on_rename"] and any(
                st["command"] == "body.rename" and not st["params"]["name"].startswith("__f2s_tmp_")
                for st in args["commands"]):
            sys.exit(0)
        for index, step in enumerate(args["commands"]):
            if step["command"] == "body.rename" and step["params"]["name"] in state["held"]:
                error = f"the name {step['params']['name']} is held by a removed body"
                body = {"ok": False, "failed": {"command": "body.rename", "error": error, "index": index},
                        "rolled_back": True}
                return text_result(body, is_error=True)
        for step in args["commands"]:
            if step["command"] == "body.rename":
                p = step["params"]
                new = p["name"] + " (2)" if p["name"] in state["bodies"] else p["name"]
                state["bodies"] = [new if b == p["body"] else b for b in state["bodies"]]
        return text_result({"ok": True, "completed": len(args["commands"]), "results": args["commands"]})
    if name == "call_command":
        state["log"].append([args["id"], args["params"]])
        if args["id"] == "edit.checkpoint":
            state["checkpoints"] += 1
            state["snapshots"][state["checkpoints"]] = list(state["bodies"])
            return text_result({"checkpoint": state["checkpoints"]})
        if args["id"] == "edit.restore_checkpoint":
            snapshot = state["snapshots"].get(args["params"]["checkpoint"])
            if snapshot is None:
                return text_result("no such checkpoint", is_error=True)
            if not args["params"].get("forget"):
                state["bodies"] = list(snapshot)
            return text_result({})
        if args["id"] == "file.insert_step" and state["refuse_insert"]:
            return text_result("the STEP file is refused", is_error=True)
        if args["id"] == "file.insert_step":
            state["bodies"] += ["X1", "X2"]
            return text_result({"created_bodies": ["X1", "X2"]})
        return text_result({})
    return text_result("unknown tool", is_error=True)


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
