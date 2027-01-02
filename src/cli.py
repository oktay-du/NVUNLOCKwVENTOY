"""NVUNLOCKwVENTOY command line. Only the gui command opens Studio."""

import argparse
import sys
from functools import lru_cache

import perf


@lru_cache(maxsize=1)
def _model():
    import settings_model

    return settings_model


def parser():
    p = argparse.ArgumentParser(
        prog="nvunlock",
        description="Set up USB drives on Windows, inspect GPU profiles and connect to Studio.",
    )
    commands = p.add_subparsers(dest="cmd", required=True, title="Commands")

    def command(name, help_text):
        return commands.add_parser(name, help=help_text, description=help_text)

    def gpu_flags(cmd):
        cmd.add_argument("--dev", default="", help="Four-digit hexadecimal PCI device ID")
        cmd.add_argument("--sub", default="", help="Eight-digit hexadecimal subsystem ID")

    command("list", "List mods, supported platforms and default states.")
    import mod_library, library_plan
    preview = command("mod-plan", "Preview ordered library IDs and app presets. Nothing is installed.")
    preview.add_argument("selection")
    preview.add_argument("--vendor",choices=mod_library.VENDORS,required=True)
    preview.add_argument("--system",choices=library_plan.SYSTEMS,required=True)
    preview.add_argument("--generation",default="Unknown")
    preview.add_argument("--mode",choices=library_plan.MODES,default="fill")
    library = command("mod-library", "Search external GPU references offline. No installations.")
    library.add_argument("query", nargs="?", default="")
    for field, choices in mod_library.FILTERS.items():
        library.add_argument("--"+field, choices=choices)
    library.add_argument("--limit",type=int,default=20)
    library.add_argument("--offset",type=int,default=0)
    library.add_argument("--installable",action="store_true",help="Only include entries with installation components")
    app = command("gpu-mods", "List or combine per-application GPU mods. Preview unless --export is given.")
    app.add_argument("--vendor", default="Other")
    app.add_argument("--generation", default="Unknown")
    app.add_argument("--system", default="Windows")
    app.add_argument("--mods", default="", help="Comma-separated IDs in priority order")
    app.add_argument("--export", metavar="NEW.zip", help="Write a new ZIP without overwriting files")
    command("profiles", "List saved profile names.")
    command("defaults", "Print the default configuration as JSON.")
    command("search", "Find a mod by name or identifier.").add_argument("query")
    gpu = command("gpu-config", "Preview the configuration for a GPU.")
    gpu_flags(gpu)
    gpu.add_argument("--name", default="", help="Optional GPU model name")
    tx = command("tx-ini", "Preview tx.ini without writing any files.")
    tx.add_argument(
        "letter", choices=["E", "D"], nargs="?", default="E", help="Example profile E or D"
    )
    tx.add_argument(
        "--pass",
        dest="pass_no",
        type=int,
        default=2,
        choices=[1, 2],
        help="Configuration pass to preview",
    )
    gpu_flags(tx)
    menu = command("ventoy-cfg", "Preview the Ventoy boot menu.")
    menu.add_argument("letter", choices=["E", "D"], help="Example profile")
    menu.add_argument("--linux", action="store_true", help="Include Linux menu entries")
    command("registry-plan", "Show planned registry changes without applying them.")
    plan = command("partition-plan", "Calculate a drive layout without accessing a disk.")
    plan.add_argument("--setup", choices=("minimal", "standard"))
    plan.add_argument("total_gib", type=float, help="Drive capacity in GiB")
    plan.add_argument("--ntfs", action="store_true", help="Include a fourth partition labeled DATA")
    plan.add_argument(
        "--ntfs-gib", type=float, default=0, help="DATA size in GiB. Zero uses the remaining space."
    )
    command("matrix", "Show file conflicts and the planned mod order.").add_argument(
        "--gpu", default="40", help="GPU series"
    )
    command("diagnostic-history", "Read recent local GPU and boot observations.")
    command("diagnostic-compare", "Compare confirmed boots by device and configuration.")
    command("diagnose", "Run the verified local SSDiag and return GPU observations.")
    gpu_compare = command("gpu-compare", "Compare two GPU measurement files.")
    gpu_compare.add_argument("before")
    gpu_compare.add_argument("after")
    usb = command("usb", "Windows administrator terminal. Install or update NVUNLOCK on a USB drive.")
    usb.add_argument("--setup", choices=("minimal", "standard"), default="minimal",
                     help="New USB: boot files only (default) or the standard package layout.")
    usb.add_argument("action", choices=("new", "update"), help=(
        "new erases the entire selected USB drive and installs Ventoy and NVUNLOCK. "
        "update refreshes NVUNLOCK files on a compatible drive without formatting. "
        "Both require an interactive device confirmation."
    ))
    from headless import ACTIONS
    local = command("manage", "Open the target maintenance menu in this terminal without Studio.")
    def maintenance_args(parser):
        parser.add_argument("--action",choices=ACTIONS)
        parser.add_argument("--selection",help="Ordered comma-separated IDs for --action install")
        parser.add_argument("--mode",choices=library_plan.MODES,default="fill")
        parser.add_argument("--hold",action="store_true",help=argparse.SUPPRESS)
    maintenance_args(local)
    for name in ("remote-info", "remote-mcp", "remote-manage"):
        remote = command(name, "Open an interactive maintenance terminal on a verified SSH host. The target CLI must be on PATH." if name=="remote-manage" else "Use a verified SSH host for inventory or a remote MCP session.")
        remote.add_argument("host")
        remote.add_argument("--system", choices=("Windows", "Linux"), required=True)
        remote.add_argument("--fleet", action="store_true")
        if name == "remote-manage":
            maintenance_args(remote)
            remote.add_argument("--tmux",action="store_true",help="Attach or resume a Linux tmux menu")
        if name == "remote-info":
            remote.add_argument("--diagnose", action="store_true")
    command("perf", "Report Python and runtime capabilities.")
    command("bench", "Benchmark default configuration and JSON handling.")
    command("model-list", "List models available through the local AI Suite service.")
    for name, action in (
        ("model-answer", "Send a prompt"),
        ("model-summary", "Send text for summarization"),
    ):
        command(name, action + " to the local AI Suite service.").add_argument(
            "text", help="Use - to read standard input"
        )
    command("commands", "List CLI commands and matching MCP tools.")
    command("capabilities", "Show the version, platform and available tools.")
    command("ui-routes", "List navigation targets in Studio.")
    command("schema", "Show the input schema for one or all MCP tools.").add_argument(
        "name", nargs="?"
    )
    invoke = command("call", "Call a tool that does not require an active Studio session.")
    invoke.add_argument("name", help="Tool name")
    invoke.add_argument(
        "arguments", nargs="?", default="{}", help="JSON object containing tool arguments"
    )
    command("mcp-config", "Print a local MCP client configuration.")
    command("mcp", "Run the MCP server over standard input and output.")
    command("gui", "Open Windows Studio.")
    return p


