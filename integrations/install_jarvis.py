"""Install or remove the optional Jarvis integration for AI Suite 1.5.5."""
import argparse
import hashlib
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
HASHES = {
    "AI-Suite-WebUI.py": "69b0c1fb6c2266ca501b8d3a88cc31ff4db807f5a5cfdf10a21195de11c54e22",
    "qwen4-stack/suite_commands.py": "1c1b73ca659f276857a0d9fc15553fa0b5199d70bbfce17f9bda6d23bcf848fa",
}

WEB = """
    if (message.strip().lower() == "/nvunlock"
            or message.strip().lower().startswith("/nvunlock ")):
        import html
        import nvunlock_bridge
        try:
            if not request or request.client.host not in ("127.0.0.1", "::1", "localhost"):
                raise PermissionError("Open Jarvis locally to use NVUNLOCK.")
            def ask_nv(messages):
                if gpu_lock().get("active", True):
                    raise PermissionError("GPU lock active")
                return _http_json(ORCHESTRATOR_URL, dict(model="auto", messages=messages,
                    temperature=0.0, stream=False), timeout=180)["choices"][0]["message"]["content"]
            answer = nvunlock_bridge.chat(message.strip(), request.session_hash, ask_nv,
                                           locked=gpu_lock().get("active", True))
        except Exception as exc:
            answer = "NVUNLOCK · " + str(exc)[:500]
        return ((history or []) + [dict(role="user", content=message),
                dict(role="assistant", content="<pre>" + html.escape(answer) + "</pre>")],
                "", None, "NVUNLOCK · MCP", {})
"""
EXECUTE = """            if key.startswith(nvunlock_bridge.PREFIX):
                if self.cpu or interface not in ("mcp", "cli"):
                    raise PermissionError("Unavailable in this interface")
                tool = key.removeprefix(nvunlock_bridge.PREFIX)
                if interface == "cli" and tool == "studio_pair":
                    raise ValueError("Use Jarvis or --mcp for persistent pairing")
                value = nvunlock_bridge.MCP.call(
                    tool, args, locked=self.service.gpu_lock().get("active", True))
                return core.result_envelope(key, value, interface=interface)
"""


def patch(data, web):
    text = data.decode("utf8").replace("\r\n", "\n")

    def change(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError("Unexpected AI Suite source layout")
        text = text.replace(old, new)

    if web:
        anchor = "    if level == astra.DIRECT and (source or criteria or archive):"
        change(anchor, WEB + anchor)
        anchor = "Jarvis plans and checks locally."
        change(anchor, "NVUNLOCK · /nvunlock help · /nvunlock pair · /nvunlock status · /nvunlock disconnect. " + anchor)
    else:
        change("from suite_handlers import handlers", "from suite_handlers import handlers\nimport nvunlock_bridge")
        change("        ]\n\n    def execute", "        ] + ([] if self.cpu else nvunlock_bridge.MCP.tools())\n\n    def execute")
        anchor = "            if key not in self.actions:"
        change(anchor, EXECUTE + anchor)
        change("            if key in commands.actions\n            else {}",
               '            if key in commands.actions\n            else json.loads(options.json or "{}") if key.startswith(nvunlock_bridge.PREFIX) else {}')
    if b"\r\n" in data:
        text = text.replace("\n", "\r\n")
    return text.encode("utf8")


def install(root, backup, remove=False):
    bridge = HERE / "nvunlock_bridge.py"
    target = root / "qwen4-stack" / bridge.name
    source = bridge.read_text(encoding="utf8").replace(
        "Path(__file__).resolve().parents[1]", repr(str(HERE.parent)))
    extension = source.encode("utf8")
    if target.exists() and target.read_bytes() != extension:
        raise ValueError("Existing extension differs. Remove it with its original installer first.")
    jobs = []
    for name, expected in HASHES.items():
        path = root / name
        saved = backup / name
        original = (saved if saved.exists() else path).read_bytes()
        if hashlib.sha256(original).hexdigest() != expected:
            raise ValueError("Expected unmodified AI Suite 1.5.5 file: " + name)
        modified = patch(original, name.startswith("AI-"))
        if path.read_bytes() not in (original, modified):
            raise ValueError("Local edits found: " + name)
        jobs.append((path, original if remove else modified))
    if not remove:
        jobs.insert(0, (target, extension))
    for path, data in jobs:
        compile(data, str(path), "exec")
    for name in HASHES:
        saved = backup / name
        if not saved.exists():
            saved.parent.mkdir(parents=True, exist_ok=True)
            with saved.open("xb") as stream:
                stream.write((root / name).read_bytes())
    for path, data in jobs:
        if path.exists() and path.read_bytes() == data:
            continue
        temp = path.with_suffix(".nvunlock-new")
        with temp.open("xb") as stream:
            stream.write(data)
        os.replace(temp, path)
    if remove:
        target.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", type=Path)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    install(args.suite.resolve(), args.backup.resolve(), args.remove)
    print("Jarvis integration removed." if args.remove else "Jarvis integration installed.")
