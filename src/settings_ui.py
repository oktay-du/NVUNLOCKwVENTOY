"""Scrollable Studio settings with per-mod configuration and separate target OS scripts."""
from ui_language import tr
import tkinter as tk
from tkinter import ttk, messagebox

import settings_model as sm
from active_badge import make_toggle
from scrollframe import ScrollFrame
import fix_status as fx

CATEGORY_TITLES = {
    sm.STANDARD: "Default · Pre-selected",
    sm.OPTIONAL: "Optional · Pre-selected",
    sm.RISKY: "Risky · Double confirmation required",
}
UNLOCKERS = [
    ("rc7", "nv-uefi-unlocker rc7 (Standard, currently on)"),
    ("brightraider", "BrightRaider (Alternative, A/B-Test)"),
    ("zihao", "Zihao Desktop-Ada (Alternative, 4060 laptop excluded)"),
    ("ginzatech", "GinzaTech RTX 3090 FE (Alternative)"),
    ("aarvsn", "Aarvsn filter driver (Alternative)"),
]
RISKY_WHY = ("Yes, surely: They stay out because they hurt or are here "
             "Bring nothing - LargeSystemCache takes the local AI RAM, "
             "TdrDelay covers up real driver error, MPO changes out "
             "Overlay/HDR, Vix-Loader is experimental on Ada laptop, "
             "nvidia patch changes the driver library, Zagitta is "
             "unproven on Ada, firmware flash and VBIOS flash "
             "Make Hardware Unusable, Formatting Eliminates the Stick. "
             "The only way forward is with warning and double confirmation.")


