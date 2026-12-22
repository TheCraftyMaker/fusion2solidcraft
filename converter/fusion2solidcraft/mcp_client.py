"""A small MCP client: newline-delimited JSON-RPC 2.0 over a child process's stdin and stdout."""

import itertools
import json
import queue
import subprocess
import threading
from collections import deque

PROTOCOL_VERSION = "2024-11-05"
_EOF = object()


class McpError(Exception):
    """The server answered with an error. `payload` holds the parsed error reply when the server sent one."""

    def __init__(self, message, payload=None):
        super().__init__(message)
        self.payload = payload


class McpTimeout(McpError):
    pass


class McpServerExited(McpError):
    pass


class McpClient:
    def __init__(self, argv):
        self._argv = list(argv)
        self._proc = None
        self._ids = itertools.count(1)
        self._pending = {}
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._exited = False
        self._stderr_tail = deque(maxlen=20)

    def start(self):
        self._proc = subprocess.Popen(  # pylint: disable=consider-using-with
            self._argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0
        )
        threading.Thread(target=self._read_stdout, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()
        self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "fusion2solidcraft", "version": "0.1.0"},
            },
            60,
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(self, tool, args, timeout_s=120):
        result = self._request("tools/call", {"name": tool, "arguments": args}, timeout_s)
        data = _tool_data(result)
        if result.get("isError"):
            raise McpError(data if isinstance(data, str) else json.dumps(data), payload=data)
        return data if isinstance(data, dict) else {"value": data}

    def close(self):
        proc = self._proc
        if proc is None:
            return
        self._proc = None
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        for stream in (proc.stdout, proc.stderr):
            try:
                stream.close()
            except OSError:
                pass

    def _request(self, method, params, timeout_s):
        if self._proc is None:
            raise McpServerExited("the MCP server is not running")
        request_id = next(self._ids)
        replies = queue.Queue()
        with self._lock:
            if self._exited:
                raise McpServerExited(self._exit_message())
            self._pending[request_id] = replies
        try:
            self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
            try:
                reply = replies.get(timeout=timeout_s)
            except queue.Empty:
                raise McpTimeout(f"no reply to {method} within {timeout_s} s") from None
        finally:
            with self._lock:
                self._pending.pop(request_id, None)
        if reply is _EOF:
            raise McpServerExited(self._exit_message())
        if "error" in reply:
            err = reply["error"]
            raise McpError(f"{err.get('message', err)} (code {err.get('code')})", payload=err)
        return reply.get("result", {})

    def _send(self, message):
        line = (json.dumps(message) + "\n").encode("utf-8")
        try:
            with self._write_lock:
                self._proc.stdin.write(line)
                self._proc.stdin.flush()
        except (OSError, ValueError, AttributeError):
            raise McpServerExited(self._exit_message()) from None

    def _read_stdout(self):
        stream = self._proc.stdout
        try:
            for raw in iter(stream.readline, b""):
                line = raw.strip()
                if not line:
                    continue
                try:
                    message = json.loads(line.decode("utf-8"))
                except ValueError:
                    continue
                if not isinstance(message, dict) or "id" not in message or "method" in message:
                    continue
                with self._lock:
                    replies = self._pending.get(message["id"])
                if replies is not None:
                    replies.put(message)
        except (OSError, ValueError):
            pass
        with self._lock:
            self._exited = True
            waiting = list(self._pending.values())
        for replies in waiting:
            replies.put(_EOF)

    def _read_stderr(self):
        try:
            for raw in iter(self._proc.stderr.readline, b""):
                self._stderr_tail.append(raw.decode("utf-8", "replace").rstrip())
        except (OSError, ValueError):
            pass

    def _exit_message(self):
        tail = " | ".join(line for line in self._stderr_tail if line)
        return "the MCP server exited" + (f": {tail}" if tail else "")


def _tool_data(result):
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and "result" in structured:
        return structured["result"]
    text = "".join(part.get("text", "") for part in result.get("content", []) if part.get("type") == "text")
    try:
        return json.loads(text)
    except ValueError:
        return text