def main(argv=None):
    p = parser()
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--mcp"]:
        args = ["mcp"]
    a = p.parse_args(args)
    if a.cmd == "usb":
        import headless_media

        return headless_media.usb_command(a.action, setup=a.setup)
    if a.cmd in ("manage","remote-manage"):
        import headless, remote_pc, subprocess
        try:
            if a.selection is not None and a.action!="install":
                raise ValueError("--selection requires --action install")
            if a.cmd=="manage":
                import library_guide
                library_guide.DESKTOP = a.hold
                result=headless.main(a.action,a.selection,a.mode)
            else:
                result=subprocess.call(remote_pc.manage_command(a.host,a.system,a.fleet,a.action,a.tmux,a.selection,a.mode))
            if a.hold and sys.stdin.isatty():
                input("Press Enter to close.")
            return result
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            p.error(str(exc))
    if a.cmd in ("remote-info","remote-mcp","gpu-compare","diagnose"):
        import json, subprocess, remote_pc
        try:
            if a.cmd == "remote-mcp":
                return subprocess.call(remote_pc.endpoint(a.host,a.system,a.fleet,service=True))
            if a.cmd == "remote-info":
                result = remote_pc.inspect(a.host,a.system,a.fleet,a.diagnose)
            elif a.cmd == "gpu-compare":
                import gpu_bench
                result = gpu_bench.compare(gpu_bench.read(a.before),gpu_bench.read(a.after))
            else:
                if sys.platform != "win32":
                    raise ValueError("SSDiag requires Windows")
                import host_diagnostics
                verdict, cards = host_diagnostics.probe()
                result = {"verdict": verdict, "gpus": cards}
            print(json.dumps(result, indent=2))
            return 0
        except (OSError, ValueError, subprocess.SubprocessError, RecursionError) as exc:
            p.error(str(exc))
    if a.cmd=="mod-plan":
        import json,library_plan
        try:
            print(json.dumps(library_plan.plan(a.selection,a.system,a.vendor,a.generation,a.mode),indent=2))
        except ValueError as exc:
            p.error(str(exc))
        return 0
    if a.cmd == "mod-library":
        import json, mod_library
        try:
            result = mod_library.search(a.query,a.vendor,a.kind,a.risk,a.system,a.offset,a.limit,a.installable)
        except (OSError,ValueError) as exc:
            p.error(str(exc))
        print(json.dumps(result,indent=2))
        return 0
    if a.cmd == "gpu-mods":
        import json
        import gpu_mods
        target = dict(vendor=a.vendor, generation=a.generation, system=a.system, mods=a.mods)
        try:
            result = gpu_mods.export(a.export, **target) if a.export else gpu_mods.plan(**target)
        except (OSError, ValueError) as exc:
            p.error(str(exc))
        print(json.dumps(result, indent=2))
        return 0
    if a.cmd in ("diagnostic-history", "diagnostic-compare"):
        import json, mcp_server

        print(json.dumps(mcp_server.call(a.cmd.replace("-", "_"), {})))
        return 0
    if a.cmd == "mcp":
        import mcp_server

        return mcp_server.main()
    if a.cmd in ("model-answer", "model-summary", "model-list"):
        import mcp_server, json

        payload = (
            {}
            if a.cmd == "model-list"
            else {"text": sys.stdin.read(32001) if a.text == "-" else a.text}
        )
        try:
            print(json.dumps(mcp_server.call(a.cmd.replace("-", "_"), payload), ensure_ascii=False))
        except ValueError as exc:
            p.error(str(exc))
        return 0
    if a.cmd in ("commands", "schema", "call", "mcp-config", "capabilities", "ui-routes"):
        import json
        import mcp_server as server
        from pathlib import Path

        try:
            if a.cmd == "commands":
                out = [
                    {
                        "command": key.replace("_", "-"),
                        "mcp": key,
                        "via": "mcp" if key in server.CONTROL else "call",
                    }
                    for key in server.BY_NAME
                ]
            elif a.cmd == "schema":
                out = server.BY_NAME[a.name.replace("-", "_")] if a.name else server.TOOLS
            elif a.cmd == "mcp-config":
                prefix = [] if getattr(sys, "frozen", False) else [str(Path(__file__).resolve())]
                out = {
                    "mcpServers": {
                        "nvunlock": {"command": sys.executable, "args": prefix + ["mcp"]}
                    }
                }
            else:
                name = (a.name if a.cmd == "call" else a.cmd).replace("-", "_")
                if name in server.CONTROL:
                    p.error("Session tools need a persistent connection. Run mcp.")
                out = server.call(name, json.loads(a.arguments) if a.cmd == "call" else {})
        except (KeyError, TypeError, ValueError) as exc:
            p.error(str(exc))
        print(json.dumps(out, ensure_ascii=True, indent=2))
        return 0
    m = _model()
    if a.cmd == "list":
        st = m.defaults()
        for o in m.OPTIONS:
            print(
                f"{'ACTIVE' if st['enabled'][o['key']] else 'OFF':6} [{m.os_label(o['key'])}] {o['key']}: {o['label']}"
            )
    elif a.cmd == "defaults":
        print(perf.fast_dumps(m.defaults(), indent=2))
    elif a.cmd == "gpu-config":
        import gpu_config, json
        from catalog import read

        c = gpu_config.resolve(dev=a.dev, sub=a.sub, name=a.name, models=read("models.json"))
        print(gpu_config.render(c))
        print(json.dumps(c, indent=2, ensure_ascii=False))
    elif a.cmd == "tx-ini":
        import gpu_config
        from catalog import read

        dev = (
            gpu_config.resolve(dev=a.dev, sub=a.sub, models=read("models.json")) if a.dev else None
        )
        print(m.render_tx_ini(a.letter, m.defaults(), a.pass_no, device=dev), end="")
    elif a.cmd == "ventoy-cfg":
        print(m.render_ventoy_cfg(a.letter, m.defaults(), linux_detected=a.linux), end="")
    elif a.cmd == "partition-plan":
        import partitions

        try:
            print(partitions.render(a.total_gib, {"enabled": a.ntfs, "gib": a.ntfs_gib}, setup=a.setup))
        except ValueError as exc:
            p.error(str(exc))
    elif a.cmd == "registry-plan":
        for r in m.registry_plan(m.defaults()):
            print(" | ".join(map(str, r)))
    elif a.cmd == "perf":
        print(perf.fast_dumps(perf.startup_report(), indent=2))
    elif a.cmd == "bench":
        print(
            perf.fast_dumps(
                {
                    "defaults": perf.benchmark(m.defaults),
                    "json": perf.benchmark(lambda: perf.fast_dumps(m.defaults())),
                    "backend": perf.json_backend(),
                },
                indent=2,
            )
        )
    elif a.cmd == "search":
        idx = perf.SearchIndex(
            [{"key": o["key"], "name": o["label"], "os": m.os_label(o["key"])} for o in m.OPTIONS]
        )
        for o in idx.search(a.query):
            print(o["key"], o["name"])
    elif a.cmd == "matrix":
        import mod_matrix

        st = m.defaults()
        en = {k for k, v in st["enabled"].items() if v}
        print(mod_matrix.render_matrix(mod_matrix.merge_plan(en, a.gpu)))
    elif a.cmd == "profiles":
        import profile_store

        print("\n".join(profile_store.list_profiles()) or "No profiles")
    elif a.cmd == "gui":
        import Studio

        return Studio.main() if hasattr(Studio, "main") else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
