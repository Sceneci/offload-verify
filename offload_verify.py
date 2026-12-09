#!/usr/bin/env python3
"""
Offload Verify by abharfilms (https://abharfilms.com) - checks that camera/sound media was copied completely
from a source (card, drive, folder) to one or more backup destinations,
and re-copies (with checksum verification) anything that is missing or bad.

Works on macOS and Windows. Needs only Python 3.8+ (tkinter included).
If the optional `xxhash` package is installed, it is used for faster checksums.
"""

import csv
import hashlib
import os
import queue
import shutil
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

# make sure files next to this script (account.py) can be imported, however the app is launched
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import customtkinter as ctk

import account

APP_NAME = "Offload Verify"
APP_VERSION = "1.1"
AUTHOR = "abharfilms"
WEBSITE = "https://abharfilms.com"
COPYRIGHT = f"© {time.strftime('%Y')} {AUTHOR}. Released under the MIT License."


def resource(name):
    """Path to a bundled file (works both from source and inside the built app)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", name)


def open_website(_event=None):
    webbrowser.open(WEBSITE)


CHUNK = 8 * 1024 * 1024  # 8 MB reads

try:
    import xxhash  # type: ignore

    def new_hasher():
        return xxhash.xxh64()

    HASH_NAME = "xxHash64"
except ImportError:
    def new_hasher():
        return hashlib.blake2b(digest_size=16)

    HASH_NAME = "BLAKE2b"

# System/junk files that cameras and operating systems create. They are not media.
IGNORE_FILES = {".ds_store", "thumbs.db", "desktop.ini", ".localized", "icon\r"}
IGNORE_DIRS = {
    ".spotlight-v100", ".trashes", ".fseventsd", ".temporaryitems",
    ".documentrevisions-v100", "system volume information", "$recycle.bin",
    ".apdisk",
}
PART_SUFFIX = ".ovpart"

# Statuses
OK = "OK"
MISSING = "MISSING"
SIZE_BAD = "SIZE MISMATCH"
HASH_BAD = "CHECKSUM MISMATCH"
ERROR = "ERROR"
COPIED = "COPIED + VERIFIED"
COPY_FAIL = "COPY FAILED"
GOOD = {OK, COPIED}


def is_ignored_file(name):
    low = name.lower()
    return low in IGNORE_FILES or name.startswith("._") or name.endswith(PART_SUFFIX)


def human(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024


def scan_source(root, cancel):
    """Return a sorted list of (relative_path, size) for every media file under root."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        if cancel.is_set():
            break
        dirnames[:] = [d for d in dirnames if d.lower() not in IGNORE_DIRS]
        for fn in filenames:
            if is_ignored_file(fn):
                continue
            full = os.path.join(dirpath, fn)
            try:
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                size = os.path.getsize(full)
            except OSError:
                continue
            out.append((os.path.relpath(full, root), size))
    out.sort(key=lambda x: x[0].lower())
    return out


def hash_file(path, cancel, on_bytes):
    h = new_hasher()
    with open(path, "rb") as f:
        while True:
            if cancel.is_set():
                raise InterruptedError
            b = f.read(CHUNK)
            if not b:
                break
            h.update(b)
            on_bytes(len(b))
    return h.hexdigest()


def resolve_destination(source, dest, files):
    """If the user picked the parent folder (dest/<source name>/...), use the inner folder."""
    if not files:
        return dest
    sample = files[: min(len(files), 50)]
    hits = sum(os.path.exists(os.path.join(dest, r)) for r, _ in sample)
    if hits:
        return dest
    inner = os.path.join(dest, os.path.basename(os.path.normpath(source)))
    if os.path.isdir(inner):
        inner_hits = sum(os.path.exists(os.path.join(inner, r)) for r, _ in sample)
        if inner_hits:
            return inner
    return dest


