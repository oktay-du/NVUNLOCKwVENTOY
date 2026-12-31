"""Session-only control of a running Studio. JSON over one loopback connection."""

import json
import math
import re
import secrets
import select
import socket
import threading

MAX_PACKET = 262144
REGISTRY = ("Rtd3", "GameMode", "Hags", "Mmcss", "CpuPriority", "RebarCheck",
            "PowerThrottling", "Sharpen", "CacheRisky", "Tdr", "Mpo")
FLAG = {"type": "boolean"}
ID = {"type": "string", "pattern": "^[A-Fa-f0-9]{4}$"}
SUB = {"type": "string", "pattern": "^[A-Fa-f0-9]{8}$"}
PROFILE = {"type": "string", "pattern": r"^[\w][\w .()-]{0,79}$"}


def tool(name, description, props=None, required=(), write=False, destructive=False):
    return {
        "name": name, "description": description,
        "inputSchema": {"type": "object", "properties": props or {},
                        "required": list(required), "additionalProperties": False},
        "annotations": {"readOnlyHint": not write, "destructiveHint": destructive,
                        "openWorldHint": name == "studio_usb"},
    }


ROUTES = ("device", "categories", "packages", "settings", "review")
CONTROL_TOOLS = [
    tool("ui_current", "Return the visible tab of paired Studio."),
    tool("ui_navigate", "Open a Studio tab without executing a workflow.",
         {"route": {"type": "string", "enum": list(ROUTES)}}, ["route"], write=True),
    tool("ui_back", "Go back to the previous Studio tab.", write=True),
    tool("studio_pair", "Request a pairing code. The user must enter it in Studio settings. "
         "Never enter it on the user's behalf. Keep this MCP process alive.", write=True),
    tool("studio_status", "Check the link and read the paired Studio selection and settings."),
    tool("studio_configure", "Edit the current Studio project. Changes remain in memory until saved.",
         {"seconds": {"type": "integer", "minimum": 0, "maximum": 600},
          "preview": FLAG, "rescue": FLAG, "ntfs": FLAG,
          "ntfs_gib": {"type": "number", "minimum": 0, "maximum": 65536},
          "mods": {"type": "object", "additionalProperties": FLAG},
          "packages": {"type": "object", "additionalProperties": FLAG}}, write=True),
    tool("studio_gpu", "Select a supported GPU from the Studio catalog by PCI ID.",
         {"dev": ID, "sub": SUB}, ["dev"], write=True),
    tool("studio_profile", "List, load or save local Studio profiles. Saves use the AI- prefix.",
         {"operation": {"type": "string", "enum": ["list", "load", "save"]},
          "name": PROFILE}, ["operation"], write=True),
    tool("studio_registry", "Apply a built-in registry preset on this PC with backup and readback. "
         "Omit preset for all non-risky defaults. Requires a paired Studio.",
         {"preset": {"type": "string", "enum": list(REGISTRY)}}, write=True, destructive=True),
    tool("studio_usb", "Write the USB selected when paired. check reads only. boot updates the P3 "
         "tx.ini file and menu. update writes packages and profile. recreate ERASES THE ENTIRE "
         "SELECTED DISK including data partitions. Do not retry automatically.",
         {"operation": {"type": "string", "enum": ["check", "boot", "update", "recreate"]}},
         ["operation"], write=True, destructive=True),
    tool("studio_disconnect", "End this control session immediately.", write=True),
]
CONTROL = {item["name"]: item for item in CONTROL_TOOLS}


def validate_args(spec, args):
    schema = spec["inputSchema"]
    props = schema["properties"]
    if (not isinstance(args, dict) or args.keys() - props.keys()
            or not set(schema["required"]) <= args.keys()):
        raise ValueError("Unexpected or missing arguments")
    for key, value in args.items():
        rule = props[key]
        kind = rule["type"]
        if kind == "object":
            valid = (isinstance(value, dict) and len(value) <= 500 and
                     all(isinstance(k, str) and type(v) is bool for k, v in value.items()))
        elif kind == "boolean":
            valid = type(value) is bool
        elif kind == "string":
            valid = (isinstance(value, str) and rule.get("minLength", 0) <= len(value) <= rule.get("maxLength", 256) and
                     ("pattern" not in rule or re.fullmatch(rule["pattern"], value)))
        else:
            valid = (type(value) in ((int,) if kind == "integer" else (int, float))
                     and math.isfinite(value)
                     and rule.get("minimum", 0) <= value <= rule.get("maximum", 1048576))
        if not valid or ("enum" in rule and value not in rule["enum"]):
            raise ValueError("Invalid argument: " + key)


def send_packet(conn, obj):
    packet = json.dumps(obj, allow_nan=False).encode("utf-8") + b"\n"
    if len(packet) > MAX_PACKET:
        raise ValueError("Packet too large")
    conn.sendall(packet)


def receive(conn):
    data = bytearray()
    while not data.endswith(b"\n"):
        block = conn.recv(8192)
        if not block or len(data) + len(block) > MAX_PACKET:
            raise ConnectionError("Studio connection lost or invalid")
        data.extend(block)
    return json.loads(data)


