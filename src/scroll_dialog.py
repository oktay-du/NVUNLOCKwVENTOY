"""Scrollable, responsive assignment dialogue for long previews.

Replaces messagebox.askyesno/showinfo with long text: natives messagebox
Can’t scroll and walk out over the screen.
Buttons always remain visible below, Mouse wheel + Scrollbar, Enter=Yes,
Esc=No/Cancel, window max. 90% screen.
"""
from ui_language import tr
import tkinter as tk
from tkinter import ttk

def dialog_size(screen_w,screen_h):
    return max(520,min(920,int(screen_w*0.9))),max(380,min(720,int(screen_h*0.88)))

def ask_scroll(parent,title,text,yes="Yes",no="No"):
    """True=Ja, False=No/Esc/X. no=None -> Only OK button (Info)."""
    win=tk.Toplevel(parent);win.title(title);win.transient(parent)
    w,h=dialog_size(win.winfo_screenwidth(),win.winfo_screenheight())
    win.geometry(f"{w}x{h}");win.minsize(520,380)
    result={"v":False}
    bar=ttk.Frame(win);bar.pack(side="bottom",fill="x",padx=10,pady=10)
    frame=ttk.Frame(win);frame.pack(fill="both",expand=True,padx=10,pady=(10,0))
    txt=tk.Text(frame,wrap="word",bg="#0b1f22",fg="#e8f6f3",insertbackground="#e8f6f3",
                font=("Consolas",10),relief="flat",padx=10,pady=10)
    sb=ttk.Scrollbar(frame,orient="vertical",command=txt.yview)
    txt.configure(yscrollcommand=sb.set)
    sb.pack(side="right",fill="y");txt.pack(side="left",fill="both",expand=True)
    txt.insert("1.0",str(text));txt.configure(state="disabled")
    txt.bind("<MouseWheel>",lambda e:txt.yview_scroll(-1 if e.delta>0 else 1,"units"))
    txt.bind("<Button-4>",lambda e:txt.yview_scroll(-1,"units"))
    txt.bind("<Button-5>",lambda e:txt.yview_scroll(1,"units"))
    ttk.Label(bar,text=tr("Scrolling: Mouse wheel / Scrollbar · Enter = "+yes+(" · Esc = "+no if no else " · Esc = OK"))).pack(side="left")
    def done(v):
        result["v"]=v;win.destroy()
    if no is not None:
        ttk.Button(bar,text=tr(no),command=lambda:done(False)).pack(side="right",padx=4)
    ttk.Button(bar,text=tr(yes),command=lambda:done(True)).pack(side="right",padx=4)
    win.bind("<Return>",lambda e:done(True))
    win.bind("<Escape>",lambda e:done(False if no is not None else True))
    win.protocol("WM_DELETE_WINDOW",lambda:done(False if no is not None else True))
    win.grab_set();txt.focus_set();parent.wait_window(win)
    return result["v"]

def show_scroll(parent,title,text):
    return ask_scroll(parent,title,text,yes="OK",no=None)
