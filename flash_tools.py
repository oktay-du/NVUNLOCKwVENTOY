"""Local vendor tools. Never run a program on discovery or copy."""
from ui_language import tr
from pathlib import Path
import ctypes
import hashlib
import os
import subprocess
import zipfile

TOOLS = {
    "NVIDIA": ("nvflash_5.867.zip", "nvflash64.exe",
               "e158da4a6f2138d2268452c6b5fa315c8fdebe827d9e556fa52e310c448c38d4",
               "c0620a7be0ffdad3782d9ddf238d1a19c31b587cbcfee7036819c8a50e2d89cd"),
    "AMD": ("amdvbflash_win_5.0.905.zip", "amdvbflash.exe",
            "bf4411a9eabbf9fea777e5f2f622fc68cef1c57b7a9c0dde0c312b1f55463e26",
            "1c77562989def3fbf7898afa72689dabfa7472f233a41fe063b59be85569a237"),
}
CACHE = Path(os.getenv("LOCALAPPDATA", Path.home())) / "NVUNLOCKwVENTOY/Private/FlashTools"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def standard(vendor, cache=CACHE):
    from profiles import write, safe
    archive, name, package_hash, image_hash = TOOLS[vendor]
    exe = safe(cache, name)
    if not exe.exists():
        file = safe(cache, archive)
        if not file.is_file():
            raise FileNotFoundError(str(file))
        if digest(file) != package_hash:
            raise ValueError("Unexpected archive hash: " + archive)
        with zipfile.ZipFile(file) as z:
            data = z.read(name)
        if hashlib.sha256(data).hexdigest() != image_hash:
            raise ValueError("Unexpected executable hash: " + name)
        write(exe, data)
    if digest(exe) != image_hash:
        raise ValueError("Unexpected tool hash: " + name)
    return exe


def arguments(vendor, operation, rom):
    if vendor not in TOOLS or operation not in ("read", "flash"):
        raise ValueError("Select NVIDIA or AMD")
    if vendor == "NVIDIA":
        return (["--save"] if operation == "read" else []) + [str(rom)]
    return ["-s" if operation == "read" else "-p", "0", str(rom)]


def split_args(line):
    if any(ch in line for ch in "\x00\r\n") or len(line)>4096:
        raise ValueError("Invalid argument line")
    shell = ctypes.WinDLL("shell32")
    count = ctypes.c_int()
    split = shell.CommandLineToArgvW
    split.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    split.restype = ctypes.POINTER(ctypes.c_wchar_p)
    ptr = split("tool.exe " + line, ctypes.byref(count))
    if not ptr:
        raise ValueError("Invalid arguments")
    try:
        return list(ptr[1:count.value])
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free.restype = ctypes.c_void_p
        free(ptr)


def review(parent, vendor, operation, rom, custom=None):
    from tkinter import messagebox, simpledialog
    path = Path(custom) if custom else standard(vendor)
    if not path.is_absolute() or not path.is_file() or path.suffix.lower() != ".exe":
        raise ValueError("Choose an executable")
    exe_hash = digest(path)
    rom_hash = digest(rom) if operation == "flash" else None
    default = subprocess.list2cmdline(arguments(vendor, operation, rom))
    class CommandDialog(simpledialog._QueryString):
        def buttonbox(self):
            from tkinter import ttk
            bar = ttk.Frame(self)
            ttk.Button(bar, text=tr("Default"), command=self.reset).pack(side="left")
            ttk.Button(bar, text=tr("Next"), command=self.ok).pack(side="left")
            ttk.Button(bar, text=tr("Cancel"), command=self.cancel).pack(side="left")
            self.bind("<Return>", self.ok)
            self.bind("<Escape>", self.cancel)
            bar.pack(pady=10)
        def reset(self):
            self.entry.delete(0, "end")
            self.entry.insert(0, default)
        def body(self, master):
            entry=super().body(master)
            entry.configure(width=88)
            return entry
    line = CommandDialog("Review command", f"{vendor} · {operation}\n{path}\nSHA256 {exe_hash}\n\n"
                         "Editing arguments or adopting them further.\n"
                         "The selected ROM file must be preserved.",
                         initialvalue=default, parent=parent).result
    if line is None:
        return None
    args = split_args(line)
    if args.count(str(rom)) != 1 or any(x.lower().endswith((".bin",".rom")) and x != str(rom) for x in args):
        raise ValueError("ROM target changed. Please re-select file.")
    if operation == "read" and args != arguments(vendor, operation, rom):
        raise ValueError("Read-out uses only the security command.")
    command = [str(path), *args]
    if not messagebox.askyesno("Start flashing?" if rom_hash else "Starting with security?",
            subprocess.list2cmdline(command) + ("\n\nROM SHA256 " + rom_hash +
            "\nWrong firmware can make the card unusable." if rom_hash else ""),
            default="no", parent=parent):
        return None
    if digest(path) != exe_hash or (rom_hash and digest(rom) != rom_hash):
        raise ValueError("File modified before launch")
    if not rom_hash and rom.exists():
        raise FileExistsError("The original is not overwritten.")
    return subprocess.run(command, cwd=path.parent, shell=False)