# ---------------- look & feel ----------------
MONO = "Menlo" if sys.platform == "darwin" else "Consolas" if sys.platform == "win32" else "DejaVu Sans Mono"
C = {
    "bg": "#0e1011", "card": "#16181a", "field": "#0f1112", "line": "#24272a",
    "text": "#e9ecef", "muted": "#8b9197", "btn": "#25282b", "btn_hover": "#303438",
    "green": "#22c96a", "green_hover": "#1cae5b", "green_text": "#04210f",
    "sel": "#173826", "red": "#ff6b6b", "amber": "#ffb547", "blue": "#5aa9ff",
}
BANNERS = {  # old color code -> (background, text color)
    "#3a3a3a": ("#1d2022", C["text"]),
    "#1f8a3b": ("#0f2a1b", "#3fe08a"),
    "#d12d2d": ("#331416", C["red"]),
    "#c27c0e": ("#33260d", C["amber"]),
}


def btn(parent, text, command, primary=False, **kw):
    if primary:
        return ctk.CTkButton(parent, text=text, command=command, fg_color=C["green"], hover_color=C["green_hover"],
                             text_color=C["green_text"], font=ctk.CTkFont(size=14, weight="bold"),
                             corner_radius=8, height=36, **kw)
    return ctk.CTkButton(parent, text=text, command=command, fg_color=C["btn"], hover_color=C["btn_hover"],
                         text_color=C["text"], text_color_disabled="#5b6166", font=ctk.CTkFont(size=13, weight="bold"),
                         corner_radius=8, height=34, **kw)


def ghost(parent, text, command):
    return ctk.CTkButton(parent, text=text, command=command, fg_color="transparent", hover_color=C["btn"],
                         text_color=C["muted"], font=ctk.CTkFont(size=13, weight="bold"), width=10,
                         corner_radius=8, height=30)


def short_path(p, parts=2):
    """'/Volumes/RAID/Shoot/A001' -> '…/Shoot/A001' for the table."""
    bits = [b for b in os.path.normpath(p).split(os.sep) if b]
    return p if len(bits) <= parts else "…/" + "/".join(bits[-parts:])


def load_logo(size):
    try:
        return tk.PhotoImage(file=resource(f"icon_{size}.png"))
    except tk.TclError:
        return None


