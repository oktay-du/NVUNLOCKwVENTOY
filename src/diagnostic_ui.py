"""Background measurements and per-device local history in Studio."""
from ui_language import tr
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter.scrolledtext import ScrolledText

import host_diagnostics as hd
import rc7_assets as rc


class Diagnostics:
    def __init__(self,root,selected,review,busy):
        self.root,self.selected,self.review,self.busy=root,selected,review,busy
        self.label=tk.StringVar(value="Diagnostics …" if sys.platform=="win32" else "History")
        self.latest=self.window=self.error=None
        self.running=False

    def start(self, download=False):
        if self.running or self.busy() or sys.platform!="win32":return
        self.label.set("Diagnostics …")
        self.running=True
        selected=self.selected()
        out=queue.Queue()
        def measure():
            try:
                if download:rc.asset(rc.DIAG,hd.HOME)
                out.put((hd.observe(*selected),None))
            except Exception as exc:out.put((None,str(exc)))
        def poll():
            try:row,error=out.get_nowait()
            except queue.Empty:
                self.root.after(200,poll)
                return
            self.running=False
            self.error=error
            self.latest=row
            self.measured=selected
            self.label.set("Diagnostics · "+row["status"] if row else "Testing for diagnosis")
            if self.window and self.window.winfo_exists():self.refresh()
        threading.Thread(target=measure,daemon=True).start()
        self.root.after(200,poll)

    def prepared(self,nv,base=None,other=False):
        try:
            row=self.latest
            measurement=(row["status"],row["devices"]) if row else ("unknown",[])
            hd.record("Other PC" if other else "Prepared",hd.snapshot(nv,base),measurement)
        except Exception as exc:
            messagebox.showwarning(tr("Diagnostic history"),f"Letter closed. Minutes missing.\n{exc}",parent=self.root)

    def open(self):
        if self.window and self.window.winfo_exists():
            self.window.lift();self.refresh();return
        win=self.window=tk.Toplevel(self.root)
        from look import BG, FG, PANEL, ACCENT
        win.configure(bg=BG)
        win.title(tr("NVUNLOCK · Diagnosis and course"))
        win.geometry("900x650");win.minsize(720,480);win.transient(self.root)
        head=ttk.Frame(win,padding=10);head.pack(fill="x")
        ttk.Label(head,textvariable=self.label,style="Header.TLabel").pack(side="left")
        ttk.Button(head,text=tr("New measurements"),command=self.start).pack(side="right")
        ttk.Button(head,text=tr("Check for configuration"),command=lambda:(win.destroy(),self.review())).pack(side="right",padx=5)
        ttk.Label(win,text=tr("SSDiag 0.9.14 checks the GPU with a temporary driver."),
                  wraplength=700).pack(anchor="w",padx=12)
        self.detail=ScrolledText(win,height=11,wrap="word",font=("Segoe UI",10),padx=8,pady=6,bg=PANEL,fg=FG,insertbackground=ACCENT,relief="flat",borderwidth=0)
        self.detail.pack(fill="both",expand=True,padx=12,pady=8)
        line=ttk.Frame(win);line.pack(fill="x",padx=12)
        ttk.Label(line,text=tr("Process by PC")).pack(side="left")
        self.pc=ttk.Combobox(line,state="readonly",width=20);self.pc.pack(side="left",padx=5)
        self.pc.set("All");self.pc.bind("<<ComboboxSelected>>",lambda e:self.refresh())
        ttk.Button(line,text=tr("Compare results"),command=self.compare).pack(side="right")
        area=ttk.Frame(win);area.pack(fill="both",expand=True,padx=12,pady=6)
        columns=("Time (UTC)","PC","GPU","Configuration","Event","Status")
        self.table=ttk.Treeview(area,show="headings",columns=columns,height=7)
        for col,w in zip(columns,(126,88,110,100,130,108)):
            self.table.column(col,width=w,minwidth=66);self.table.heading(col,text=tr(col))
        bar=ttk.Scrollbar(area,orient="vertical",command=self.table.yview)
        bar.pack(side="right",fill="y");self.table.configure(yscrollcommand=bar.set);self.table.pack(fill="both",expand=True)
        self.table.bind("<<TreeviewSelect>>",self.detail_row)
        footer=ttk.Frame(win,padding=10);footer.pack(fill="x")
        for text,fn in (("Confirming the start",self.confirm),("Importing JSON",self.load),("Export",self.export),("Loading SSDiag",self.install)):
            ttk.Button(footer,text=tr(text),command=fn).pack(side="left",padx=2)
        ttk.Button(footer,text=tr("Close"),command=win.destroy).pack(side="right")
        win.bind("<Escape>",lambda e:win.destroy())
        self.refresh()

    def show(self,text):
        self.detail.configure(state="normal");self.detail.delete("1.0","end")
        self.detail.insert("1.0",text);self.detail.configure(state="disabled")

    def refresh(self):
        self.table.delete(*self.table.get_children())
        try:rows=hd.history(2000)
        except Exception as exc:self.show(str(exc));return
        self.pc["values"]=["All",*sorted({r["host"] for r in rows})]
        self.rows=[r for r in rows if self.pc.get() in ("All",r["host"])]
        for i,row in enumerate(self.rows):
            self.table.insert("","end",iid=str(i),values=(row["at"][:16].replace("T"," "),row["host"][:9],
                ", ".join(d["pci"] for d in row["devices"]) or "–",row["media"]["config"][:11] or "–",
                row["event"],row["status"]))
        if self.rows:
            self.table.selection_set("0")
            self.detail_row()
        else:self.show(self.error or "No measurements available yet.")

    def detail_row(self,*_):
        selected=self.table.selection()
        if selected:self.show((self.error+"\n" if self.error else "")+hd.describe(self.rows[int(selected[0])],self.rows))

    def compare(self):
        groups=hd.comparison(self.rows)
        self.show("Only explicitly confirmed launches, per boot and individual NVIDIA GPU. Contradictory results count separately.\n\n"+
                  ("\n".join(f"{g['host'][:9]} · {g['pci']}/{g['sub']} · {g['driver']} · {g['config'][:11]}   "
                    f"{g['unlocked']}/{g['boots']} UNLOCKED · {g['mixed']} mixed" for g in groups)
                   or "No confirmed launches yet with a clear GPU result."))

    def confirm(self):
        row=self.latest
        selected=self.table.selection()
        if not row or not selected or self.rows[int(selected[0])]["at"]!=row["at"]:
            self.show("Please select or re-measure the current local observation.");return
        if (self.running or self.busy() or not row or not row["media"]["config"] or not row["boot"]
                or row["event"]!="Observation" or self.measured!=self.selected()):
            self.show("Select the current starting medium and measure it again.");return
        m=row["media"]
        if m["problem"] or m["route"]=="legacy" or not m["version"]:
            self.show("The current boot configuration is unchecked or outdated. Update first and measure again after boot.");return
        if any(r["host"]==row["host"] and not r["imported"] and r["boot"]==row["boot"] and
               r["media"]["config"]==m["config"] and r["event"]=="Prepared" for r in hd.history(2000)):
            self.show("This configuration was only written during the current Windows launch, and after the next start, re-measure.");return
        if not messagebox.askyesno(tr("Assign start"),f"The current meeting was held with {m['route']} and the unchanged configuration "
                f"{m['config'][:16]} Launched?\nConfirm only with a safe allocation: {row['status']}",
                parent=self.window,default="no"):return
        try:
            self.latest=hd.record("Confirmed start",m,(row["status"],row["devices"]),(row["host"],row["boot"]))
            self.pc.set("All");self.refresh()
        except Exception as exc:self.show(str(exc))

    def install(self):
        if messagebox.askokcancel(tr("SSDiag"), tr("Load SSDiag 0.9.14 from GitHub, check SHA-256 and measure locally?"),parent=self.window):
            self.start(download=True)

    def load(self):
        file=filedialog.askopenfilename(parent=self.window,filetypes=[("Diagnostics","*.json")])
        if file:
            try:
                count=hd.import_file(file);self.pc.set("All");self.refresh()
                messagebox.showinfo(tr("Diagnostics"),f"{count} New measurements imported.",parent=self.window)
            except Exception as exc:self.show(str(exc))

    def export(self):
        file=filedialog.asksaveasfilename(parent=self.window,defaultextension=".json",initialfile="NVUNLOCK-Diagnose.json")
        if file:
            try:hd.export_file(file)
            except Exception as exc:self.show(str(exc))
