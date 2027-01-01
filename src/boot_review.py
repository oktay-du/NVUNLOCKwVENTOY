"""Read-only UEFI report. No changes to BCD, NVRAM or the Windows ESP."""

from ui_language import tr
import os
import subprocess
from pathlib import Path

GUIDE = """Keeping Windows available

1. Back up your files. Keep independent Windows recovery media and your BitLocker recovery key available offline.
2. Keep the additional loader on its own partition. Preserve Windows Boot Manager and the original Windows EFI files.
3. Try the one-time UEFI boot menu first. BootNext selects one attempt. A stalled loader may still require manual recovery.
4. Keep Windows Boot Manager available as a separate firmware option. A firmware change can prompt for a recovery key.
5. To return to Windows, choose Windows Boot Manager in the firmware menu. If it is missing, use Windows recovery media and Startup Repair.
6. Check the order after Windows upgrades. BCDBoot can move Windows to the first position. Its /p option preserves the position of an existing entry. Studio does not run BCDBoot here.

Compare the current firmware report with a local reference. Different languages and connected devices can also change the output."""

def read_firmware():
    if os.name != "nt":
        return ""
    cmd = Path(os.environ["SystemRoot"]) / "System32" / "bcdedit.exe"
    try:
        p = subprocess.run(
            [str(cmd), "/enum", "firmware", "/v"],
            capture_output=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    if p.returncode or not p.stdout or len(p.stdout) > 256 * 1024:
        return ""
    return p.stdout.decode("oem", errors="replace").replace("\r\n", "\n").strip()


def compare(current, baseline):
    if not current:
        return "Firmware records could not be read."
    if not baseline:
        status = "No reference has been stored yet."
    elif baseline == current:
        status = "Entries match the reference."
    else:
        status = "Detected change. Check UEFI order and Windows record."
    result = status + "\n\nCurrent firmware records\n" + current
    if baseline and baseline != current:
        result += "\n\nGespeicherte Reference\n" + baseline
    return result


def show(parent, layout_text, current):
    from tkinter import messagebox

    from host_diagnostics import HOME
    from scroll_dialog import ask_scroll, show_scroll

    dest = HOME / "Private" / "firmware-reference.txt"
    try:
        prior = dest.read_text(encoding="utf8") if dest.exists() else ""
        report = layout_text + "\n\n" + GUIDE + "\n\n" + compare(current, prior)
        if not current or prior == current:
            return show_scroll(parent, "Windows-SSD · Start and return", report)
        if ask_scroll(
            parent,
            "Windows-SSD · Start and return",
            report + "\n\nLokale Text reference under " + str(dest),
            yes="Store reference",
            no="Close",
        ):
            if prior and not messagebox.askyesno(
                tr("Replace reference"),
                tr("Replace previous comparison status?"),
                default="no",
                parent=parent,
            ):
                return
            dest.parent.mkdir(parents=True, exist_ok=True)
            from tempfile import NamedTemporaryFile

            with NamedTemporaryFile(
                dir=dest.parent, mode="w", encoding="utf8", delete=False
            ) as temp:
                temp.write(current)
            os.replace(temp.name, dest)
    except (OSError, UnicodeError) as exc:
        messagebox.showwarning(tr("Starting comparison"), str(exc), parent=parent)