class App:
    def __init__(self, root):
        self.root = root
        root.title(f"{APP_NAME} — by {AUTHOR}")
        root.geometry("1120x800")
        root.minsize(940, 640)
        root.configure(fg_color=C["bg"])

        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.worker = None
        self.records = []      # list of dicts
        self.iid_map = {}      # tree iid -> record index
        self.mode = tk.StringVar(value="full")
        self.mode_label = tk.StringVar(value="Full checksum")
        self.problems_only = tk.BooleanVar(value=False)
        self.source = tk.StringVar()
        self.dests = []
        self.last_mode = "full"

        self._build_ui()
        self.root.after(100, self._poll)
        self.root.after(300, self.startup_checks)

    # ---------------- updates ----------------
    def startup_checks(self):
        self.check_updates(silent=True)

    def check_updates(self, silent=False):
        if not account.GITHUB_REPO.strip():
            if not silent:
                messagebox.showinfo(APP_NAME, f"You have version {APP_VERSION}.\nUpdate checking isn't set up yet.")
            return

        def work():
            try:
                info = account.check_for_update(APP_VERSION)
            except Exception as e:  # noqa
                info = None if silent else {"error": str(e)}
            if info or not silent:
                self.q.put(("update_info", info))
        threading.Thread(target=work, daemon=True).start()

    def on_update_info(self, info):
        if info is None:
            messagebox.showinfo(APP_NAME, f"You have the latest version ({APP_VERSION}).")
            return
        if "error" in info:
            messagebox.showwarning(APP_NAME, f"Couldn't check for updates.\n{info['error']}")
            return
        notes = info["notes"][:800] or "Improvements and fixes."
        if messagebox.askyesno(f"{APP_NAME} update",
                               f"A new version is available: {info['version']}\n"
                               f"You have {APP_VERSION}.\n\nWhat's new:\n{notes}\n\nDownload it now?"):
            webbrowser.open(info["url"])

    def _dialog(self, title):
        win = ctk.CTkToplevel(self.root)
        win.title(title)
        win.configure(fg_color=C["card"])
        win.resizable(False, False)
        win.transient(self.root)
        return win

    def _center(self, win, top=110):
        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + top
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        win.lift()
        win.focus_force()

    def show_about(self):
        win = self._dialog(f"About {APP_NAME}")
        frm = ctk.CTkFrame(win, fg_color="transparent")
        frm.pack(padx=36, pady=26)
        self.logo_about = load_logo(128)
        if self.logo_about:
            tk.Label(frm, image=self.logo_about, bg=C["card"], bd=0).pack()
        ctk.CTkLabel(frm, text=APP_NAME, font=ctk.CTkFont(size=22, weight="bold"), text_color=C["text"]).pack(pady=(8, 0))
        ctk.CTkLabel(frm, text=f"Version {APP_VERSION}", text_color=C["muted"]).pack()
        ctk.CTkLabel(frm, text=f"Made by {AUTHOR}", font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=C["text"]).pack(pady=(12, 0))
        link = ctk.CTkLabel(frm, text=WEBSITE, text_color=C["green"], cursor="hand2",
                            font=ctk.CTkFont(size=13, underline=True))
        link.pack()
        link.bind("<Button-1>", open_website)
        ctk.CTkLabel(frm, text="Verifies media offloads with checksums\nso you can format with confidence.",
                     text_color=C["muted"], justify="center").pack(pady=10)
        ctk.CTkLabel(frm, text=COPYRIGHT, text_color="#5b6166", font=ctk.CTkFont(size=11)).pack(pady=(4, 14))
        row = ctk.CTkFrame(frm, fg_color="transparent")
        row.pack()
        btn(row, "Check for updates", lambda: self.check_updates(silent=False)).pack(side="left", padx=4)
        btn(row, "Close", win.destroy, width=90).pack(side="left", padx=4)
        self._center(win)

    # ---------------- UI ----------------
    def _build_header(self):
        head = ctk.CTkFrame(self.root, fg_color="transparent")
        head.pack(fill="x", padx=26, pady=(18, 10))
        self.logo_small = load_logo(64)
        try:
            self.logo_full = tk.PhotoImage(file=resource("icon.png"))
            self.root.iconphoto(True, self.logo_full)
        except tk.TclError:
            pass
        if self.logo_small:
            tk.Label(head, image=self.logo_small, bg=C["bg"], bd=0).pack(side="left", padx=(0, 12))
        titles = ctk.CTkFrame(head, fg_color="transparent")
        titles.pack(side="left")
        ctk.CTkLabel(titles, text=APP_NAME, font=ctk.CTkFont(size=24, weight="bold"), text_color=C["text"],
                     height=28).pack(anchor="w")
        by = ctk.CTkLabel(titles, text=f"by {AUTHOR}  ·  {WEBSITE.split('//')[1]}", text_color=C["muted"],
                          font=ctk.CTkFont(size=13), cursor="hand2", height=20)
        by.pack(anchor="w")
        by.bind("<Button-1>", open_website)
        right = ctk.CTkFrame(head, fg_color="transparent")
        right.pack(side="right")
        for text, cmd in (("About", self.show_about), ("Updates", lambda: self.check_updates(silent=False)),
                          ("Website", open_website)):
            ghost(right, text, cmd).pack(side="left", padx=2)

    def _style_table(self):
        st = ttk.Style()
        st.theme_use("clam")
        st.configure("Dark.Treeview", background=C["card"], fieldbackground=C["card"], foreground=C["text"],
                     rowheight=30, borderwidth=0, relief="flat", font=(MONO, 11))
        st.map("Dark.Treeview", background=[("selected", C["sel"])], foreground=[("selected", C["text"])])
        st.configure("Dark.Treeview.Heading", background=C["card"], foreground=C["muted"], relief="flat",
                     borderwidth=0, font=("", 11, "bold"), padding=(6, 8))
        st.map("Dark.Treeview.Heading", background=[("active", C["card"])])
        st.layout("Dark.Treeview", [("Dark.Treeview.treearea", {"sticky": "nswe"})])

    def _build_ui(self):
        self._build_header()
        try:  # macOS app menu "About Offload Verify"
            self.root.createcommand("tkAboutDialog", self.show_about)
        except tk.TclError:
            pass
        self._style_table()

        card = ctk.CTkFrame(self.root, fg_color=C["card"], corner_radius=16, border_width=1, border_color=C["line"])
        card.pack(fill="both", expand=True, padx=22, pady=(0, 8))
        card.grid_columnconfigure(1, weight=1)
        lab = dict(text_color=C["muted"], font=ctk.CTkFont(size=14, weight="bold"), anchor="w", width=130)
        P = 22

        # Source
        ctk.CTkLabel(card, text="Source", **lab).grid(row=0, column=0, sticky="w", padx=(P, 8), pady=(P, 8))
        ctk.CTkEntry(card, textvariable=self.source, height=40, fg_color=C["field"], border_color=C["line"],
                     text_color=C["text"], font=ctk.CTkFont(family=MONO, size=14), corner_radius=8,
                     placeholder_text="Card, drive or folder").grid(row=0, column=1, sticky="ew", pady=(P, 8))
        btn(card, "Choose…", self.pick_source, width=120).grid(row=0, column=2, padx=(10, P), pady=(P, 8), sticky="e")

        # Destinations
        ctk.CTkLabel(card, text="Destinations", **lab).grid(row=1, column=0, sticky="nw", padx=(P, 8), pady=(14, 8))
        self.dest_box = ctk.CTkFrame(card, fg_color="transparent")
        self.dest_box.grid(row=1, column=1, sticky="ew", pady=8)
        btn(card, "Add…", self.add_dest, width=120).grid(row=1, column=2, padx=(10, P), pady=8, sticky="ne")
        self._render_dests()

        # Check mode + Verify
        ctk.CTkLabel(card, text="Check", **lab).grid(row=2, column=0, sticky="w", padx=(P, 8), pady=8)
        mode_row = ctk.CTkFrame(card, fg_color="transparent")
        mode_row.grid(row=2, column=1, sticky="w", pady=8)
        seg = ctk.CTkSegmentedButton(mode_row, values=["Full checksum", "Quick"], variable=self.mode_label,
                                     command=lambda v: self.mode.set("full" if v == "Full checksum" else "quick"),
                                     height=38, corner_radius=8, font=ctk.CTkFont(size=13, weight="bold"),
                                     fg_color=C["field"], selected_color="#3a3f44",
                                     selected_hover_color="#3a3f44", unselected_color=C["field"],
                                     unselected_hover_color=C["btn"], text_color=C["text"])
        seg.pack(side="left")
        ctk.CTkLabel(mode_row, text=f"   {HASH_NAME} · safest before formatting", text_color=C["muted"],
                     font=ctk.CTkFont(size=12)).pack(side="left")
        act = ctk.CTkFrame(card, fg_color="transparent")
        act.grid(row=2, column=2, padx=(10, P), pady=8, sticky="e")
        self.btn_cancel = btn(act, "Cancel", self.do_cancel, width=80, state="disabled")
        self.btn_cancel.pack(side="left", padx=(0, 8))
        self.btn_verify = btn(act, "▶  Verify", self.start_verify, primary=True, width=120)
        self.btn_verify.pack(side="left")

        # Progress
        # starts gray (no green dot while empty); turns green once work begins
        self.pbar = ctk.CTkProgressBar(card, height=6, corner_radius=3, fg_color=C["line"], progress_color=C["line"])
        self.pbar.set(0)
        self.pbar.grid(row=3, column=0, columnspan=3, sticky="ew", padx=P, pady=(14, 4))
        self.status = ctk.CTkLabel(card, text="", text_color=C["muted"], font=ctk.CTkFont(size=12), anchor="w",
                                   height=18)
        self.status.grid(row=4, column=0, columnspan=3, sticky="ew", padx=P)

        # Banner
        self.banner_box = ctk.CTkFrame(card, fg_color=BANNERS["#3a3a3a"][0], corner_radius=12)
        self.banner_box.grid(row=5, column=0, columnspan=3, sticky="ew", padx=P, pady=(8, 12))
        self.banner = ctk.CTkLabel(self.banner_box, text="Ready", font=ctk.CTkFont(size=20, weight="bold"),
                                   text_color=C["text"], anchor="w", justify="left", wraplength=900)
        self.banner.pack(fill="x", padx=22, pady=16)

        # Results table
        tf = ctk.CTkFrame(card, fg_color="transparent")
        tf.grid(row=6, column=0, columnspan=3, sticky="nsew", padx=P)
        card.grid_rowconfigure(6, weight=1)
        cols = ("file", "size", "status", "dest", "detail")
        self.tree = ttk.Treeview(tf, columns=cols, show="headings", selectmode="extended", style="Dark.Treeview")
        for c, w, label in (("file", 330, "File"), ("size", 90, "Size"), ("status", 170, "Status"),
                            ("dest", 240, "Backup"), ("detail", 200, "Detail")):
            self.tree.heading(c, text=label, anchor="w")
            self.tree.column(c, width=w, anchor="w", stretch=c in ("file", "dest", "detail"))
        vs = ctk.CTkScrollbar(tf, command=self.tree.yview, button_color=C["btn"], button_hover_color=C["btn_hover"])
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vs.pack(side="right", fill="y")
        self.tree.tag_configure("bad", foreground=C["red"])
        self.tree.tag_configure("good", foreground="#3fe08a")
        self.tree.tag_configure("fixed", foreground=C["blue"])
        self.tree.tag_configure("odd", background="#131517")
        self.empty_hint = ctk.CTkLabel(tf, text="Results will appear here after you press Verify.",
                                       text_color="#4d5257", font=ctk.CTkFont(size=13), fg_color=C["card"])
        self.empty_hint.place(relx=0.5, rely=0.5, anchor="center")

        # Bottom actions
        bottom = ctk.CTkFrame(card, fg_color="transparent")
        bottom.grid(row=7, column=0, columnspan=3, sticky="ew", padx=P, pady=(12, P))
        btn(bottom, "Select all problems", self.select_problems).pack(side="left")
        self.btn_copy = btn(bottom, "Copy selected to destination(s)", self.start_copy)
        self.btn_copy.pack(side="left", padx=10)
        ctk.CTkSwitch(bottom, text="Problems only", variable=self.problems_only, command=self.refresh_tree,
                      progress_color=C["green"], button_color=C["text"], fg_color=C["btn"],
                      text_color=C["muted"], font=ctk.CTkFont(size=13)).pack(side="left", padx=8)
        btn(bottom, "Export report…", self.export_report).pack(side="right")

        # Footer
        foot = ctk.CTkFrame(self.root, fg_color="transparent")
        foot.pack(fill="x", padx=28, pady=(0, 10))
        credit = ctk.CTkLabel(foot, text=f"{APP_NAME} {APP_VERSION}  ·  {COPYRIGHT}  ·  {WEBSITE.split('//')[1]}",
                              text_color="#5b6166", font=ctk.CTkFont(size=12), cursor="hand2", height=18)
        credit.pack(side="right")
        credit.bind("<Button-1>", open_website)

    def _render_dests(self):
        for w in self.dest_box.winfo_children():
            w.destroy()
        if not self.dests:
            ctk.CTkLabel(self.dest_box, text="No backup added yet — press Add…", text_color="#5b6166", anchor="w",
                         font=ctk.CTkFont(size=13), height=40).pack(fill="x")
            return
        for d in self.dests:
            row = ctk.CTkFrame(self.dest_box, fg_color=C["field"], corner_radius=8, border_width=1,
                               border_color=C["line"], height=40)
            row.pack(fill="x", pady=(0, 6))
            ctk.CTkLabel(row, text=d, text_color=C["text"], font=ctk.CTkFont(family=MONO, size=14),
                         anchor="w").pack(side="left", fill="x", expand=True, padx=12, pady=6)
            ctk.CTkButton(row, text="✕", width=30, height=26, corner_radius=6, fg_color="transparent",
                          hover_color=C["btn"], text_color=C["muted"],
                          command=lambda p=d: self.remove_dest(p)).pack(side="right", padx=6)

    def pick_source(self):
        d = filedialog.askdirectory(title="Choose source (card / folder)")
        if d:
            self.source.set(d)

    def add_dest(self):
        d = filedialog.askdirectory(title="Choose destination folder")
        if d and d not in self.dests:
            self.dests.append(d)
            self._render_dests()

    def remove_dest(self, path):
        if path in self.dests:
            self.dests.remove(path)
            self._render_dests()

    def set_busy(self, busy):
        st = "disabled" if busy else "normal"
        self.btn_verify.configure(state=st)
        self.btn_copy.configure(state=st)
        self.btn_cancel.configure(state="normal" if busy else "disabled")

    def set_banner(self, text, color):
        bg, fg = BANNERS.get(color, BANNERS["#3a3a3a"])
        self.banner_box.configure(fg_color=bg)
        self.banner.configure(text=text, text_color=fg)

    def do_cancel(self):
        self.cancel.set()
        self.status.configure(text="Cancelling…")

    # ---------------- worker plumbing ----------------
    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    _, done, total, text = msg
                    self.pbar.configure(progress_color=C["green"])
                    self.pbar.set(min(done / total, 1) if total else 0)
                    self.status.configure(text=text)
                elif kind == "records":
                    self.records = msg[1]
                    self.refresh_tree()
                elif kind == "update":
                    self.refresh_tree()
                elif kind == "done":
                    self.set_busy(False)
                    self.pbar.set(1)
                    self.status.configure(text=msg[1])
                    self.update_banner()
                elif kind == "update_info":
                    self.on_update_info(msg[1])
                elif kind == "error":
                    self.set_busy(False)
                    self.set_banner(msg[1], "#d12d2d")
                    messagebox.showerror(APP_NAME, msg[1])
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _progress(self, done, total, text):
        self.q.put(("progress", done, total, text))

    # ---------------- verify ----------------
    def start_verify(self):
        src = self.source.get().strip()
        dests = list(self.dests)
        if not src or not os.path.isdir(src):
            messagebox.showwarning(APP_NAME, "Choose a valid source folder.")
            return
        if not dests:
            messagebox.showwarning(APP_NAME, "Add at least one destination.")
            return
        for d in dests:
            if os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(src)):
                messagebox.showwarning(APP_NAME, "A destination is the same as the source.")
                return
        self.cancel.clear()
        self.set_busy(True)
        self.last_mode = self.mode.get()
        self.set_banner("Verifying…", "#3a3a3a")
        self.records = []
        self.refresh_tree()
        self.worker = threading.Thread(target=self._verify_worker, args=(src, dests, self.last_mode), daemon=True)
        self.worker.start()

    def _verify_worker(self, src, dests, mode):
        try:
            self._progress(0, 0, "Scanning source…")
            files = scan_source(src, self.cancel)
            if self.cancel.is_set():
                self.q.put(("done", "Cancelled."))
                return
            if not files:
                self.q.put(("error", "No files found in the source."))
                return
            total_src = sum(s for _, s in files)
            resolved = []
            for d in dests:
                r = resolve_destination(src, d, files)
                resolved.append(r)

            records = []
            # Byte budget for progress: full mode reads source once + each destination copy.
            budget = total_src * (1 + len(dests)) if mode == "full" else len(files) * len(dests)
            done = [0]
            t0 = time.time()

            def on_bytes(n):
                done[0] += n
                el = max(time.time() - t0, 0.001)
                speed = done[0] / el
                left = (budget - done[0]) / speed if speed else 0
                self._progress(done[0], budget,
                               f"{human(done[0])} / {human(budget)}  •  {human(speed)}/s  •  ~{int(left // 60)}m {int(left % 60)}s left")

            for rel, size in files:
                if self.cancel.is_set():
                    break
                src_hash = None
                src_err = None
                for d in resolved:
                    rec = {"rel": rel, "size": size, "dest_root": d, "status": OK,
                           "detail": "", "src_hash": "", "dst_hash": "", "hashed": False}
                    dp = os.path.join(d, rel)
                    try:
                        if not os.path.isfile(dp):
                            rec["status"] = MISSING
                            rec["detail"] = "Not found in destination"
                        else:
                            dsize = os.path.getsize(dp)
                            if dsize != size:
                                rec["status"] = SIZE_BAD
                                rec["detail"] = f"Destination is {human(dsize)}"
                            elif mode == "full":
                                if src_hash is None and src_err is None:
                                    try:
                                        src_hash = hash_file(os.path.join(src, rel), self.cancel, on_bytes)
                                    except InterruptedError:
                                        raise
                                    except OSError as e:
                                        src_err = str(e)
                                if src_err:
                                    rec["status"] = ERROR
                                    rec["detail"] = f"Can't read source: {src_err}"
                                else:
                                    dh = hash_file(dp, self.cancel, on_bytes)
                                    rec["src_hash"], rec["dst_hash"] = src_hash, dh
                                    rec["hashed"] = True
                                    if dh != src_hash:
                                        rec["status"] = HASH_BAD
                                        rec["detail"] = "Content differs from source"
                    except InterruptedError:
                        self.q.put(("records", records))
                        self.q.put(("done", "Cancelled — results are incomplete."))
                        return
                    except OSError as e:
                        rec["status"] = ERROR
                        rec["detail"] = str(e)
                    records.append(rec)
                    if mode == "quick":
                        on_bytes(1)

            self.q.put(("records", records))
            bad = sum(r["status"] not in GOOD for r in records)
            note = ""
            moved = [short_path(r) for d, r in zip(dests, resolved) if d != r]
            if moved:
                note = "  (used inner folder: " + "; ".join(moved) + ")"
            self.q.put(("done", f"Checked {len(files)} files ({human(total_src)}) against {len(dests)} "
                                f"destination(s) in {time.time() - t0:.0f}s. Problems: {bad}.{note}"))
        except Exception as e:  # noqa
            self.q.put(("error", f"Unexpected error: {e}"))

    # ---------------- results ----------------
    def refresh_tree(self):
        self.tree.delete(*self.tree.get_children())
        self.iid_map = {}
        only = self.problems_only.get()
        n = 0
        for i, r in enumerate(self.records):
            if only and r["status"] in GOOD:
                continue
            tag = "good" if r["status"] == OK else "fixed" if r["status"] == COPIED else "bad"
            tags = (tag, "odd") if n % 2 else (tag,)
            iid = self.tree.insert("", "end", values=(r["rel"], human(r["size"]), r["status"],
                                                      short_path(r["dest_root"]), r["detail"]), tags=tags)
            self.iid_map[iid] = i
            n += 1
        if self.records:
            self.empty_hint.place_forget()
        else:
            self.empty_hint.place(relx=0.5, rely=0.5, anchor="center")

    def select_problems(self):
        sel = [iid for iid, i in self.iid_map.items() if self.records[i]["status"] not in GOOD]
        self.tree.selection_set(sel)
        if sel:
            self.tree.see(sel[0])

    def update_banner(self):
        if not self.records:
            return
        bad = [r for r in self.records if r["status"] not in GOOD]
        if bad:
            missing = sum(r["status"] == MISSING for r in bad)
            self.set_banner(f"✖  NOT SAFE TO FORMAT — {len(bad)} problem(s) ({missing} missing). "
                            f"Select them and press “Copy selected”.", "#d12d2d")
        elif all(r["hashed"] for r in self.records):
            self.set_banner(f"✔  ALL FILES VERIFIED WITH CHECKSUM ({HASH_NAME}) — safe to format.", "#1f8a3b")
        else:
            self.set_banner("⚠  Names and sizes match. Run a Full checksum check for 100% confidence.", "#c27c0e")

    # ---------------- copy ----------------
    def start_copy(self):
        src = self.source.get().strip()
        idxs = [self.iid_map[i] for i in self.tree.selection() if i in self.iid_map]
        idxs = [i for i in idxs if self.records[i]["status"] not in GOOD]
        if not idxs:
            messagebox.showinfo(APP_NAME, "Select one or more problem files first (use “Select all problems”).")
            return
        # free space check per destination drive
        need = {}
        for i in idxs:
            r = self.records[i]
            need[r["dest_root"]] = need.get(r["dest_root"], 0) + r["size"]
        for d, n in need.items():
            try:
                os.makedirs(d, exist_ok=True)
                free = shutil.disk_usage(d).free
            except OSError as e:
                messagebox.showerror(APP_NAME, f"Can't access destination {d}:\n{e}")
                return
            if free < n:
                messagebox.showerror(APP_NAME, f"Not enough space on {d}\nNeeded {human(n)}, free {human(free)}.")
                return
        total = sum(self.records[i]["size"] for i in idxs)
        if not messagebox.askyesno(APP_NAME, f"Copy {len(idxs)} file(s) ({human(total)}) from the source?\n"
                                             "Bad copies in the destination will be replaced."):
            return
        self.cancel.clear()
        self.set_busy(True)
        self.set_banner("Copying…", "#3a3a3a")
        self.worker = threading.Thread(target=self._copy_worker, args=(src, idxs), daemon=True)
        self.worker.start()

    def _copy_worker(self, src, idxs):
        budget = sum(self.records[i]["size"] for i in idxs) * 2  # copy + verify read
        done = [0]
        t0 = time.time()

        def on_bytes(n):
            done[0] += n
            el = max(time.time() - t0, 0.001)
            self._progress(done[0], budget, f"Copying + verifying  {human(done[0] / 2)}  •  {human(done[0] / el)}/s")

        ok = fail = 0
        for i in idxs:
            if self.cancel.is_set():
                break
            r = self.records[i]
            sp = os.path.join(src, r["rel"])
            dp = os.path.join(r["dest_root"], r["rel"])
            tmp = dp + PART_SUFFIX
            try:
                os.makedirs(os.path.dirname(dp), exist_ok=True)
                h = new_hasher()
                with open(sp, "rb") as fi, open(tmp, "wb") as fo:
                    while True:
                        if self.cancel.is_set():
                            raise InterruptedError
                        b = fi.read(CHUNK)
                        if not b:
                            break
                        h.update(b)
                        fo.write(b)
                        on_bytes(len(b))
                    fo.flush()
                    os.fsync(fo.fileno())
                src_hash = h.hexdigest()
                dst_hash = hash_file(tmp, self.cancel, on_bytes)
                if dst_hash != src_hash:
                    raise IOError("checksum mismatch after copy")
                os.replace(tmp, dp)
                try:
                    shutil.copystat(sp, dp)
                except OSError:
                    pass
                r.update(status=COPIED, detail=f"{HASH_NAME} {src_hash}", src_hash=src_hash,
                         dst_hash=dst_hash, hashed=True)
                ok += 1
            except InterruptedError:
                self._cleanup(tmp)
                break
            except Exception as e:  # noqa
                self._cleanup(tmp)
                r.update(status=COPY_FAIL, detail=str(e))
                fail += 1
            self.q.put(("update",))
        msg = f"Copied and verified {ok} file(s)."
        if fail:
            msg += f" Failed: {fail}."
        if self.cancel.is_set():
            msg += " Cancelled."
        self.q.put(("update",))
        self.q.put(("done", msg))

    @staticmethod
    def _cleanup(path):
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass

    # ---------------- report ----------------
    def export_report(self):
        if not self.records:
            messagebox.showinfo(APP_NAME, "Nothing to export yet — run Verify first.")
            return
        name = os.path.basename(os.path.normpath(self.source.get())) or "offload"
        path = filedialog.asksaveasfilename(defaultextension=".csv", initialfile=f"{name}_verify_report.csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow([f"{APP_NAME} {APP_VERSION} by {AUTHOR} ({WEBSITE})", time.strftime("%Y-%m-%d %H:%M:%S"),
                        f"Source: {self.source.get()}", f"Mode: {self.last_mode}", f"Hash: {HASH_NAME}"])
            w.writerow(["Status", "File", "Size (bytes)", "Destination", "Source hash", "Destination hash", "Detail"])
            for r in self.records:
                w.writerow([r["status"], r["rel"], r["size"], r["dest_root"], r["src_hash"], r["dst_hash"], r["detail"]])
        messagebox.showinfo(APP_NAME, f"Report saved:\n{path}")


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("abharfilms.OffloadVerify")
        except Exception:  # noqa
            pass
    ctk.set_appearance_mode("dark")
    root = ctk.CTk()
    if sys.platform == "win32" and os.path.exists(resource("icon.ico")):
        def set_icon():
            try:
                root.iconbitmap(resource("icon.ico"))
            except tk.TclError:
                pass
        root.after(300, set_icon)  # after CustomTkinter sets its own default icon
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
