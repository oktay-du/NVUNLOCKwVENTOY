"""One long-lived stdio client per paired conversation."""

import atexit
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

PREFIX = "nvunlock__"
ROOT = Path(os.getenv("NVUNLOCK_HOME", Path(__file__).resolve().parents[1]))
SERVER = ROOT / "mcp_server.py"
PROTECTED = {"studio_usb", "studio_registry", "model_list", "model_answer", "model_summary"}


class Client:
    def __init__(self):
        self.lock = threading.RLock()
        self.proc = None
        self.counter = 0
        self.catalog = {}
        self.last_use = time.monotonic()
        self.planner_prompt = None

    def close(self):
        with self.lock:
            child, self.proc = self.proc, None
            self.catalog = {}
            self.planner_prompt = None
            if child:
                try:
                    child.stdin.close()
                except OSError:
                    pass
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.terminate()
                child.stdout.close()

    def request(self, method, params):
        self.counter += 1
        req = dict(jsonrpc="2.0", id=self.counter, method=method, params=params)
        self.proc.stdin.write(json.dumps(req, allow_nan=False) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline(2097152)
        if not line:
            raise RuntimeError("NVUNLOCK stopped. Inspect Studio before retrying.")
        reply = json.loads(line)
        if reply.get("id") != self.counter or "error" in reply:
            raise ValueError(reply.get("error", {}).get("message", "MCP response mismatch"))
        return reply["result"]

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        self.close()
        if not SERVER.is_absolute() or not SERVER.is_file():
            raise ValueError("Set NVUNLOCK_HOME to the trusted NVUNLOCK source directory.")
        if getattr(sys, "frozen", False):
            raise ValueError("A Python runtime is required for the source bridge.")
        # Isolate the child from Suite imports and from the working directory.
        code = ("import runpy,sys;sys.path.insert(0,sys.argv[1]);"
                "runpy.run_path(sys.argv[2],run_name='__main__')")
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
        env.update(PYTHONUTF8="1", PYTHON_GIL="1",
                   PYTHON_JIT="0" if env.get("NVUNLOCK_JIT") == "0" else "1")
        self.proc = subprocess.Popen(
            [sys.executable, "-s", "-P", "-S", "-B", "-u", "-c", code, str(ROOT), str(SERVER)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
            cwd=ROOT, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            self.request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                        "clientInfo": {"name": "ai-suite", "version": "1"}})
            self.proc.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
            self.catalog = {t["name"]: t for t in self.request("tools/list", {})["tools"]}
        except Exception:
            self.close()
            raise

    def tools(self):
        with self.lock:
            if not SERVER.is_file():
                return []
            try:
                self.start()
            except (OSError, RuntimeError, ValueError):
                return []
            return [dict(t, name=PREFIX + key) for key, t in self.catalog.items()]

    def call(self, name, args, locked=False):
        with self.lock:
            self.start()
            if name not in self.catalog:
                raise ValueError("Unknown NVUNLOCK operation")
            if locked and name in PROTECTED and not (name == "studio_usb" and args == {"operation": "check"}):
                raise PermissionError("GPU lock active")
            result = self.request("tools/call", {"name": name, "arguments": args})
            text = result["content"][0]["text"]
            if result.get("isError"):
                raise ValueError(text)
            try:
                return json.loads(text)
            except ValueError:
                return text


MCP = Client()
CHATS = {}
CHAT_LOCK = threading.Lock()


def close_all():
    MCP.close()
    for client in list(CHATS.values()):
        client.close()


atexit.register(close_all)
ALIASES = {
    "pair": ("studio_pair", {}), "koppeln": ("studio_pair", {}),
    "status": ("studio_status", {}), "disconnect": ("studio_disconnect", {}),
    "trennen": ("studio_disconnect", {}), "check": ("studio_usb", {"operation": "check"}),
    "prüfen": ("studio_usb", {"operation": "check"}),
}


def chat(message, session, ask, locked=False):
    """Only a direct /nvunlock user turn enters this route. No history or attachments."""
    if not session:
        raise ValueError("A local Jarvis session is required")
    body = message.partition(" ")[2].strip()
    if body in ("", "help", "hilfe"):
        return ("/nvunlock pair · status · check · disconnect\n"
                '/nvunlock gpu-config {"dev":"28A0"}\n'
                '/nvunlock studio-configure {"seconds":10}\n'
                "/nvunlock ai <explicit task for the local model>")
    with CHAT_LOCK:
        now = time.monotonic()
        for key, old in list(CHATS.items()):
            if now - old.last_use > 1800 and old.lock.acquire(blocking=False):
                try:
                    old.close()
                    del CHATS[key]
                finally:
                    old.lock.release()
        if session not in CHATS and len(CHATS) >= 8:
            raise ValueError("Close an unused Jarvis NVUNLOCK session first")
        if session not in CHATS:
            CHATS[session] = Client()
        client = CHATS[session]
        client.last_use = now
    with client.lock:
        client.start()
        command, _, arguments = body.partition(" ")
        command = command.lower().replace("-", "_")
        if command == "ai":
            if not arguments.strip() or len(arguments) > 8000 or locked:
                raise ValueError("A task and an available local model are required")
            allowed = [t for k, t in client.catalog.items()
                       if k not in ("studio_pair", "studio_disconnect") and not k.startswith("model_")]
            if client.planner_prompt is None:
                client.planner_prompt = ("Translate the explicit user task into a JSON array of 1-5 objects with keys "
                      "name and arguments. No markdown. Only use listed tools. Do not guess targets. "
                      "Never choose recreate unless explicitly asked to erase or reformat. "
                      "Use an empty array for ambiguity. Available tools: " + json.dumps(allowed, separators=(",", ":")))
            steps = json.loads(ask([{"role": "system", "content": client.planner_prompt},
                                    {"role": "user", "content": arguments}]))
            if not isinstance(steps, list) or not 1 <= len(steps) <= 5:
                raise ValueError("No clear action plan. Use an explicit command.")
            names = {t["name"] for t in allowed}
            for step in steps:
                if (not isinstance(step, dict) or set(step) != {"name", "arguments"}
                        or step["name"] not in names or not isinstance(step["arguments"], dict)):
                    raise ValueError("Invalid action plan")
                if step["name"] == "studio_usb" and step["arguments"].get("operation") == "recreate":
                    if "recreate" not in arguments.lower().split():
                        raise ValueError("Include the word recreate to authorize formatting in this task.")
            if sum(step["name"] == "studio_usb" for step in steps) > 1:
                raise ValueError("Use only one USB operation per request.")
        else:
            if command in ALIASES:
                if arguments.strip():
                    raise ValueError("Unexpected arguments")
                name, args = ALIASES[command]
            else:
                name, args = command, json.loads(arguments or "{}")
            steps = [{"name": name, "arguments": args}]
        results = []
        for step in steps:
            name = step["name"]
            try:
                value = client.call(name, step["arguments"], locked)
                results.append({"tool": name, "result": value})
            except Exception as exc:
                results.append({"tool": name, "error": str(exc)[:500]})
                break
            if name == "studio_disconnect":
                client.close()
                with CHAT_LOCK:
                    if CHATS.get(session) is client:
                        CHATS.pop(session)
        return json.dumps(results, indent=2, ensure_ascii=False)[:20000]
