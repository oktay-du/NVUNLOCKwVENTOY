"""One-shot Windows UEFI handoff. Never change BootOrder or any existing boot option."""

import ctypes
import json
import os
import re
import secrets
import struct
from contextlib import contextmanager
from ctypes import wintypes as w
from uuid import UUID

from profiles import once
from rc7_assets import VENTOY, WINDOWS

VARIABLES = "{8be4df61-93ca-11d2-aa0d-00e098032b8c}"
LABEL = "NVUNLOCK one-time "
PATH = "\\" + VENTOY.replace("/", "\\")
LINUX = "EFI/NVUNLOCK/LINUX.EFI"
WORD = struct.Struct("<H")


class Privilege(ctypes.Structure):
    _fields_ = [("count", w.DWORD), ("low", w.DWORD), ("high", w.LONG), ("attributes", w.DWORD)]


@contextmanager
def firmware():
    """Temporarily enable the documented Windows firmware privilege for an admin."""
    if os.name != "nt":
        raise OSError("Windows required with UEFI.")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    get = k.GetFirmwareEnvironmentVariableExW
    put = k.SetFirmwareEnvironmentVariableExW
    get.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
    get.restype = w.DWORD
    put.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPVOID, w.DWORD, w.DWORD]
    put.restype = w.BOOL
    k.GetCurrentProcess.restype = w.HANDLE
    k.CloseHandle.argtypes = [w.HANDLE]
    a.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    a.LookupPrivilegeValueW.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPVOID]
    adjust = a.AdjustTokenPrivileges
    adjust.argtypes = [
        w.HANDLE,
        w.BOOL,
        ctypes.POINTER(Privilege),
        w.DWORD,
        ctypes.POINTER(Privilege),
        w.LPVOID,
    ]

    class Variables:
        def read(self, name):
            buf = ctypes.create_string_buffer(65536)
            attr = w.DWORD()
            n = get(name, VARIABLES, buf, len(buf), ctypes.byref(attr))
            if not n:
                err = ctypes.get_last_error()
                if err == 203:
                    return None
                raise ctypes.WinError(err)
            return buf.raw[:n]

        def set_checked(self, name, value, expected):
            if not re.fullmatch(r"Boot(?:Next|F[0-9A-F]{3})", name):
                raise ValueError("Protected firmware variable.")
            if self.read(name) != expected:
                raise ValueError("Firmware entry has since been changed.")
            buf = ctypes.create_string_buffer(value) if value is not None else None
            if not put(name, VARIABLES, buf, len(value or b""), 7 if value else 0):
                raise ctypes.WinError(ctypes.get_last_error())
            if self.read(name) != value:
                raise OSError("UEFI read-back error in case of " + name)

    token = w.HANDLE()
    if not a.OpenProcessToken(k.GetCurrentProcess(), 0x28, ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        privilege = Privilege(1, 0, 0, 2)
        previous = Privilege()
        length = w.DWORD()
        if not a.LookupPrivilegeValueW(
            None, "SeSystemEnvironmentPrivilege", ctypes.byref(privilege, Privilege.low.offset)
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        ctypes.set_last_error(0)
        if (
            not adjust(
                token,
                False,
                ctypes.byref(privilege),
                ctypes.sizeof(previous),
                ctypes.byref(previous),
                ctypes.byref(length),
            )
            or ctypes.get_last_error()
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield Variables()
        finally:
            if previous.count and not adjust(token, False, ctypes.byref(previous), 0, None, None):
                raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(token)


def option(volume, nonce, maintenance=False):
    """EFI_LOAD_OPTION with a GPT HD() short-form path, File() and End Entire."""
    sector = volume["sector"]
    if (
        sector not in (512, 4096)
        or not 1 <= volume["index"] <= 128
        or volume["size"] != 512 * 1024**2
        or volume["offset"] < 1024**2
        or volume["offset"] % sector
        or not UUID(volume["guid"]).int
        or not re.fullmatch("[0-9a-f]{16}", nonce)
    ):
        raise ValueError("Invalid one-off starting target.")
    hd = struct.pack(
        "<BBHIQQ16sBB",
        4,
        1,
        42,
        volume["index"],
        volume["offset"] // sector,
        volume["size"] // sector,
        UUID(volume["guid"]).bytes_le,
        2,
        2,
    )
    path = "\\" + LINUX.replace("/", "\\") if maintenance else PATH
    fn = (path + "\0").encode("utf-16le")
    nodes = hd + struct.pack("<BBH", 4, 4, 4 + len(fn)) + fn + b"\x7f\xff\x04\x00"
    return struct.pack("<IH", 1, len(nodes)) + (LABEL + nonce + "\0").encode("utf-16le") + nodes


def boot_order(fw):
    raw = fw.read("BootOrder")
    if not raw or len(raw) % 2:
        raise ValueError("UEFI order not readable.")
    return tuple(n for (n,) in WORD.iter_unpack(raw))


def preflight(fw, esp):
    order = boot_order(fw)
    if fw.read("BootNext") is not None:
        raise ValueError("A different start is already planned, and it remains unchanged.")
    if not any(matches_windows(fw.read(f"Boot{entry:04X}"), esp) for entry in order):
        raise ValueError(
            "No active Windows Boot Manager with matching EFI identifier and original path."
        )
    return order


def matches_windows(first, esp):
    if not first or len(first) < 10 or not first[0] & 1:
        return False
    length = WORD.unpack_from(first, 4)[0]
    pos = 6
    while pos + 2 <= len(first) and first[pos : pos + 2] != bytes(2):
        pos += 2
    nodes = first[pos + 2 : pos + 2 + length]
    if len(nodes) != length:
        return False
    matched = False
    while len(nodes) >= 4:
        kind, sub, n = struct.unpack_from("<BBH", nodes)
        if not 4 <= n <= len(nodes):
            break
        node, nodes = nodes[:n], nodes[n:]
        if (kind, sub) == (4, 1):
            matched = n == 42 and node[40:] == b"\x02\x02" and node[24:40] == UUID(esp).bytes_le
        if (kind, sub) == (4, 4) and matched and nodes == b"\x7f\xff\x04\x00":
            if node[4:].decode("utf-16le").lower() == WINDOWS.lower() + "\0":
                return True
    return False


def record(path):
    if path.is_symlink() or path.stat().st_size > 4096:
        raise ValueError("Invalid single-start document.")
    r = json.loads(path.read_bytes(), object_pairs_hook=once)
    if type(r["slot"]) != int or not 0xF000 <= r["slot"] < 0xFFFF:
        raise ValueError("Invalid temporary UEFI slot.")
    return r["slot"], option(r["volume"], r["nonce"], r.get("maintenance") is True)


def cancel(fw, path):
    slot, payload = record(path)
    key = f"Boot{slot:04X}"
    entry = fw.read(key)
    pending = fw.read("BootNext")
    if entry not in (None, payload) or slot in boot_order(fw):
        raise ValueError("UEFI entry is no longer unique to Studio. Nothing away.")
    if pending == WORD.pack(slot):
        if entry != payload:
            raise ValueError("One-time goal missing. Check UEFI.")
        fw.set_checked("BootNext", None, pending)
    if entry is not None:
        if fw.read("BootNext") == WORD.pack(slot) or slot in boot_order(fw):
            raise ValueError("Objective still used remains.")
        fw.set_checked(key, None, payload)
    path.unlink()
    return (
        "One-time start reversed."
        if pending == WORD.pack(slot)
        else "One-time start no longer earmarked. document corrected."
    )


def schedule(fw, path, volume, esp, maintenance=False):
    if path.exists():
        raise ValueError("Check existing one-time start first.")
    before = preflight(fw, esp)
    if UUID(volume["guid"]) == UUID(esp):
        raise ValueError("Windows EFI remains excluded.")
    nonce = secrets.token_hex(8)
    details = {k: volume[k] for k in ("guid", "offset", "size", "sector", "index")}
    payload = option(details, nonce, maintenance)
    for _ in range(32):
        slot = 0xF000 + secrets.randbelow(4095)
        key = f"Boot{slot:04X}"
        if slot not in before and fw.read(key) is None:
            break
    else:
        raise ValueError("No free temporary UEFI slot found.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(json.dumps(dict(slot=slot, nonce=nonce, volume=details, maintenance=maintenance)).encode())
        f.flush()
        os.fsync(f.fileno())
    try:
        fw.set_checked(key, payload, None)
        if preflight(fw, esp) != before or fw.read(key) != payload:
            raise ValueError("UEFI records modified.")
        fw.set_checked("BootNext", WORD.pack(slot), None)
        if boot_order(fw) != before or fw.read(key) != payload:
            raise ValueError("Firmware has changed the order.")
    except Exception as exc:
        try:
            cancel(fw, path)
        except Exception as failure:
            raise RuntimeError(
                f"UEFI status unclear. Keep document and check withdrawal. {failure}"
            ) from exc
        raise
    return key
