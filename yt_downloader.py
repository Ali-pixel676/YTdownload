"""
YT Downloader 4.0
- Beautiful modern dark UI
- Fixed large video / movie / drama downloads
- Persistent history
- Chrome extension server on port 9876
- Single instance
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading, os, sys, subprocess, shutil, zipfile
import platform, time, json, socket, io
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

socket.setdefaulttimeout(60)

APP_DIR      = os.path.join(os.path.expanduser("~"), ".ytdl4")
FFMPEG_DIR   = os.path.join(APP_DIR, "ffmpeg")
HISTORY_FILE = os.path.join(APP_DIR, "history.json")
os.makedirs(FFMPEG_DIR, exist_ok=True)
PORT = 9876

# ── Single instance ────────────────────────────────────────────────────────────
import msvcrt
_LF = os.path.join(APP_DIR, "lock")
_lh = None

def lock():
    global _lh
    try:
        _lh = open(_LF, "w")
        msvcrt.locking(_lh.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except: return False

def unlock():
    global _lh
    try:
        if _lh: msvcrt.locking(_lh.fileno(), msvcrt.LK_UNLCK, 1); _lh.close()
    except: pass

def res(r):
    b = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(b, r)

def pip(*a):
    subprocess.check_call([sys.executable,"-m","pip",*a],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def get_ydl():
    try: import yt_dlp; return True
    except:
        try: pip("install","yt-dlp"); return True
        except: messagebox.showerror("Error","Cannot install yt-dlp"); return False

def upd_ydl():
    try: pip("install","--upgrade","yt-dlp")
    except: pass

def get_ff():
    if shutil.which("ffmpeg"): return shutil.which("ffmpeg")
    p = os.path.join(FFMPEG_DIR,"ffmpeg.exe" if platform.system()=="Windows" else "ffmpeg")
    return p if os.path.isfile(p) else None

# ── Format strings — comprehensive fallbacks for ALL video types ──────────────
# Format strings — no ext restriction so highest quality is always selected
# yt-dlp picks best video+audio and ffmpeg merges them into mp4
FMTS = {
    "mp4 - Best"  : "bestvideo+bestaudio/best",
    "mp4 - 4K"    : "bestvideo[height<=2160]+bestaudio/best",
    "mp4 - 1080p" : "bestvideo[height<=1080]+bestaudio/best",
    "mp4 - 720p"  : "bestvideo[height<=720]+bestaudio/best",
    "mp4 - 480p"  : "bestvideo[height<=480]+bestaudio/best",
    "mp4 - 360p"  : "bestvideo[height<=360]+bestaudio/best",
    "mp3 - Audio" : "bestaudio/best",
    "webm - Best" : "bestvideo[ext=webm]+bestaudio[ext=webm]/bestvideo+bestaudio/best",
}
FMT_LIST = list(FMTS.keys())

def normalize_fmt(fmt):
    """Normalize format string — replace any dash variant with regular hyphen"""
    return fmt.replace("–","-").replace("—","-").replace("‒","-").strip()

# ── Colors ─────────────────────────────────────────────────────────────────────
BG   = "#0f0f1a"   # deepest bg
BG2  = "#1a1a2e"   # panel bg
BG3  = "#16213e"   # header bg
CARD = "#0d1b2a"   # card
ACC  = "#e63946"   # red accent
ACC2 = "#c1121f"   # dark red
BLU  = "#4895ef"   # blue
GRN  = "#4cc9f0"   # cyan/teal
GR2  = "#06d6a0"   # green
ORG  = "#f4a261"   # orange
PUR  = "#b5179e"   # purple
YEL  = "#ffd60a"   # yellow
TXT  = "#f8f9fa"   # text
ST   = "#adb5bd"   # subtext
BR   = "#2d3561"   # border
SEL  = "#1d2a4a"   # selected

# ── History ────────────────────────────────────────────────────────────────────
SETTINGS_FILE = os.path.join(APP_DIR, "settings.json")

def load_settings():
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE,"r",encoding="utf-8") as f:
                return json.load(f)
    except: pass
    return {}

def save_settings(data):
    try:
        with open(SETTINGS_FILE,"w",encoding="utf-8") as f:
            json.dump(data, f)
    except: pass

def load_h():
    try:
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE,"r",encoding="utf-8") as f: return json.load(f)
    except: pass
    return []

def save_h(dl):
    try:
        skip={"_pb","_cancel","_frame","_chk"}
        safe=[{k:v for k,v in d.items() if k not in skip
               and isinstance(v,(str,int,float,bool,type(None)))} for d in dl]
        with open(HISTORY_FILE,"w",encoding="utf-8") as f:
            json.dump(safe,f,ensure_ascii=False,indent=2)
    except: pass

# ── HTTP server ────────────────────────────────────────────────────────────────
class H(BaseHTTPRequestHandler):
    app=None
    def do_OPTIONS(self): self._r(200)
    def do_GET(self):
        self._r(200)
        self.send_header("Content-Type","application/json"); self.end_headers()
        self.wfile.write(b'{"status":"running","version":"4.0"}')
    def do_POST(self):
        try:
            b=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))))
            u=b.get("url","").strip(); f=b.get("format",b.get("fmt","mp4 - 1080p"))
            if u and self.app:
                self.app.recv(u,f); self._r(200)
                self.send_header("Content-Type","application/json"); self.end_headers()
                self.wfile.write(b'{"status":"queued"}')
            else: self._r(400)
        except: self._r(500)
    def _r(self,c):
        self.send_response(c)
        self.send_header("Access-Control-Allow-Origin","*")
        self.send_header("Access-Control-Allow-Methods","GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers","Content-Type")
        if c!=200: self.end_headers()
    def log_message(self,*a): pass

def srv(app):
    H.app=app
    s=HTTPServer(("127.0.0.1",PORT),H)
    threading.Thread(target=s.serve_forever,daemon=True).start()

# ── Beautiful Add URL Dialog ───────────────────────────────────────────────────
class AddDlg(tk.Toplevel):
    def __init__(self,parent,cb=None):
        super().__init__(parent)
        self.title("Add Download")
        self.geometry("580x340")
        self.resizable(False,False)
        self.configure(bg=BG)
        self.cb=cb
        self.grab_set(); self.transient(parent)

        # Accent top
        tk.Frame(self,bg=ACC,height=4).pack(fill="x")

        # Header
        hf=tk.Frame(self,bg=BG3,pady=16)
        hf.pack(fill="x")
        tk.Label(hf,text="  ⬇",font=("Segoe UI",16),bg=BG3,fg=ACC).pack(side="left",padx=16)
        tf=tk.Frame(hf,bg=BG3)
        tf.pack(side="left")
        tk.Label(tf,text="Add New Download",font=("Segoe UI",13,"bold"),
                 bg=BG3,fg=TXT).pack(anchor="w")
        tk.Label(tf,text="Paste a YouTube URL below",font=("Segoe UI",9),
                 bg=BG3,fg=ST).pack(anchor="w")

        body=tk.Frame(self,bg=BG,padx=24,pady=20)
        body.pack(fill="both",expand=True)

        # URL input
        tk.Label(body,text="YouTube URL",font=("Segoe UI",9,"bold"),
                 bg=BG,fg=ST).pack(anchor="w")
        uf=tk.Frame(body,bg=BG2,highlightthickness=2,highlightbackground=BR)
        uf.pack(fill="x",pady=(4,16))
        self.uv=tk.StringVar()
        ue=tk.Entry(uf,textvariable=self.uv,font=("Segoe UI",11),
                    bg=BG2,fg=TXT,insertbackground=TXT,relief="flat",
                    highlightthickness=0)
        ue.pack(fill="x",ipady=10,padx=10)
        ue.focus()
        uf.bind("<FocusIn>",lambda e:uf.config(highlightbackground=ACC))

        # Format
        tk.Label(body,text="Quality / Format",font=("Segoe UI",9,"bold"),
                 bg=BG,fg=ST).pack(anchor="w")
        self.fv=tk.StringVar(value="mp4 \u2013 1080p")
        s=ttk.Style()
        s.configure("D.TCombobox",fieldbackground=BG2,background=BG2,
                    foreground=TXT,arrowcolor=TXT,bordercolor=BR,
                    selectbackground=BG2,selectforeground=TXT)
        s.map("D.TCombobox",fieldbackground=[("readonly",BG2)],
              foreground=[("readonly",TXT)],
              selectbackground=[("readonly",BG2)])
        ttk.Combobox(body,textvariable=self.fv,values=FMT_LIST,
                     state="readonly",font=("Segoe UI",10),
                     style="D.TCombobox").pack(fill="x",pady=(4,20))

        # Buttons
        bf=tk.Frame(body,bg=BG); bf.pack(fill="x")
        tk.Button(bf,text="  ⬇  Start Download  ",
                  font=("Segoe UI",10,"bold"),bg=ACC,fg="white",
                  relief="flat",cursor="hand2",padx=14,pady=8,
                  activebackground=ACC2,command=self._ok).pack(side="right",padx=(8,0))
        tk.Button(bf,text="  Cancel  ",font=("Segoe UI",10),
                  bg=BG2,fg=TXT,relief="flat",cursor="hand2",
                  padx=14,pady=8,activebackground=BR,
                  command=self.destroy).pack(side="right")

    def _ok(self):
        u=self.uv.get().strip()
        if not u or not u.startswith("http"):
            messagebox.showwarning("Invalid URL","Enter a valid YouTube URL.",parent=self)
            return
        if self.cb: self.cb(u,self.fv.get())
        self.destroy()

# ── Main Application ───────────────────────────────────────────────────────────
class App:
    def __init__(self,root):
        self.root=root
        self.root.title("YT Downloader 4.0")
        self.root.geometry("1100x700")
        self.root.configure(bg=BG)
        self.root.minsize(900,560)
        try:
            ic=res("icon.ico")
            if os.path.exists(ic): self.root.iconbitmap(ic)
        except: pass

        _settings = load_settings()
        self.savedir = _settings.get("savedir", os.path.expanduser("~/Downloads"))
        # Validate the saved path still exists
        if not os.path.isdir(self.savedir):
            self.savedir = os.path.expanduser("~/Downloads")
        self.ffexe   = get_ff()
        self.dls     = load_h()
        self.cat     = tk.StringVar(value="All")
        self.srch    = tk.StringVar()
        self.sel     = []

        self._sty()
        self._ui()
        threading.Thread(target=upd_ydl,daemon=True).start()
        self.root.after(500,self._init_ff)
        self.root.after(700,self._init_srv)
        self.root.protocol("WM_DELETE_WINDOW",self._bye)
        self._draw()

    def _bye(self):
        save_h(self.dls); self.root.destroy()

    def recv(self,url,fmt):
        self.root.after(0,lambda:self._add(url,fmt))

    # ── Styles ─────────────────────────────────────────────────────────────────
    def _sty(self):
        s=ttk.Style(); s.theme_use("clam")
        for name,color in [("R",ACC),("G",GR2),("B",BLU),("Y",YEL)]:
            s.configure(f"{name}.Horizontal.TProgressbar",
                        troughcolor=BG2,background=color,
                        bordercolor=BG2,lightcolor=color,darkcolor=color,thickness=5)

    # ── UI ─────────────────────────────────────────────────────────────────────
    def _ui(self):
        tk.Frame(self.root,bg=ACC,height=3).pack(fill="x")
        self._tb()
        self._stbar()
        pane=tk.PanedWindow(self.root,orient="horizontal",sashwidth=1,bg=BR)
        pane.pack(fill="both",expand=True)
        self._sb(pane)
        self._main(pane)

    def _tb(self):
        tb=tk.Frame(self.root,bg=BG3)
        tb.pack(fill="x")

        # Logo with actual image
        lf=tk.Frame(tb,bg=BG3,padx=8,pady=6)
        lf.pack(side="left")
        try:
            from PIL import Image, ImageTk
            logo_path = res("logo_32.png")
            if not os.path.exists(logo_path):
                logo_path = res("logo.png")
            if os.path.exists(logo_path):
                img = Image.open(logo_path).convert("RGBA")
                img = img.resize((38,38), Image.LANCZOS)
                self._logo_img = ImageTk.PhotoImage(img)
                tk.Label(lf, image=self._logo_img, bg=BG3, bd=0).pack(side="left", padx=(4,8))
            else:
                raise FileNotFoundError("no logo")
        except Exception:
            tk.Label(lf,text="▶",font=("Segoe UI Emoji",22),bg=BG3,fg=ACC).pack(side="left",padx=(4,8))
        tf=tk.Frame(lf,bg=BG3); tf.pack(side="left")
        tk.Label(tf,text="YT Downloader",font=("Segoe UI",13,"bold"),bg=BG3,fg=TXT).pack(anchor="w")
        tk.Label(tf,text="IDM-Style Download Manager",font=("Segoe UI",7),bg=BG3,fg=ST).pack(anchor="w")
        tk.Frame(tb,bg=BR,width=1).pack(side="left",fill="y",pady=6,padx=8)

        def btn(icon,lbl,col,cmd):
            f=tk.Frame(tb,bg=BG3,cursor="hand2")
            f.pack(side="left",padx=1)
            inner=tk.Frame(f,bg=BG3,padx=12,pady=8)
            inner.pack()
            ic=tk.Label(inner,text=icon,font=("Segoe UI Emoji",16),bg=BG3,fg=col)
            ic.pack()
            lt=tk.Label(inner,text=lbl,font=("Segoe UI",7),bg=BG3,fg=ST)
            lt.pack()
            def ev(e,i=inner,c=cmd): c()
            def hi(e,i=inner):
                i.config(bg=SEL)
                for w in i.winfo_children(): w.config(bg=SEL)
            def lo(e,i=inner):
                i.config(bg=BG3)
                for w in i.winfo_children(): w.config(bg=BG3)
            for w in [f,inner,ic,lt]:
                w.bind("<Button-1>",ev)
                w.bind("<Enter>",hi)
                w.bind("<Leave>",lo)

        btn("➕","Add URL",   BLU,  self._show_add)
        btn("▶", "Resume",    GR2,  self._resume)
        btn("⏹", "Stop All",  ORG,  self._stop)
        btn("🗑", "Delete",    ACC,  self._del)
        btn("📁", "Folder",    YEL,  self._open_dir)
        btn("🔁", "Retry",     BLU,  self._retry_sel)
        btn("🗑", "Clear All", PUR,  self._clear_done)

        tk.Frame(tb,bg=BR,width=1).pack(side="left",fill="y",pady=6,padx=4)

        # Search box
        sf=tk.Frame(tb,bg=BG2,highlightthickness=1,highlightbackground=BR)
        sf.pack(side="right",padx=12,pady=10)
        tk.Label(sf,text="🔍",font=("Segoe UI Emoji",10),bg=BG2,fg=ST).pack(side="left",padx=6)
        self.srch.trace("w",lambda *a:self._draw())
        tk.Entry(sf,textvariable=self.srch,font=("Segoe UI",9),
                 bg=BG2,fg=TXT,insertbackground=TXT,
                 relief="flat",width=20).pack(side="left",ipady=5,padx=(0,8))

        # Server badge
        self.sbadge=tk.Label(tb,text="  ⏳ Starting  ",
                             font=("Segoe UI",8,"bold"),
                             bg="#2a1a00",fg=ORG,padx=8,pady=5)
        self.sbadge.pack(side="right",padx=6,pady=10)

    def _sb(self,pane):
        sb=tk.Frame(pane,bg=BG2,width=210)
        pane.add(sb,minsize=180)

        # Stats cards
        sc=tk.Frame(sb,bg=BG3,pady=16)
        sc.pack(fill="x")
        total=len(self.dls)
        done=sum(1 for d in self.dls if d.get("status")=="Complete")
        active=sum(1 for d in self.dls if d.get("status")=="Downloading")
        err=sum(1 for d in self.dls if "Error" in d.get("status",""))

        tk.Label(sc,text=str(total),font=("Segoe UI",28,"bold"),bg=BG3,fg=TXT).pack()
        tk.Label(sc,text="Total Downloads",font=("Segoe UI",8),bg=BG3,fg=ST).pack(pady=(0,10))

        mg=tk.Frame(sc,bg=BG3); mg.pack()
        for lbl,val,col in [("Done",done,GR2),("Active",active,BLU),("Error",err,ACC)]:
            mf=tk.Frame(mg,bg=BG3,padx=10); mf.pack(side="left")
            tk.Label(mf,text=str(val),font=("Segoe UI",16,"bold"),bg=BG3,fg=col).pack()
            tk.Label(mf,text=lbl,font=("Segoe UI",7),bg=BG3,fg=ST).pack()

        # Divider
        tk.Frame(sb,bg=BR,height=1).pack(fill="x")

        # Category list
        tk.Label(sb,text="  CATEGORIES",font=("Segoe UI",7,"bold"),
                 bg=BG2,fg=ST,pady=8,anchor="w").pack(fill="x")

        cats=[
            ("📥","All",          None,  "All"),
            ("✅","Completed",     GR2,   "Complete"),
            ("⬇", "Downloading",  BLU,   "Downloading"),
            ("❌","Failed",        ACC,   "Error"),
            ("🎵","Music",         PUR,   "Music"),
            ("🎬","Video",         ORG,   "Video"),
        ]
        self.catw={}
        for icon,name,col,key in cats:
            f=tk.Frame(sb,bg=BG2,cursor="hand2"); f.pack(fill="x",padx=6,pady=1)
            inner=tk.Frame(f,bg=BG2,padx=10,pady=8); inner.pack(fill="x")
            if col: tk.Frame(inner,bg=col,width=3).pack(side="left",fill="y",padx=(0,8))
            lbl=tk.Label(inner,text=f"{icon}  {name}",font=("Segoe UI",9),
                         bg=BG2,fg=TXT,anchor="w"); lbl.pack(side="left",fill="x",expand=True)
            cnt=tk.Label(inner,text=str(self._ccount(key)),
                         font=("Segoe UI",8,"bold"),bg="#1a1a30",fg=ST,padx=5,pady=1)
            cnt.pack(side="right")

            def ck(e,k=key,fi=inner,ff=f):
                self.cat.set(k)
                for wf,wi in self.catw.values():
                    wf.config(bg=BG2); wi.config(bg=BG2)
                    for c in wi.winfo_children(): c.config(bg=BG2)
                ff.config(bg=SEL); fi.config(bg=SEL)
                for c in fi.winfo_children(): c.config(bg=SEL)
                self._draw()

            for w in [f,inner,lbl,cnt]: w.bind("<Button-1>",ck)
            for w in [f,inner,lbl,cnt]:
                w.bind("<Enter>",lambda e,fi=inner,ff=f:(fi.config(bg="#1e2a3a"),ff.config(bg="#1e2a3a"),[c.config(bg="#1e2a3a") for c in fi.winfo_children()]))
                w.bind("<Leave>",lambda e,fi=inner,ff=f,k=key:(
                    fi.config(bg=SEL if self.cat.get()==k else BG2),
                    ff.config(bg=SEL if self.cat.get()==k else BG2),
                    [c.config(bg=SEL if self.cat.get()==k else BG2) for c in fi.winfo_children()]))
            self.catw[key]=(f,inner)

        # Select All by default
        f0,i0=self.catw["All"]; f0.config(bg=SEL); i0.config(bg=SEL)
        for c in i0.winfo_children(): c.config(bg=SEL)

        # Save folder
        tk.Frame(sb,bg=BR,height=1).pack(fill="x",pady=6)
        tk.Label(sb,text="  SAVE FOLDER",font=("Segoe UI",7,"bold"),bg=BG2,fg=ST).pack(anchor="w",padx=10)
        self.flbl=tk.Label(sb,text=self._short(self.savedir),font=("Segoe UI",8),
                           bg=BG2,fg=BLU,wraplength=185,justify="left",cursor="hand2")
        self.flbl.pack(anchor="w",padx=10,pady=(2,0))
        self.flbl.bind("<Button-1>",lambda e:self._chdir())
        tk.Button(sb,text="Change...",font=("Segoe UI",8),bg=BG2,fg=BLU,
                  relief="flat",cursor="hand2",command=self._chdir).pack(anchor="w",padx=10,pady=4)

        # FFmpeg
        tk.Frame(sb,bg=BR,height=1).pack(fill="x")
        self.fflbl=tk.Label(sb,text="⏳  Checking FFmpeg...",
                            font=("Segoe UI",8),bg=BG2,fg=ORG,wraplength=185)
        self.fflbl.pack(anchor="w",padx=10,pady=8)

    def _ccount(self,key):
        d=self.dls
        if key=="All":         return len(d)
        if key=="Complete":    return sum(1 for x in d if x.get("status")=="Complete")
        if key=="Downloading": return sum(1 for x in d if x.get("status")=="Downloading")
        if key=="Error":       return sum(1 for x in d if "Error" in x.get("status",""))
        if key=="Music":       return sum(1 for x in d if "mp3" in x.get("fmt",""))
        if key=="Video":       return sum(1 for x in d if "mp4" in x.get("fmt","") or "webm" in x.get("fmt",""))
        return 0

    def _main(self,pane):
        mf=tk.Frame(pane,bg=BG); pane.add(mf,minsize=500)

        # Header
        hdr=tk.Frame(mf,bg=BG3,highlightthickness=1,highlightbackground=BR)
        hdr.pack(fill="x")
        for name,w,anc in [("✓",2,"center"),("  Title",36,"w"),
                            ("Format",8,"center"),("Size",8,"center"),
                            ("Status",14,"w"),("Speed",10,"w"),("Date",12,"w")]:
            tk.Label(hdr,text=name,font=("Segoe UI",8,"bold"),
                     bg=BG3,fg=ST,width=w,anchor=anc,pady=10,padx=4).pack(side="left")
            tk.Frame(hdr,bg=BR,width=1).pack(side="left",fill="y")

        # List
        lf=tk.Frame(mf,bg=BG); lf.pack(fill="both",expand=True)
        vsb=tk.Scrollbar(lf,orient="vertical",bg=BG2,troughcolor=BG,
                         activebackground=BR,width=8)
        vsb.pack(side="right",fill="y")
        self.cv=tk.Canvas(lf,bg=BG,yscrollcommand=vsb.set,highlightthickness=0)
        self.cv.pack(side="left",fill="both",expand=True)
        vsb.config(command=self.cv.yview)
        self.rf=tk.Frame(self.cv,bg=BG)
        self._cw=self.cv.create_window((0,0),window=self.rf,anchor="nw",tags="i")
        self.rf.bind("<Configure>",lambda e:(
            self.cv.configure(scrollregion=self.cv.bbox("all")),
            self.cv.itemconfig("i",width=self.cv.winfo_width())))
        self.cv.bind("<Configure>",lambda e:self.cv.itemconfig("i",width=e.width))
        self.cv.bind("<MouseWheel>",lambda e:self.cv.yview_scroll(-1*(e.delta//120),"units"))

    def _stbar(self):
        sb=tk.Frame(self.root,bg=BG3,height=26,
                    highlightthickness=1,highlightbackground=BR)
        sb.pack(side="bottom",fill="x"); sb.pack_propagate(False)
        self.stl=tk.Label(sb,text="Ready",font=("Segoe UI",8),bg=BG3,fg=ST)
        self.stl.pack(side="left",padx=12)
        self.str=tk.Label(sb,text=f"Port {PORT}",font=("Segoe UI",8),bg=BG3,fg=ST)
        self.str.pack(side="right",padx=12)

    # ── Rendering ──────────────────────────────────────────────────────────────
    def _draw(self):
        for w in self.rf.winfo_children(): w.destroy()
        self.sel.clear()

        cat=self.cat.get()
        srch=self.srch.get().lower()
        items=[d for d in self.dls
               if self._cmatch(d,cat)
               and (not srch or srch in d.get("name","").lower()
                    or srch in d.get("url","").lower())]

        if not items:
            ef=tk.Frame(self.rf,bg=BG,pady=100); ef.pack(fill="x")
            tk.Label(ef,text="⬇",font=("Segoe UI Emoji",40),bg=BG,fg=BR).pack()
            tk.Label(ef,text="No downloads yet",font=("Segoe UI",15,"bold"),bg=BG,fg=ST).pack(pady=(10,4))
            tk.Label(ef,text="Click  ➕ Add URL  or open YouTube in Chrome and use the extension",
                     font=("Segoe UI",10),bg=BG,fg="#444466").pack()
            return

        for i,d in enumerate(items): self._row(i,d)

    def _cmatch(self,dl,cat):
        s=dl.get("status",""); f=dl.get("fmt","")
        if cat=="All":         return True
        if cat=="Complete":    return s=="Complete"
        if cat=="Downloading": return s=="Downloading"
        if cat=="Error":       return "Error" in s
        if cat=="Music":       return "mp3" in f
        if cat=="Video":       return "mp4" in f or "webm" in f
        return True

    def _row(self,i,dl):
        bg=CARD if i%2==0 else BG2
        s=dl.get("status","Queued")
        f=dl.get("fmt","")
        pct=dl.get("pct",0)
        is_active = s in ("Downloading","Merging")

        sc={
            "Complete":GR2,"Downloading":BLU,"Merging":ORG,
            "Queued":ST,"Cancelled":ST,"Retrying":YEL
        }.get(s, ACC if "Error" in s else ST)

        row=tk.Frame(self.rf,bg=bg,cursor="hand2")
        row.pack(fill="x",pady=1,padx=3)
        dl["_frame"]=row

        tk.Frame(row,bg=sc,width=3).pack(side="left",fill="y")

        var=tk.BooleanVar(value=False); dl["_chk"]=var
        tk.Checkbutton(row,variable=var,bg=bg,fg=TXT,selectcolor=BLU,
                       relief="flat",activebackground=bg,
                       command=lambda d=dl,v=var:self._chk(d,v)).pack(side="left",padx=4)

        ico="\U0001f3b5" if "mp3" in f else "\U0001f3ac"
        tk.Label(row,text=ico,font=("Segoe UI Emoji",14),bg=bg,padx=6,pady=10).pack(side="left")

        nf=tk.Frame(row,bg=bg)
        nf.pack(side="left",fill="x",expand=True,padx=(0,8))
        name=dl.get("name","Loading...")[:70]
        tk.Label(nf,text=name,font=("Segoe UI",9,"bold"),
                 bg=bg,fg=TXT,anchor="w").pack(anchor="w",pady=(8,0))

        pf=tk.Frame(nf,bg=bg); pf.pack(fill="x",pady=(3,0))
        if is_active or pct>0:
            pb=ttk.Progressbar(pf,maximum=100,value=pct,
                               style="G.Horizontal.TProgressbar",
                               mode="determinate",length=290)
            pb.pack(side="left",padx=(0,6))
            pct_lbl=tk.Label(pf,text=f"{pct:.0f}%",font=("Segoe UI",8),bg=bg,fg=GR2)
            pct_lbl.pack(side="left")
            dl["_pb"]=pb; dl["_pct_lbl"]=pct_lbl
        else:
            tk.Frame(pf,height=4,bg=bg).pack()
        tk.Frame(nf,height=5,bg=bg).pack()

        fm={"2160p":"4K","1080p":"1080","720p":"720","480p":"480",
            "360p":"360","mp3":"MP3","webm":"WEBM","Best":"BEST"}
        fs=next((v for k,v in fm.items() if k in f),"MP4")
        bc={"4K":"#7c3aed","1080":"#1d4ed8","720":"#0369a1","480":"#047857",
            "360":"#374151","MP3":"#92400e","WEBM":"#3f3f46","BEST":"#065f46"}.get(fs,"#1d4ed8")
        bf=tk.Frame(row,bg=bc); bf.pack(side="left",padx=4)
        tk.Label(bf,text=f" {fs} ",font=("Segoe UI",7,"bold"),bg=bc,fg="white",pady=2).pack()

        sz_lbl=tk.Label(row,text=dl.get("size","\u2014"),font=("Segoe UI",8),
                        bg=bg,fg=ST,width=8,anchor="center")
        sz_lbl.pack(side="left"); dl["_sz_lbl"]=sz_lbl

        si={"Complete":"\u2705","Downloading":"\u2b07","Merging":"\U0001f504",
            "Queued":"\u23f3","Cancelled":"\u26d4","Retrying":"\U0001f503"}.get(s,"\u274c" if "Error" in s else "\u2022")
        st_lbl=tk.Label(row,text=f"{si} {s[:18]}",font=("Segoe UI",8,"bold"),
                        bg=bg,fg=sc,width=16,anchor="w")
        st_lbl.pack(side="left"); dl["_st_lbl"]=st_lbl

        spd_lbl=tk.Label(row,text=dl.get("speed",""),font=("Segoe UI",8),
                         bg=bg,fg=ST,width=10,anchor="w")
        spd_lbl.pack(side="left"); dl["_spd_lbl"]=spd_lbl

        tk.Label(row,text=dl.get("date",""),font=("Segoe UI",8),
                 bg=bg,fg=ST,width=12,anchor="w").pack(side="left")

        def en(e,r=row,b=bg):
            r.config(bg=SEL)
            for w in r.winfo_children():
                try: w.config(bg=SEL)
                except: pass
        def lv(e,r=row,b=bg):
            r.config(bg=b)
            for w in r.winfo_children():
                try: w.config(bg=b)
                except: pass
        row.bind("<Enter>",en); row.bind("<Leave>",lv)
        row.bind("<Double-Button-1>",lambda e,d=dl:self._retry1(d))
        row.bind("<Button-3>",lambda e,d=dl:self._ctx(e,d))

    def _chk(self,dl,var):
        if var.get():
            if dl not in self.sel: self.sel.append(dl)
        else:
            if dl in self.sel: self.sel.remove(dl)

    def _ctx(self,ev,dl):
        m=tk.Menu(self.root,tearoff=0,bg=BG2,fg=TXT,
                  activebackground=SEL,activeforeground=TXT)
        m.add_command(label="  🔁  Re-download", command=lambda:self._retry1(dl))
        m.add_command(label="  📁  Open folder",  command=self._open_dir)
        m.add_separator()
        m.add_command(label="  ❌  Delete",       command=lambda:self._del1(dl))
        m.tk_popup(ev.x_root,ev.y_root)

    # ── Actions ────────────────────────────────────────────────────────────────
    def _show_add(self): AddDlg(self.root,cb=self._add)

    def _add(self,url,fmt="mp4 \u2013 1080p"):
        self.root.lift(); self.root.focus_force()
        n=url.split("watch?v=")[-1][:60] if "watch?v=" in url else url.split("/")[-1][:60]
        # Show friendly quality label
        qual_label = fmt.replace("mp4 - ","").replace("mp3 - ","").replace("webm - ","")
        dl={"url":url,"fmt":fmt,"name":n,"status":"Queued",
            "pct":0,"size":"—","speed":"","quality":qual_label,
            "date":datetime.now().strftime("%b %d %H:%M")}
        self.dls.insert(0,dl)
        self._draw()
        self.stl.config(text=f"Queued: {n[:50]}")
        threading.Thread(target=self._work,args=(dl,),daemon=True).start()

    def _resume(self):
        for d in self.dls:
            if d.get("status") not in ("Complete","Downloading","Merging"):
                threading.Thread(target=self._work,args=(d,),daemon=True).start()

    def _stop(self):
        for d in self.dls:
            c=d.get("_cancel")
            if c: c.set()

    def _del(self):
        checked=[d for d in self.dls if d.get("_chk") and d["_chk"].get()]
        if checked:
            for d in checked:
                c=d.get("_cancel")
                if c: c.set()
                if d in self.dls: self.dls.remove(d)
            save_h(self.dls); self._draw()
            self.stl.config(text=f"Deleted {len(checked)} item(s)")
        else:
            r=messagebox.askyesno("Delete Completed",
                                  "Delete all completed downloads from history?")
            if r:
                before=len(self.dls)
                self.dls=[d for d in self.dls if d.get("status")!="Complete"]
                save_h(self.dls); self._draw()
                self.stl.config(text=f"Deleted {before-len(self.dls)} completed")

    def _del1(self,dl):
        c=dl.get("_cancel")
        if c: c.set()
        if dl in self.dls: self.dls.remove(dl)
        save_h(self.dls); self._draw()

    def _retry_sel(self):
        checked=[d for d in self.dls if d.get("_chk") and d["_chk"].get()]
        if not checked:
            messagebox.showinfo("Retry","Tick checkboxes on items you want to retry.")
            return
        for d in checked: self._retry1(d)

    def _retry1(self,dl):
        dl.update({"status":"Queued","pct":0,"speed":""})
        self._draw()
        threading.Thread(target=self._work,args=(dl,),daemon=True).start()

    def _clear_done(self):
        self.dls=[d for d in self.dls if d.get("status")!="Complete"]
        save_h(self.dls); self._draw()

    def _chdir(self):
        d=filedialog.askdirectory(initialdir=self.savedir)
        if d:
            self.savedir=d
            self.flbl.config(text=self._short(d))
            save_settings({"savedir": d})  # persist to disk

    def _open_dir(self):
        if platform.system()=="Windows": os.startfile(self.savedir)
        else: subprocess.Popen(["open",self.savedir])

    def _short(self,p): return p.replace(os.path.expanduser("~"),"~")

    # ── FFmpeg setup ───────────────────────────────────────────────────────────
    def _init_ff(self):
        if self.ffexe: self.fflbl.config(text="✅  FFmpeg ready",fg=GR2)
        else:
            self.fflbl.config(text="⬇  Getting FFmpeg...",fg=ORG)
            threading.Thread(target=self._dl_ff,daemon=True).start()

    def _dl_ff(self):
        try:
            if platform.system()!="Windows":
                self.root.after(0,lambda:self.fflbl.config(
                    text="⚠  sudo apt install ffmpeg",fg=ACC)); return
            url=("https://github.com/yt-dlp/FFmpeg-Builds/releases/download/"
                 "latest/ffmpeg-master-latest-win64-gpl.zip")
            dest=os.path.join(FFMPEG_DIR,"ff.zip")
            def prog(c,b,t):
                if t>0:
                    p=min(100,c*b*100//t)
                    self.root.after(0,lambda pp=p:self.fflbl.config(
                        text=f"⬇  FFmpeg {pp}%",fg=ORG))
            urllib.request.urlretrieve(url,dest,prog)
            ffx=None
            with zipfile.ZipFile(dest,"r") as z:
                for m in z.namelist():
                    if m.endswith("/bin/ffmpeg.exe") or m.endswith("/ffmpeg.exe"):
                        z.extract(m,FFMPEG_DIR)
                        shutil.move(os.path.join(FFMPEG_DIR,m.replace("/",os.sep)),
                                    os.path.join(FFMPEG_DIR,"ffmpeg.exe"))
                        ffx=os.path.join(FFMPEG_DIR,"ffmpeg.exe"); break
            os.remove(dest)
            for item in os.listdir(FFMPEG_DIR):
                full=os.path.join(FFMPEG_DIR,item)
                if os.path.isdir(full): shutil.rmtree(full,ignore_errors=True)
            if ffx and os.path.isfile(ffx):
                self.ffexe=ffx
                self.root.after(0,lambda:self.fflbl.config(text="✅  FFmpeg ready",fg=GR2))
        except:
            self.root.after(0,lambda:self.fflbl.config(text="❌  FFmpeg error",fg=ACC))

    def _init_srv(self):
        try:
            srv(self)
            self.sbadge.config(text=f"  🟢  Port {PORT}  ",bg="#0a1f0a",fg=GR2)
            self.str.config(text=f"🌐 localhost:{PORT}  |  Chrome extension ready")
        except OSError:
            self.sbadge.config(text=f"  🔴  Port busy  ",bg="#1f0a0a",fg=ACC)

    # ── Lightweight in-place row updater (avoids destroying widgets) ────────────
    def _update_dl(self, dl, pct, speed, eta, size):
        """Update a downloading row in-place without rebuilding the whole list."""
        try:
            # Update progress bar if it exists
            pb = dl.get("_pb")
            if pb and pb.winfo_exists():
                pb.config(value=pct)

            # Update pct label next to progress bar
            pct_lbl = dl.get("_pct_lbl")
            if pct_lbl and pct_lbl.winfo_exists():
                pct_lbl.config(text=f"{pct:.0f}%")

            # Update speed label
            spd_lbl = dl.get("_spd_lbl")
            if spd_lbl and spd_lbl.winfo_exists():
                spd_lbl.config(text=speed)

            # Update status label
            st_lbl = dl.get("_st_lbl")
            if st_lbl and st_lbl.winfo_exists():
                s = dl.get("status","")
                sc = {"Complete":GR2,"Downloading":BLU,"Merging":ORG}.get(s, ACC if "Error" in s else ST)
                si = {"Complete":"✅","Downloading":"⬇","Merging":"🔄"}.get(s,"•")
                st_lbl.config(text=f"{si} {s[:18]}", fg=sc)

            # Update size label
            sz_lbl = dl.get("_sz_lbl")
            if sz_lbl and sz_lbl.winfo_exists() and size:
                sz_lbl.config(text=size)

            # Update statusbar
            if speed and pct > 0:
                self.stl.config(text=f"⬇  {dl.get('name','')[:28]}  {pct:.0f}%  {speed}  ETA {eta}")

        except Exception:
            pass  # Row may have been destroyed — ignore

    # ── Download worker — FIXED for large videos ───────────────────────────────
    def _work(self,dl):
        if not get_ydl(): return
        import yt_dlp

        url=dl["url"]; fmt=dl.get("fmt","mp4 \u2013 1080p")
        cancel=threading.Event(); dl["_cancel"]=cancel
        is_mp3="mp3" in fmt

        def hook(d):
            if cancel.is_set(): raise yt_dlp.utils.DownloadCancelled()
            if d["status"]=="downloading":
                raw=d.get("_percent_str","0%").strip()
                for c in ["\x1b[0;94m","\x1b[0m","\x1b[0;32m","\x1b[1;32m"]:
                    raw=raw.replace(c,"")
                raw=raw.replace("%","").strip()
                try: pct=float(raw)
                except: pct=0
                spd=d.get("_speed_str","").strip()
                tot=d.get("_total_bytes_str") or d.get("_total_bytes_estimate_str","—")
                eta=d.get("_eta_str","").strip()
                dl.update({"pct":pct,"speed":spd,"status":"Downloading","size":tot})
                # Use in-place update — never call _draw() during download
                # _draw() destroys and rebuilds all rows, making the row disappear
                self.root.after(0,lambda p=pct,s=spd,e=eta,t=tot:
                    self._update_dl(dl,p,s,e,t))
            elif d["status"]=="finished":
                dl.update({"status":"Merging","speed":""})
                self.root.after(0,lambda: self._update_dl(dl,100,"","",""))

        # Build format string
        fmt_key = normalize_fmt(fmt)
        fmt_str = FMTS.get(fmt_key, FMTS.get("mp4 - 1080p", "bestvideo[height<=1080]+bestaudio/best"))

        # For webm format, keep as webm
        merge_fmt = "webm" if "webm" in fmt_key.lower() else "mp4"

        opts={
            "format"              : fmt_str,
            "outtmpl"             : os.path.join(self.savedir,"%(title)s.%(ext)s"),
            "progress_hooks"      : [hook],
            "quiet"               : True,
            "no_warnings"         : True,
            "noplaylist"          : True,
            "merge_output_format" : merge_fmt,
            # Retry settings
            "retries"             : 10,
            "fragment_retries"    : 10,
            "file_access_retries" : 5,
            "extractor_retries"   : 3,
            "socket_timeout"      : 60,
            "http_chunk_size"     : 10485760,
            "continuedl"          : True,
            "skip_unavailable_fragments": True,
            # Use "web" client ONLY — Android/iOS clients only provide low quality streams
            # "web" client provides full HD including 1080p, 4K
            "extractor_args": {
                "youtube": {
                    "player_client": ["web"],
                }
            },
            "nocheckcertificate": True,
        }

        if self.ffexe and not shutil.which("ffmpeg"):
            opts["ffmpeg_location"]=os.path.dirname(self.ffexe)

        if is_mp3:
            opts["format"]="bestaudio[ext=m4a]/bestaudio/best"
            opts["postprocessors"]=[{
                "key":"FFmpegExtractAudio",
                "preferredcodec":"mp3",
                "preferredquality":"192"}]
            opts.pop("merge_output_format", None)
        # No video postprocessor needed - merge_output_format handles container

        dl["status"]="Downloading"
        self.root.after(0,self._draw)

        last=""
        for attempt in range(1, 4):
            if cancel.is_set(): break
            # Each retry relaxes restrictions slightly
            if attempt == 2:
                opts["format"] = "bestvideo+bestaudio/best"
            elif attempt == 3:
                opts["format"] = "best"
                opts.pop("extractor_args", None)

            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info  = ydl.extract_info(url, download=True)
                    title = info.get("title","Video")
                    ext   = "mp3" if is_mp3 else info.get("ext","mp4")
                    dl.update({"name":title[:80],"status":"Complete","pct":100,"speed":""})
                    # Find the actual saved file
                    for try_ext in [ext, "mp4", "mkv", "webm", "mp3"]:
                        path = os.path.join(self.savedir, f"{title}.{try_ext}")
                        if os.path.exists(path):
                            sz = os.path.getsize(path)
                            dl["size"] = f"{sz/1024/1024:.1f} MB"
                            break
                last=""; break
            except yt_dlp.utils.DownloadCancelled:
                dl["status"]="Cancelled"; break
            except yt_dlp.utils.DownloadError as e:
                last=str(e)
                if cancel.is_set(): break
                # Non-retryable errors
                if any(x in last.lower() for x in
                       ["private","sign in","age-restricted","members only",
                        "join this channel","this video is unavailable"]): break
                self.root.after(0,lambda a=attempt:
                    self.stl.config(text=f"Retry {a}/4 — trying different method..."))
                if attempt < 4:
                    dl["status"] = f"Retrying {attempt}/4"
                    self.root.after(0, self._draw)
                    time.sleep(2 * attempt)
            except Exception as e:
                last=str(e); break

        if last and dl["status"] not in ("Complete","Cancelled"):
            e=last.lower()
            if "ffmpeg" in e:        dl["status"]="Error: FFmpeg missing"
            elif "unavailable" in e: dl["status"]="Error: Video unavailable"
            elif "private" in e:     dl["status"]="Error: Private video"
            elif "429" in e:         dl["status"]="Error: Rate limited"
            elif "members" in e:     dl["status"]="Error: Members only"
            else:                    dl["status"]="Error"

        self.root.after(0,self._draw)
        icon="✅" if dl["status"]=="Complete" else "❌"
        self.root.after(0,lambda:self.stl.config(
            text=f"{icon}  {dl.get('name','')[:55]}"))
        save_h(self.dls)
        dl.pop("_cancel",None)

# ── Entry ──────────────────────────────────────────────────────────────────────
if __name__=="__main__":
    if not lock():
        try:
            import ctypes
            hwnd=ctypes.windll.user32.FindWindowW(None,"YT Downloader 4.0")
            if hwnd:
                ctypes.windll.user32.ShowWindow(hwnd,9)
                ctypes.windll.user32.SetForegroundWindow(hwnd)
        except: pass
        sys.exit(0)
    try:
        root=tk.Tk()
        App(root)
        if len(sys.argv)>1 and sys.argv[1].startswith("yt-downloader://"):
            root.lift(); root.focus_force()
        root.mainloop()
    finally:
        unlock()