class StudioLink:
    """The unprivileged MCP side listens. Studio never opens a listening socket."""

    def __init__(self):
        self.conn = self.listener = None

    def close(self):
        for endpoint in (self.conn, self.listener):
            if endpoint:
                endpoint.close()
        self.conn = self.listener = None

    def pair(self):
        if self.conn:
            raise ValueError("Already paired. Disconnect before pairing again.")
        self.close()
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(120)
        self.listener = listener
        proof = f"{secrets.randbelow(1000000):06d}"
        code = f"{listener.getsockname()[1]}-{proof}"

        def accept():
            try:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(4)
                    send_packet(conn, {"proof": proof})
                    if receive(conn) == {"paired": True} and self.listener is listener:
                        self.conn = conn.dup()
                        self.conn.settimeout(3600)
            except (OSError, ValueError):
                pass
            finally:
                listener.close()
                if self.listener is listener:
                    self.listener = None

        threading.Thread(target=accept, daemon=True).start()
        return {"code": code, "expires_in_seconds": 120,
                "instruction": "In Studio tab 4 select Full control and enter this code once."}

    def call(self, name, args):
        validate_args(CONTROL[name], args)
        if name == "studio_pair":
            return self.pair()
        if name == "studio_disconnect":
            self.close()
            return {"paired": False}
        if not self.conn:
            if name == "studio_status":
                return {"paired": False, "pending": self.listener is not None}
            raise ValueError("Full control is off. Request studio_pair first.")
        try:
            send_packet(self.conn, {"name": name, "arguments": args})
            response = receive(self.conn)
        except (OSError, ValueError) as exc:
            self.close()
            raise ValueError("Session ended. Check Studio before retrying any write.") from exc
        if "error" in response:
            raise ValueError(response["error"])
        return response["result"]


def connect(code):
    match = re.fullmatch(r"(\d{4,5})-(\d{6})", code.strip())
    if not match or not 1024 <= int(match[1]) <= 65535:
        raise ValueError("Invalid pairing code")
    conn = socket.create_connection(("127.0.0.1", int(match[1])), timeout=3)
    try:
        if receive(conn) != {"proof": match[2]}:
            raise ValueError("Wrong pairing code")
        send_packet(conn, {"paired": True})
        return conn
    except Exception:
        conn.close()
        raise


class Session:
    def __init__(self):
        self.conn = self.disk = None

    def stop(self):
        if self.conn:
            self.conn.close()
        self.conn = self.disk = None

    def start(self, code, disk):
        self.stop()
        self.conn = connect(code)
        self.disk = disk

    def require_disk(self, selected, live):
        if not self.conn or not self.disk or selected != self.disk or selected not in live:
            raise ValueError("USB selection changed or missing. Pair again.")

    def poll(self, dispatch):
        conn = self.conn
        if not conn or not select.select([conn], [], [], 0)[0]:
            return
        request = receive(conn)
        name = request["name"]
        args = request["arguments"]
        validate_args(CONTROL[name], args)
        try:
            reply = {"result": dispatch(name, args)}
        except Exception as exc:
            reply = {"error": str(exc)[:500]}
        if conn is self.conn:
            send_packet(conn, reply)


def configure(state, cfg, changes):
    import device_profile
    import settings_model as model

    for key, desired in changes.items():
        if key not in model.BY_KEY:
            raise ValueError("Unknown setting: " + key)
        if cfg["rc7"] and key in device_profile.RC7_SUPERSEDED and desired:
            raise ValueError("Conflicts with rc7: " + key)
        if state["enabled"][key] != desired:
            state = model.apply_toggle(
                state, key, desired, model.required_confirmations(key, desired))
    return model.validate(state)


def boot_only(identity, cfg, state):
    """Write only the current boot menu and P3 Windows configuration, never P2."""
    from pathlib import Path

    import profiles
    import settings_model
    from usb_target import read_target
    import rc7_assets as rc

    if not cfg["rc7"] or not cfg["device_exact"]:
        raise ValueError("An exact supported PCI device is required")
    import copy
    state = copy.deepcopy(state)
    live = read_target(identity)
    state=rc.single_state(state)
    letter = "D" if cfg["route"] == "tu10x" else "E"
    p1 = Path(live["p1Letter"] + ":\\")
    p3 = Path(live["nvLetter"] + ":\\")
    if not rc.verified(profiles.safe(p3,rc.VENTOY),rc.EFI_SHA) or profiles.safe(p3,rc.DIRECT).exists():
        raise ValueError("Use Studio file update to migrate the old layout before MCP boot edits.")
    for marker in ("chain-target.txt", "chain-target-disk.txt"):
        if (p3 / marker).exists() or (p1 / marker).exists():
            raise ValueError("Conflicting chain marker")
    grub = profiles.safe(p1,profiles.GRUB)
    if not profiles.managed_menu(grub):
        raise ValueError("Unmanaged boot menu")
    plan=json.loads(profiles.safe(p1,profiles.PLAN).read_bytes())
    extra=""
    if plan.get("rescue"):
        from recovery import verify_pe, RESCUE_MENU, PE
        verify_pe(p1)
        extra=RESCUE_MENU.replace("@SIZE@",str(profiles.safe(p1,PE).stat().st_size))
    menu=profiles.boot_menu(settings_model.render_ventoy_cfg(letter,state),plan["boot"],
                            plan["seconds"],plan.get("checks",[]),extra)
    files={profiles.GRUB:(grub,menu.encode()),
           "P3/tx.ini":(profiles.safe(p3,"tx.ini"),settings_model.render_tx_ini(letter,state,2,device=cfg).encode())}
    def guard():
        if identity not in profiles.disks() or read_target(identity)!=live:
            raise ValueError("USB changed")
    count=sum(path.read_bytes()!=data for path,data in files.values())
    profiles.commit_files(p1,files,guard)
    return {"changed":count,"verified":True,"boot_tested":False}
