"""The seven USB topics in the Studio help window."""
from ui_language import tr
PAGES = [
    ("Boot target", "Ventoy boot partition · P2",
     "VTOYEFI\n└─ EFI/BOOT/\n   ├─ BOOTX64.EFI\n   └─ grubx64.efi  (Depending on installation)",
     "Select the Ventoy start partition in UEFI. Ventoy manages P2. Studio checks the path and GPT ID. The menu launches Windows directly, via NVUNLOCK or opens the ISO selection."),
    ("First start", "NVUNLOCK · P3",
     "NVUNLOCK  (FAT32, 512 MiB)\n├─ EFI/NVUNLOCK/BOOTX64.EFI\n├─ tx.ini\n├─ ssdiag.exe\n└─ loader.log  (If applicable)",
     "Windows with mods starts NVUNLOCK from P3 on the same disk. The target in tx.ini points to Windows Boot Manager. An old log may describe a previous configuration."),
    ("Files", "Ventoy · P1",
     "Data  (exFAT or NTFS)\n├─ Programs/\n├─ Profiles/selection.json\n├─ ventoy/ventoy.json\n"
     "├─ ventoy/ventoy_grub.cfg\n├─ Target-PC.txt\n└─ YUMI/",
     "P1 contains the menu, profiles and packages. Target-PC.txt lists the commands to run on the target computer. Copying a package does not install it."),
    ("Rescue", "Key 9 and GPU Originals",
     "Ventoy\n├─ BIOS/Tools/nvflash64.exe\n├─ BIOS/Tools/amdvbflash.exe\n├─ BIOS/Original/\n"
     "├─ YUMI/Rescue/Rescue.iso\n└─ Backup/Windows-EFI/  (optional)",
     "Press 9 once at the first boot menu to open a prepared WinPE image. Enable recovery in Packages. Use a local boot target and a timeout of at least three seconds. Register the exact original ROM for the board before copying files. An EFI backup alone cannot restore Windows."),
    ("Images", "ISO and VHDX",
     "Ventoy\n└─ YUMI/\n   ├─ ISO/\n   └─ Rescue/",
     "Ventoy scans /YUMI on P1. Place ISO files in its ISO folder and choose the default image in Device & USB. Recovery requires a local operating system as the default target."),
    ("Update", "Update or recreate files",
     "1   Select device and USB\n2   Checking categories\n3   Choose packages and rescue\n"
     "4   Checking settings\n5   Confirm goal and write mode",
     "Update replaces selected files while preserving partitions. Keep Data moves existing partitions and requires a verified external backup. New installation can erase the entire drive, including DATA. Check the target disk before confirming."),
    ("Data", "Optional data partition · P4",
     "P1   Ventoy       exFAT\nP2   VTOYEFI      FAT\nP3   NVUNLOCK     FAT32\nP4   DATA        NTFS  (optional)",
     "The space allocated to DATA is subtracted from P1. An update preserves P4. Use F2 in Ventoy to browse files on this partition."),
]


def page_text(i):
    return "\n\n".join(PAGES[i][1:])


def all_text():
    return "\n\n".join(page_text(i) for i in range(len(PAGES)))


def open_help(root):
    import tkinter as tk
    from tkinter import ttk

    from studio_ui import review_text

    win = tk.Toplevel(root)
    win.title(tr("Folder and boot structure"))
    win.geometry(f"{min(810, root.winfo_screenwidth()-60)}x{min(520, root.winfo_screenheight()-100)}")
    win.transient(root)
    frame = ttk.Frame(win, padding=18)
    frame.pack(fill="both", expand=True)
    row = ttk.Frame(frame)
    row.pack(fill="x", pady=(0, 12))
    topics = ttk.Combobox(row, values=[f"{i}   {x[0]}" for i, x in enumerate(PAGES, 1)],
                          state="readonly", width=23)
    topics.pack(side="left")
    text = review_text(frame)
    text.tag_configure("diagram", font=("Consolas", 11), foreground="#c7dcf8")

    def select(i):
        topics.current(i)
        _, title, diagram, note = PAGES[i]
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("end", title + "\n\n", "heading")
        text.insert("end", diagram + "\n\n", "diagram")
        text.insert("end", note)
        text.configure(state="disabled")
        text.yview_moveto(0)
        prev.configure(state="normal" if i else "disabled")
        following.configure(state="normal" if i + 1 < len(PAGES) else "disabled")

    prev = ttk.Button(row, text=tr("Back"), command=lambda: select(topics.current() - 1))
    prev.pack(side="left", padx=6)
    following = ttk.Button(row, text=tr("Next"), command=lambda: select(topics.current() + 1))
    following.pack(side="left")
    ttk.Button(row, text=tr("Close"), command=win.destroy).pack(side="right")
    topics.bind("<<ComboboxSelected>>", lambda e: select(topics.current()))
    win.bind("<Escape>", lambda e: win.destroy())
    select(0)
    topics.focus_set()
    return win