class SettingsPage(ttk.Frame):
    def __init__(self, parent, state=None, on_change=None):
        super().__init__(parent, padding=10)
        self.state = sm.validate(state or sm.defaults())
        self.on_change = on_change or (lambda state: None)
        self.vars = {}
        self.config_vars = {}
        self.info = tk.StringVar(value=(
            "Windows gets PowerShell and Registry files, Linux a shell script. "
            "The changes are only applied when executed."))
        lbl = ttk.Label(self, textvariable=self.info, style="Notice.TLabel")
        lbl.pack(fill="x", pady=6)
        nav = ttk.Frame(self)
        nav.pack(fill="x", pady=4)
        self.scroll = ScrollFrame(self)
        self.scroll.pack(fill="both", expand=True)
        self.scroll.wrap_label(lbl, pad=40)
        inner = self.scroll.inner
        self.anchors = {}
        self._unlocker_section(inner)
        for category in (sm.STANDARD, sm.OPTIONAL, sm.RISKY):
            head = ttk.Label(inner, text=tr(CATEGORY_TITLES[category]),
                             style="Header.TLabel")
            head.pack(anchor="w", pady=(14, 4))
            self.anchors[category] = head
            if category == sm.RISKY:
                why = ttk.Label(inner, text=tr(RISKY_WHY), justify="left")
                why.pack(anchor="w", pady=(0, 6))
                self.scroll.wrap_label(why)
            for opt in sm.OPTIONS:
                # Driver mods only on the driver side (Yes/No, then
                # Mods), Do not double here in tab 4.
                if opt["category"] != category or opt["key"] in (
                        "alt_unlocker", "nvclean_preset",
                        "driver_generation_copy"):
                    continue
                self._mod_row(inner, opt)
        fix_head = ttk.Label(inner, text=tr("Fix / Status / Partitions"),
                             style="Header.TLabel")
        fix_head.pack(anchor="w", pady=(14, 4))
        self.anchors["fix"] = fix_head
        self.fix_text = tk.Text(inner, height=16, bg="#15282b",
                                fg="#f5f5f5", font=("Segoe UI", 10))
        self.fix_text.pack(fill="x", pady=4)
        ttk.Button(inner, text=tr("Complete a Fix-Check (ssdiag + Registry + Partitions)"),
                   command=self._run_fix).pack(anchor="w", pady=6)
        for text, key in (("Unlocker", "unlocker"), ("Default", sm.STANDARD),
                          ("Optional", sm.OPTIONAL), ("Risky", sm.RISKY),
                          ("Fix", "fix")):
            ttk.Button(nav, text=tr(text),
                       command=lambda k=key: self.scroll.scroll_to(
                           self.anchors[k])).pack(side="left", padx=3)
        bar = ttk.Frame(self)
        bar.pack(before=self.scroll, side="bottom", fill="x", pady=4)
        ttk.Button(bar, text=tr("Restore all standards"),
                   command=self.reset_all).pack(side="left")

    def _unlocker_section(self, inner):
        head = ttk.Label(inner, text=tr("Unlocker selection"),
                         style="Header.TLabel")
        head.pack(anchor="w", pady=(6, 4))
        self.anchors["unlocker"] = head
        note = ttk.Label(inner, justify="left", text=(
            tr("Ventoy starts first. Windows with mods loads rc7 once. "
            "An alternative replaces rc7 for the "
            "A/B-Test, never run two unlockers at once.")))
        note.pack(anchor="w")
        self.scroll.wrap_label(note)
        self.unlocker_var = tk.StringVar(
            value="rc7" if not self.state["enabled"].get("alt_unlocker")
            else "brightraider")
        self.unlocker_badges = {}
        for key, label in UNLOCKERS:
            row = ttk.Frame(inner)
            row.pack(anchor="w", fill="x", pady=1)
            ttk.Radiobutton(row, text=tr(label), value=key,
                            variable=self.unlocker_var,
                            command=self._unlocker_chosen).pack(side="left")
            badge = tk.Label(row, text="", font=("Segoe UI", 9, "bold"),
                             padx=8, pady=2)
            badge.pack(side="left", padx=6)
            self.unlocker_badges[key] = badge
        self._unlocker_badges()

    def _unlocker_badges(self):
        for key, badge in self.unlocker_badges.items():
            enabled = self.state["enabled"]
            selected = enabled.get("alt_unlocker") if key != "rc7" else (
                enabled.get("unlocker_pass1") or enabled.get("unlocker_pass2"))
            if self.unlocker_var.get() == key and selected:
                badge.configure(text=tr("● ACTIVE"), bg="#0a7d2c", fg="white")
            else:
                badge.configure(text=tr("○ OFF"), bg="#4a4a4a", fg="#d0d0d0")

    def _unlocker_chosen(self):
        choice = self.unlocker_var.get()
        if choice != "rc7":
            if not messagebox.askyesno(
                    tr("Alternative Unlocker"),
                    sm.BY_KEY["alt_unlocker"]["enable_warning"]
                    + "\n\nrc7 deactivate and alternative to?"):
                self.unlocker_var.set(
                    "rc7" if not self.state["enabled"].get("alt_unlocker")
                    else "brightraider")
                self._unlocker_badges()
                return
            self.state = sm.apply_toggle(self.state, "alt_unlocker", True, 2,
                                         resolve_conflicts=True)
            self.state["config"]["alt_unlocker"]["start_command"] = choice
        else:
            self.state = sm.apply_toggle(self.state, "alt_unlocker", False)
            for key in ("unlocker_pass1", "unlocker_pass2"):
                self.state = sm.apply_toggle(self.state, key, True)
        for key, var in self.vars.items():
            var.set(self.state["enabled"][key])
        self._unlocker_badges()
        self.info.set("Unlocker: " + dict(UNLOCKERS)[choice])
        self.on_change(self.state)

    def _mod_row(self, inner, opt):
        var = tk.BooleanVar(value=self.state["enabled"][opt["key"]])
        self.vars[opt["key"]] = var
        row = ttk.Frame(inner)
        row.pack(anchor="w", fill="x", pady=1)
        make_toggle(row, f"{opt['label']}  [{sm.os_label(opt['key'])}]",
                    var, command=lambda k=opt["key"]: self._toggle(k)
                    ).pack(side="left", fill="x", expand=True)
        if opt["config"]:
            ttk.Button(row, text=tr("Customize"),
                       command=lambda o=opt: self._config_dialog(o)
                       ).pack(side="right", padx=4)
        lbl = ttk.Label(inner, text=tr(opt["description"]), justify="left")
        lbl.pack(anchor="w", padx=24, pady=(0, 5))
        self.scroll.wrap_label(lbl, pad=90)

    def _toggle(self, key):
        new_value = self.vars[key].get()
        conflicts = sm.conflicts_for(self.state, key) if new_value else []
        resolve = None
        if conflicts:
            if messagebox.askyesno(tr("Mod-conflict"),
                                   sm.conflict_message(key, conflicts)):
                resolve = True
            else:
                self.vars[key].set(not new_value)
                return
        confirmations = 0
        for i, text in enumerate(sm.toggle_warnings(key, new_value), 1):
            if not messagebox.askyesno(f"Warning {i}", text + "\n\nFortfahren?"):
                self.vars[key].set(not new_value)
                return
            confirmations += 1
        self.state = sm.apply_toggle(self.state, key, new_value,
                                     confirmations,
                                     resolve_conflicts=resolve)
        for other, _g in conflicts:
            if other in self.vars:
                self.vars[other].set(False)
        self.info.set(sm.BY_KEY[key]["label"]
                      + f" [{sm.os_label(key)}]: "
                      + ("ON" if new_value else "OFF"))
        self.on_change(self.state)

    def _run_fix(self):
        plan = fx.partition_plan(256, reserve_ntfs_gib=0)
        rep = fx.fix_report(self.state, roots=("E:\\", "D:\\"))
        warn = fx.format_warnings(256, is_ssd=True)
        txt = fx.render_report(rep, plan) + "\n\nFORMAT WARNINGS (" + \
            str(warn["confirmations"]) + " Confirmations):\n" + \
            "\n".join(warn["warnings"])
        self.fix_text.delete("1.0", "end")
        self.fix_text.insert("1.0", txt)

    def _config_dialog(self, opt):
        key = opt["key"]
        win = tk.Toplevel(self)
        win.title(opt["label"])
        win.geometry("720x420")
        win.minsize(520, 320)
        ttk.Label(win, text=tr(f"{opt['label']}  [{sm.os_label(key)}]"),
                  style="Header.TLabel").pack(anchor="w", padx=14, pady=8)
        ttk.Label(win, text=tr(opt["description"]), wraplength=680,
                  justify="left").pack(anchor="w", padx=14)
        if opt["enable_warning"]:
            ttk.Label(win, text=tr("Warning: " + opt["enable_warning"]),
                      wraplength=680, justify="left").pack(anchor="w", padx=14, pady=4)
        self.config_vars[key] = {}
        for field, (value_type, default, description) in opt["config"].items():
            if ((key=="unlocker_pass1" and field in ("countdown_seconds","wait_for_enter","chain_target","chain_target_disk","start_command"))
                    or (key=="unlocker_pass2" and field in ("start_command","chain_target","wait_for_enter"))):
                continue
            row = ttk.Frame(win)
            row.pack(fill="x", padx=14, pady=4)
            ttk.Label(row, text=tr(field), width=24).pack(side="left")
            value = self.state["config"][key][field]
            if value_type == "bool":
                var = tk.BooleanVar(value=value)
                make_toggle(row, "an", var,
                            command=lambda k=key: self._config_changed(k)
                            ).pack(side="left")
            elif value_type.startswith("int:"):
                _t, lo, hi = value_type.split(":")
                var = tk.StringVar(value=str(value))
                spin = ttk.Spinbox(row, from_=int(lo), to=int(hi), width=8,
                                   textvariable=var)
                spin.pack(side="left")
                spin.bind("<FocusOut>", lambda e, k=key: self._config_changed(k))
                spin.bind("<Return>", lambda e, k=key: self._config_changed(k))
            else:
                var = tk.StringVar(value=value)
                entry = ttk.Entry(row, textvariable=var)
                entry.pack(side="left", fill="x", expand=True)
                entry.bind("<FocusOut>", lambda e, k=key: self._config_changed(k))
                entry.bind("<Return>", lambda e, k=key: self._config_changed(k))
            self.config_vars[key][field] = var
            ttk.Label(win, text=tr(f"{description}  (Default: {default})"),
                      wraplength=680, justify="left").pack(anchor="w", padx=38)
        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=14, pady=10)
        ttk.Button(bar, text=tr("Restore defaults"),
                   command=lambda k=key: self.reset_config(k)).pack(side="left")
        ttk.Button(bar, text=tr("Closure"),
                   command=win.destroy).pack(side="right")

    def _read_config(self, key):
        cfg = {}
        for field, (value_type, _d, _e) in sm.BY_KEY[key]["config"].items():
            if field not in self.config_vars[key]:
                cfg[field]=self.state["config"][key][field]
                continue
            raw = self.config_vars[key][field].get()
            cfg[field] = int(raw) if value_type.startswith("int:") else raw
        return sm.validate_config(key, cfg)

    def _config_changed(self, key):
        try:
            self.state["config"][key] = self._read_config(key)
        except Exception as exc:
            messagebox.showerror(tr("Config"), str(exc))
            self._show_config(key)
            return
        self.info.set("Config modified: " + sm.BY_KEY[key]["label"])
        self.on_change(self.state)

    def _show_config(self, key):
        for field, var in self.config_vars.get(key, {}).items():
            var.set(self.state["config"][key][field])

    def reset_config(self, key):
        self.state = sm.reset_config(self.state, key)
        self._show_config(key)
        self.on_change(self.state)

    def reset_all(self):
        if not messagebox.askyesno(
                tr("Restore standards"),
                tr("Reset all switches and configs to standard?\n"
                "Default and optional ON, Risky OFF, Unlocker rc7, "
                "Timer 0 s, Ventoy 10 s 'Windows with mods'.")):
            return
        self.state = sm.defaults()
        self.unlocker_var.set("rc7")
        self._unlocker_badges()
        for key, var in self.vars.items():
            var.set(self.state["enabled"][key])
        self.on_change(self.state)

    def set_state(self, state):
        self.state = sm.validate(state)
        self.unlocker_var.set(
            "rc7" if not self.state["enabled"].get("alt_unlocker")
            else "brightraider")
        self._unlocker_badges()
        for key, var in self.vars.items():
            var.set(self.state["enabled"][key])

    def set_enabled(self, key, value):
        """From Other Sides (Driver/Programs) Switch, with warnings."""
        if key not in self.vars:
            need = sm.required_confirmations(key, value)
            self.state = sm.apply_toggle(self.state, key, value, need,
                                         resolve_conflicts=True)
            self.on_change(self.state)
            return self.state["enabled"][key]
        self.vars[key].set(bool(value))
        self._toggle(key)
        return self.state["enabled"][key]

    def get_state(self):
        return sm.validate(self.state)
