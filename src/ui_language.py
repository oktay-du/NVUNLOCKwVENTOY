"""Display translations. Commands, profiles, paths and MCP messages stay in English."""
import json
import os
from functools import lru_cache
from pathlib import Path

LANGUAGES = ("en", "de", "tr", "ar", "fa")
ROOT = Path(__file__).resolve().parent / "locales"
PREF = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NVUNLOCKwVENTOY" / "language.txt"


def selected():
    code = os.getenv("NVUNLOCK_LANG", "")
    if not code:
        try:
            code = PREF.read_text("ascii").strip()
        except (OSError, UnicodeError):
            pass
    return code if code in LANGUAGES else "en"


@lru_cache(maxsize=6)
def translations(language):
    if language not in LANGUAGES or language == "en":
        return {}
    try:
        return json.loads((ROOT / (language + ".json")).read_text("utf8"))
    except (OSError, ValueError):
        return {}


LANGUAGE = selected()


def tr(text):
    if LANGUAGE == "en" or not isinstance(text, str):
        return text
    table = translations(LANGUAGE)
    if isinstance(table.get(text), str):
        return table[text]
    key = text.strip(" \n\t.…")
    if isinstance(table.get(key), str):
        return text.replace(key, table[key], 1)
    number, gap, title = text.partition("   ")
    if gap and number.isdigit() and isinstance(table.get(title), str):
        return number + gap + table[title]
    return text


def language_menu(parent):
    import tkinter as tk
    from tkinter import messagebox

    menu = tk.Menu(parent, tearoff=False)
    current = tk.StringVar(parent, LANGUAGE)
    menu.preference = current

    def save():
        try:
            PREF.parent.mkdir(parents=True, exist_ok=True)
            PREF.write_text(current.get(), encoding="ascii")
        except OSError as exc:
            messagebox.showerror("Language", str(exc), parent=parent.winfo_toplevel())
            return
        messagebox.showinfo("Language", tr("Reopen Studio to use the selected language."), parent=parent.winfo_toplevel())

    for code in LANGUAGES:
        if code == "fa" and len(translations(code)) < 20:
            continue
        name = translations(code).get("language_name", "English" if code == "en" else code)
        menu.add_radiobutton(label=name, value=code, variable=current, command=save)
    parent.add_cascade(label=tr("Language"), menu=menu)


def normalize_legacy_settings(settings):
    """Translate only known option values on profile import. Never rewrite paths or user commands."""
    if not isinstance(settings, dict):
        return settings
    from copy import deepcopy
    settings = deepcopy(settings)
    config = settings.get("config")
    if isinstance(config, dict):
        options = config.get("unlocker_pass1")
        if isinstance(options, dict):
            for key in ("acpi_patch","gpc_unlock","tpc_unlock","rebar_arm"):
                if options.get(key) == translations("de").get("legacy_off", "off"):
                    options[key] = "off"
    return settings
