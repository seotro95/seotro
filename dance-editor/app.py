"""Giao diện ghép video theo danh sách nhạc."""
import time
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import tkinter as tk
from tkinter import colorchooser, filedialog, font, messagebox, simpledialog, ttk

from dance_edit import ExportCancellation, ExportStopped, FFMPEG, HIDDEN_PROCESS, probe
from batch import check_jobs, cpu_budget
from montage import (DEFAULT_WAVE_MODE, FONTS, LOGO_POSITIONS, NO_TRANSITION, RESOLUTIONS, TEXT_SIZES,
                     TRANSITIONS, WAVES,
                     hex_color, render_montage, save_keyed_wave, save_wave_sample, stream)
from preview import PreviewWindow, make_preview
from presets import WAVE_KEY_DEFAULTS, clean_name, load_preset, preset_file, preset_names, save_preset
from wave_styles import ORIGINAL_WAVES
from batch_window import BatchWindow

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None

SETTINGS = Path.home() / ".dance-editor" / "wave.json"
WAVE_LIBRARY = "isolated-19" if ORIGINAL_WAVES else "references-19"
DEFAULT_WAVE = {"wave": DEFAULT_WAVE_MODE, "wave_color": "#26CEFF", "custom_wave": "",
                "save_wave": True, "tint_custom": False}
SAVED_SETTINGS = (*DEFAULT_WAVE, "text_color", "channel_color", "transition",
                  "original_audio", *WAVE_KEY_DEFAULTS)


def play_mp4(path):
    if sys.platform == "win32":
        # Open explicitly in a browser to bypass the default media-player association.
        for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            directory = os.environ.get(variable)
            if directory:
                for executable in ("Microsoft/Edge/Application/msedge.exe",
                                   "Google/Chrome/Application/chrome.exe"):
                    browser = Path(directory) / executable
                    if browser.is_file():
                        subprocess.Popen([str(browser), path.as_uri()])
                        return
    player = shutil.which("ffplay")
    if player:
        subprocess.Popen([player, "-loglevel", "warning", "-autoexit", str(path)], **HIDDEN_PROCESS)
    elif sys.platform == "win32":
        os.startfile(path)
    else:
        launcher = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.Popen([launcher, str(path)])


class CropDialog(simpledialog.Dialog):
    def body(self, parent):
        choices = (("Bắt đầu (giây)", "2"), ("Độ dài (giây)", "8"),
                   ("Trái (%)", "22"), ("Trên (%)", "56"),
                   ("Rộng (%)", "58"), ("Cao (%)", "23"))
        self.entries = []
        ttk.Label(parent, text="Chọn vùng chứa sóng trên nền đen.").grid(
            row=0, column=0, columnspan=2, pady=(0, 8))
        for row, (label, value) in enumerate(choices, 1):
            ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8))
            entry = ttk.Entry(parent, width=10)
            entry.insert(0, value)
            entry.grid(row=row, column=1, sticky="w", pady=2)
            self.entries.append(entry)
        return self.entries[0]

    def validate(self):
        try:
            self.result = [float(entry.get().replace(",", ".")) for entry in self.entries]
        except ValueError:
            messagebox.showerror("Thông số", "Hãy nhập số cho vùng và thời gian cắt.", parent=self)
            return False
        return True


def media_time(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def inspect_media(path, video):
    info = probe(path, timeout=8)
    selected = stream(info, path, "video" if video else "audio")
    seconds = None
    for value in (selected.get("duration"), info.get("format", {}).get("duration")):
        try:
            value = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(value) and value > 0:
            seconds = value
            break
    thumbnail = b""
    if video:
        # Use a frame that survives the automatic one-second trim when available.
        starts = (1.0, 0) if seconds is not None and seconds > 1.15 else (0,)
        for start in starts:
            try:
                result = subprocess.run(
                    FFMPEG + ["-ss", str(start), "-threads", "1", "-i", str(path),
                              "-map", f"0:{selected['index']}", "-frames:v", "1",
                              "-filter_threads", "1", "-vf",
                              "scale=72:40:force_original_aspect_ratio=decrease,"
                              "pad=72:40:(ow-iw)/2:(oh-ih)/2,setsar=1",
                              "-c:v", "png", "-threads", "1", "-f", "image2pipe", "pipe:1"],
                    capture_output=True, timeout=8, **HIDDEN_PROCESS)
            except (OSError, subprocess.TimeoutExpired):
                break
            if result.returncode == 0 and result.stdout:
                thumbnail = result.stdout
                break
    return seconds, thumbnail


class MediaList(ttk.Frame):
    def __init__(self, parent, title, extensions, drag, *, entry_label, video=False, on_change=None):
        super().__init__(parent, padding=8)
        self.extensions = extensions
        self.paths = []
        self.video = video
        self.on_change = on_change
        self.plays = {}
        self.empty_timing = "Tổng video nguồn: 00:00:00" if video else "MP4 dự kiến: chờ thêm nhạc"
        self.items = {}
        self.seconds = {}
        self.thumbnails = {}
        self.scan_jobs = Queue()
        self.scan_results = Queue()
        self.scan_worker = None
        self.scan_timer = None
        self.pending_scans = 0
        self.entry_label = entry_label
        self.position_label = f"Đổi số {entry_label.lower()}"
        self.dragged_row = None
        self.drag_select = False
        self.drag_start_y = 0
        self.reordering = False
        self.drag_scroll = None
        self.drag_pointer_y = 0
        ttk.Label(self, text=title).pack(anchor="w", pady=(0, 4))
        rows = ttk.Frame(self)
        rows.pack(fill="both", expand=True)
        rows.columnconfigure(0, weight=1)
        rows.rowconfigure(0, weight=1)
        self.list = ttk.Treeview(rows, columns=("move", "duration", "name"), height=4 if video else 8,
                                 selectmode="extended", show="tree headings" if video else "headings")
        if video:
            style = ttk.Style(self)
            style.configure("Video.Treeview", rowheight=46)
            self.list.configure(style="Video.Treeview")
            self.list.heading("#0", text="Hình")
            self.list.column("#0", width=92, minwidth=92, stretch=False)
        self.list.heading("move", text="↕")
        self.list.column("move", width=32, minwidth=32, stretch=False, anchor="center")
        self.list.heading("name", text="Tên video" if video else "Tên bài hát", anchor="w")
        self.list.column("name", width=315, minwidth=180)
        self.list.heading("duration", text="Thời lượng")
        self.list.column("duration", width=95, minwidth=95, stretch=False, anchor="center")
        self.row_font = font.Font(root=self, font=ttk.Style(self).lookup("Treeview", "font") or "TkDefaultFont")
        self.list.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(rows, orient="vertical", command=self.list.yview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal = ttk.Scrollbar(rows, orient="horizontal", command=self.list.xview)
        horizontal.grid(row=1, column=0, sticky="ew")
        self.list.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.list.bind("<ButtonPress-1>", self.start_reorder)
        self.list.bind("<B1-Motion>", self.reorder)
        self.list.bind("<ButtonRelease-1>", self.finish_reorder)
        self.list.bind("<Double-Button-1>", self.edit_clicked_position)
        self.list.bind("<Return>", self.edit_selected_position)
        self.list.bind("<Control-a>", self.select_all)
        if sys.platform == "darwin":
            self.list.bind("<Command-a>", self.select_all)
        self.list.bind("<Delete>", self.delete_selected)
        self.list.bind("<Destroy>", self.stop_scroll, add="+")
        self.bind("<Destroy>", self.stop_inspection, add="+")
        if drag:
            self.list.drop_target_register(DND_FILES)
            self.list.dnd_bind("<<Drop>>", lambda event: self.add(self.tk.splitlist(event.data)))
        summary = ttk.Frame(self)
        summary.pack(fill="x", pady=(5, 0))
        self.timing = ttk.Label(summary)
        self.timing.pack(side="left")
        ttk.Button(summary, text="Chọn tất cả", command=self.select_all).pack(side="right")
        self.update_timing()
        actions = ttk.Frame(self)
        actions.pack(anchor="w", pady=(5, 0))
        ttk.Button(actions, text="Thêm tệp…", command=self.browse).pack(side="left")
        if self.video:
            ttk.Button(actions, text="Thêm thư mục…", command=self.browse_folder).pack(side="left", padx=(4, 0))
        ttk.Button(actions, text="Xóa mục", command=self.remove).pack(side="left", padx=4)
        ttk.Button(actions, text="↑", width=3, command=lambda: self.move(-1)).pack(side="left")
        ttk.Button(actions, text="↓", width=3, command=lambda: self.move(1)).pack(side="left")
        ttk.Button(actions, text=self.position_label + "…", command=self.edit_selected_position).pack(
            side="left", padx=(6, 0))
        if video:
            ttk.Button(actions, text="Lượt phát…", command=self.edit_plays).pack(side="left", padx=(5, 0))

    def browse(self):
        self.add(filedialog.askopenfilenames(filetypes=[("Tệp phù hợp", " ".join(sorted(self.extensions))),
                                                       ("Tất cả", "*")]))

    def browse_folder(self):
        parent = self.winfo_toplevel()
        folder = filedialog.askdirectory(parent=parent, title="Chọn thư mục video", mustexist=True)
        if not folder:
            return
        try:
            paths = [path for path in Path(folder).iterdir()
                     if f"*{path.suffix.lower()}" in self.extensions and path.is_file()]
        except OSError as error:
            messagebox.showerror("Thêm thư mục video", str(error), parent=parent)
            return
        if not paths:
            messagebox.showinfo("Thêm thư mục video", "Thư mục này không có video được hỗ trợ.", parent=parent)
            return
        self.add(sorted(paths, key=lambda path: (
            [int(part) if part.isdecimal() else part for part in re.split(r"(\d+)", path.name.casefold())],
            path.name)))

    def add(self, values):
        previous_count = len(self.paths)
        for value in values:
            path = Path(value)
            if path.is_file() and path not in self.paths:
                self.paths.append(path)
                label = f"{self.entry_label} {len(self.paths)}.  {path.name}"
                item = self.list.insert("", "end", values=("↕", "…", label))
                self.items[path] = item
                self.scan_jobs.put((path, item))
                self.pending_scans += 1
        if self.pending_scans and self.scan_timer is None:
            if self.scan_worker is None:
                self.scan_worker = Thread(target=self.inspect_queue, daemon=True)
                self.scan_worker.start()
            self.scan_timer = self.after(60, self.receive_inspections)
        if len(self.paths) != previous_count:
            self.resize_names()
            self.update_timing()
            if self.on_change:
                self.on_change()

    def inspect_queue(self):
        while (job := self.scan_jobs.get()) is not None:
            path, item = job
            try:
                seconds, thumbnail = inspect_media(path, self.video)
            except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
                seconds, thumbnail = None, b""
            self.scan_results.put((path, item, seconds, thumbnail))

    def receive_inspections(self):
        for _ in range(12):
            try:
                path, item, seconds, thumbnail = self.scan_results.get_nowait()
            except Empty:
                break
            self.pending_scans -= 1
            if self.items.get(path) == item:
                self.seconds[path] = seconds
                self.list.set(item, "duration", media_time(seconds) if seconds is not None else "—")
                if thumbnail:
                    try:
                        self.thumbnails[path] = tk.PhotoImage(master=self, data=thumbnail, format="png")
                    except tk.TclError:
                        continue
                    self.list.item(item, image=self.thumbnails[path])
        self.update_timing()
        self.scan_timer = self.after(60, self.receive_inspections) if self.pending_scans else None

    def stop_inspection(self, _event):
        if self.scan_timer is not None:
            self.after_cancel(self.scan_timer)
        if self.scan_worker is not None:
            while True:
                try:
                    self.scan_jobs.get_nowait()
                except Empty:
                    break
            self.scan_jobs.put(None)

    def update_timing(self):
        if not self.paths:
            label = self.empty_timing
        else:
            heading = "Tổng video nguồn" if self.video else "MP4 dự kiến theo nhạc"
            if len(self.seconds) < len(self.paths):
                label = f"{heading}: đang đọc…"
            elif any(value is None for value in self.seconds.values()):
                label = f"{heading}: chưa đủ thông tin"
            else:
                label = f"{heading}: {media_time(sum(self.seconds.values()))}"
        self.timing.configure(text=label)

    def renumber(self, first, last):
        for index in range(first, last):
            path = self.paths[index]
            plays = self.plays.get(path, 1)
            prefix = f"{self.entry_label} {index + 1} ×{plays}" if plays > 1 else f"{self.entry_label} {index + 1}"
            self.list.set(self.items[path], "name", f"{prefix}.  {path.name}")

    def resize_names(self):
        number = "9" * len(str(len(self.paths)))
        width = max((self.row_font.measure(f"{self.entry_label} {number}"
                                           f"{' ×20' if path in self.plays else ''}.  {path.name}")
                     for path in self.paths), default=0) + 14
        self.list.column("name", width=max(315, width), minwidth=max(180, width))

    def selection(self):
        return sorted(self.list.index(item) for item in self.list.selection())

    def remove(self, *, all_items=False):
        self.finish_reorder()
        selection = range(len(self.paths)) if all_items else self.selection()
        for index in reversed(selection):
            path = self.paths.pop(index)
            self.list.delete(self.items.pop(path))
            self.seconds.pop(path, None)
            self.thumbnails.pop(path, None)
            self.plays.pop(path, None)
        if selection:
            self.renumber(selection[0], len(self.paths))
            self.resize_names()
            self.update_timing()
            if self.on_change:
                self.on_change()

    def select_all(self, _event=None):
        self.finish_reorder()
        self.list.selection_set(self.list.get_children())
        self.list.focus_set()
        return "break"

    def delete_selected(self, _event):
        self.remove()
        return "break"

    def move(self, delta):
        selection = self.selection()
        if len(selection) == 1:
            self.move_row(selection[0], selection[0] + delta)

    def move_row(self, old, new):
        if old != new and 0 <= new < len(self.paths):
            path = self.paths.pop(old)
            self.paths.insert(new, path)
            item = self.items[path]
            self.list.move(item, "", new)
            self.renumber(min(old, new), max(old, new) + 1)
            self.list.selection_set(item)
            self.list.focus(item)
            if not self.reordering:
                self.list.see(item)
                if self.on_change:
                    self.on_change()

    def edit_plays(self):
        rows = self.selection()
        parent = self.winfo_toplevel()
        if not rows:
            messagebox.showinfo("Lượt phát", "Chọn video cần lặp trong danh sách.", parent=parent)
            return
        count = simpledialog.askinteger(
            "Lượt phát", "Nhập tổng số lượt phát cho video đã chọn. 1 là phát một lần.",
            initialvalue=self.plays.get(self.paths[rows[0]], 1), minvalue=1, maxvalue=20, parent=parent)
        if count is None:
            return
        for row in rows:
            path = self.paths[row]
            if count > 1:
                self.plays[path] = count
            else:
                self.plays.pop(path, None)
        self.renumber(rows[0], rows[-1] + 1)
        self.resize_names()
        if self.on_change:
            self.on_change()

    def row_at(self, y):
        item = self.list.identify_row(y)
        return self.list.index(item) if item else None

    def edit_selected_position(self, _event=None):
        selection = self.selection()
        if len(selection) == 1:
            self.edit_position(selection[0])
        else:
            messagebox.showinfo(self.position_label, "Chọn một mục trong danh sách.",
                                parent=self.winfo_toplevel())
        return "break"

    def edit_clicked_position(self, event):
        index = self.row_at(event.y)
        if index is not None:
            self.edit_position(index)
        return "break"

    def edit_position(self, old):
        self.finish_reorder()
        name = self.paths[old].name
        position = simpledialog.askinteger(
            self.position_label,
            f"{self.entry_label} {old + 1} · {name}\n\nNhập vị trí mới từ 1 đến {len(self.paths)}.",
            initialvalue=old + 1, minvalue=1, maxvalue=len(self.paths), parent=self.winfo_toplevel())
        if position is not None:
            self.move_row(old, position - 1)
        self.list.focus_set()

    def start_reorder(self, event):
        self.finish_reorder()
        if event.state & 0x0004 or not self.paths:
            return
        region = self.list.identify_region(event.x, event.y)
        if region in ("heading", "separator"):
            return
        self.dragged_row = self.row_at(event.y)
        self.drag_select = (self.dragged_row is None or bool(event.state & 0x0001)
                            or (not self.video and self.list.identify_column(event.x) != "#1"))
        if self.dragged_row is None:
            self.dragged_row = self.drag_row_at(event.y)
        self.drag_start_y = event.y

    def reorder(self, event):
        if self.dragged_row is None or (not self.reordering and abs(event.y - self.drag_start_y) < 5):
            return
        if not self.reordering:
            if not self.drag_select:
                self.list.configure(cursor="fleur")
        self.reordering = True
        self.drag_pointer_y = event.y
        self.update_drag_rows()
        if self.scroll_direction():
            self.schedule_scroll()
        else:
            self.stop_scroll()
        return "break"

    def drag_row_at(self, y):
        target = self.row_at(y)
        if target is None:
            top, bottom = self.list.yview()
            count = len(self.paths)
            target = round(top * count) if y < 26 else round(bottom * count) - 1
            target = max(0, min(count - 1, target))
        return target

    def update_drag_rows(self):
        target = self.drag_row_at(self.drag_pointer_y)
        if self.drag_select:
            first, last = sorted((self.dragged_row, target))
            self.list.selection_set(self.list.get_children()[first:last + 1])
        else:
            self.move_row(self.dragged_row, target)
            self.dragged_row = target

    def scroll_direction(self):
        top, bottom = self.list.yview()
        if self.drag_pointer_y < 32 and top > 0:
            return -1
        if self.drag_pointer_y > self.list.winfo_height() - 11 and bottom < 1:
            return 1
        return 0

    def schedule_scroll(self):
        if self.drag_scroll is None:
            self.drag_scroll = self.after(115, self.scroll_while_dragging)

    def scroll_while_dragging(self):
        self.drag_scroll = None
        direction = self.scroll_direction()
        if self.reordering and direction:
            self.list.yview_scroll(direction, "units")
            self.update_drag_rows()
            self.schedule_scroll()

    def stop_scroll(self, _event=None):
        if self.drag_scroll is not None:
            self.after_cancel(self.drag_scroll)
            self.drag_scroll = None

    def finish_reorder(self, _event=None):
        self.stop_scroll()
        active = self.reordering
        self.dragged_row = None
        self.reordering = False
        if active:
            self.list.configure(cursor="")
            if self.on_change and not self.drag_select:
                self.on_change()
            return "break"


class MontageApp(ttk.Frame):
    def __init__(self, root, drag):
        shell = ttk.Frame(root)
        shell.pack(fill="both", expand=True)
        shell.rowconfigure(0, weight=1)
        shell.columnconfigure(0, weight=1)
        viewport = tk.Canvas(shell, width=1090, height=800, highlightthickness=0)
        viewport.grid(row=0, column=0, sticky="nsew")
        vy = ttk.Scrollbar(shell, orient="vertical", command=viewport.yview)
        vx = ttk.Scrollbar(shell, orient="horizontal", command=viewport.xview)
        vy.grid(row=0, column=1, sticky="ns")
        vx.grid(row=1, column=0, sticky="ew")
        viewport.configure(yscrollcommand=vy.set, xscrollcommand=vx.set)
        super().__init__(viewport, padding=10)
        self.viewport = viewport
        window = viewport.create_window(0, 0, window=self, anchor="nw")
        def layout(_event=None):
            viewport.itemconfigure(window, width=max(viewport.winfo_width(), self.winfo_reqwidth()),
                                    height=max(viewport.winfo_height(), self.winfo_reqheight()))
            viewport.configure(scrollregion=viewport.bbox("all"))
        self.bind("<Configure>", layout)
        viewport.bind("<Configure>", layout)
        def scroll(event):
            if event.widget.winfo_toplevel() != root:
                return
            if event.widget.winfo_class() in ("Treeview", "Text", "TCombobox", "TSpinbox"):
                return
            direction = -1 if event.num == 4 or event.delta > 0 else 1
            viewport.yview_scroll(direction, "units")
            return "break"
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            root.bind(event, scroll, add="+")
        root.bind("<Next>", lambda _: viewport.yview_scroll(1,"pages"))
        root.bind("<Prior>", lambda _: viewport.yview_scroll(-1,"pages"))
        self.columnconfigure((0, 1), weight=1)
        self.rowconfigure(1, weight=1, minsize=155)
        self.rowconfigure(2, weight=2, minsize=170)
        self.events = Queue()
        self.library_running = False
        self.export_running = False
        self.active_export = None
        self.export_cancel = None
        self.preview_running = False
        self.event_timer = None
        self.last_mp4 = None
        self.preview_window = None
        self.preview_pending = False
        self.preset_name = tk.StringVar()
        self.selected_preset = tk.StringVar()
        self.preset_notice = tk.StringVar()
        self.preset_folder = SETTINGS.parent / "presets"
        self.wave_width_percent = 0
        self.wave_height_percent = 0
        self.wave_center_x = None
        self.wave_center_y = None
        self.batch_window = None
        self.pending_save = None
        self.preview_update_timer = None
        try:
            saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        if saved.get("wave_library") != WAVE_LIBRARY:
            for key in DEFAULT_WAVE:
                if key != "save_wave":
                    saved.pop(key, None)
        prior_wave = saved.get("wave", DEFAULT_WAVE_MODE)
        self.wave = tk.StringVar(value=prior_wave if prior_wave in WAVES else DEFAULT_WAVE_MODE)
        self.wave_color = tk.StringVar(value=saved.get("wave_color", DEFAULT_WAVE["wave_color"]))
        self.custom_wave = tk.StringVar(value=saved.get("custom_wave", ""))
        self.save_wave = tk.BooleanVar(value=saved.get("save_wave") is not False)
        self.tint_custom = tk.BooleanVar(value=saved.get("tint_custom") is True)
        self.original_audio = tk.BooleanVar(value=saved.get("original_audio") is True)
        self.wave_key = tk.BooleanVar(value=saved.get("wave_key") is True)
        self.wave_key_color = tk.StringVar(value=saved.get("wave_key_color", "#000000"))
        self.wave_key_similarity = tk.StringVar(value=saved.get("wave_key_similarity", .10))
        self.wave_key_blend = tk.StringVar(value=saved.get("wave_key_blend", WAVE_KEY_DEFAULTS["wave_key_blend"]))
        self.wave_sharpen = tk.BooleanVar(value=saved.get("wave_sharpen", True) is not False)
        self.text_color = tk.StringVar(value=saved.get("text_color", "#FFFF00"))
        self.channel_color = tk.StringVar(value=saved.get("channel_color", "#FFC24A"))
        self.title_size = tk.StringVar(value=str(TEXT_SIZES["title"]))
        self.channel_size = tk.StringVar(value=str(TEXT_SIZES["channel"]))
        self.title_position = None
        self.title_alternate_position = None
        self.channel_position = None
        self.logo = tk.StringVar()
        self.logo_position = tk.StringVar(value="Trên phải")
        self.logo_size = tk.StringVar(value="12")
        self.wave_note = tk.StringVar()
        self.wave_save_notice = tk.StringVar()
        self.wave_save_name = tk.StringVar(value=Path(self.custom_wave.get()).stem)
        self.wave_library = SETTINGS.parent / "waves"
        self.move_minutes = tk.StringVar(value="1")
        self.channel_label = tk.StringVar()
        self.title_value = tk.StringVar()
        self.fast = tk.BooleanVar(value=True)
        self.loop_wave = tk.BooleanVar(value=True)
        self.title_loop = tk.BooleanVar(value=True)
        self.fps = tk.StringVar(value="24")
        self.style = tk.StringVar(value="Đậm")
        self.font = tk.StringVar()
        self.resolution = tk.StringVar(value="1080p")
        prior_transition = saved.get("transition")
        if not isinstance(prior_transition, str) or prior_transition not in TRANSITIONS:
            prior_transition = NO_TRANSITION
        self.transition = tk.StringVar(value=prior_transition)
        self.trim_start = tk.StringVar(value="1")
        self.trim_end = tk.StringVar(value="0")
        self.ping_pong = tk.BooleanVar(value=False)
        self.repeat_video = None
        self.aspect = tk.StringVar(value="16:9")
        self.status = tk.StringVar(value="Thả tệp vào danh sách tương ứng hoặc dùng nút Thêm tệp."
                                   if drag else "Dùng Thêm tệp để chọn video và nhạc.")
        ttk.Label(self, text="Dance Editor", font=("TkDefaultFont", 19, "bold")).grid(
            row=0, column=0, sticky="w")
        ttk.Button(self, text="↓ Đến phần xuất MP4", command=lambda: viewport.yview_moveto(1)).grid(
            row=0, column=0, sticky="e")
        ttk.Button(self, text="Xóa cả hai danh sách", command=self.clear_media).grid(
            row=0, column=1, sticky="e")
        media = ttk.Panedwindow(self, orient="horizontal")
        media.grid(row=1, column=0, columnspan=2, sticky="nsew")
        self.videos = MediaList(media, "Video · kéo để xếp thứ tự",
                                {"*.mp4", "*.mov", "*.mkv", "*.webm"}, drag, entry_label="Video",
                                video=True, on_change=self.update_repeat_choices)
        self.tracks = MediaList(media, "Nhạc · kéo tên để chọn nhiều bài, kéo ↕ để đổi thứ tự",
                                {"*.mp3", "*.wav", "*.m4a", "*.aac", "*.flac", "*.ogg"},
                                drag, entry_label="Bài")
        media.add(self.videos, weight=1)
        media.add(self.tracks, weight=1)

        settings = ttk.Frame(self)
        settings.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=6)
        settings.columnconfigure((0, 1), weight=1)
        ttk.Button(settings, text="↑ Danh sách", command=lambda: viewport.yview_moveto(0)).grid(
            row=3, column=1, sticky="e")
        wave_panel = ttk.LabelFrame(settings, text="Sóng nhạc", padding=8)
        wave_panel.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=6)
        wave_selector = self.combo(wave_panel, "Chọn sóng", self.wave, WAVES, 0)
        wave_selector.bind("<<ComboboxSelected>>", lambda _event: self.custom_wave.set(""))
        self.color(wave_panel, "Màu sóng", self.wave_color, 1)
        ttk.Checkbutton(wave_panel, text="Dùng màu tùy chỉnh", variable=self.tint_custom).grid(
            row=2, column=0, columnspan=2, sticky="w")
        ttk.Button(wave_panel, text="Chọn lớp sóng…", command=self.pick_wave).grid(row=3, column=0, sticky="w")
        ttk.Button(wave_panel, text="Dùng mẫu đang chọn", command=lambda: self.custom_wave.set("")
                   ).grid(row=3, column=1, sticky="w")
        self.import_button = ttk.Button(wave_panel, text="Cắt và lưu mẫu từ clip…", command=self.import_sample)
        self.import_button.grid(row=4, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(wave_panel, textvariable=self.wave_note, wraplength=285).grid(
            row=5, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(wave_panel, text="Lưu thêm MOV (tắt để chỉ xuất MP4 nhanh hơn)", variable=self.save_wave).grid(
            row=6, column=0, columnspan=2, sticky="w")

        ttk.Checkbutton(wave_panel, text="Tăng nét và độ rực của sóng", variable=self.wave_sharpen).grid(
            row=7, column=0, columnspan=2, sticky="w")

        ttk.Button(wave_panel, text="Xóa sóng", command=self.remove_preview_wave).grid(
            row=4, column=1, sticky="e")
        self.import_button.grid_configure(columnspan=1)
        text_panel = ttk.LabelFrame(settings, text="Văn bản / tên kênh", padding=8)
        text_panel.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=6)
        self.title_text, _ = self.build_text_fields(text_panel)

        logo_panel = ttk.LabelFrame(settings, text="Ảnh / logo kênh", padding=8)
        logo_panel.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        ttk.Button(logo_panel, text="Chọn ảnh hoặc logo…",
                   command=lambda: self.pick(self.logo, [("Ảnh", "*.png *.jpg *.jpeg *.webp *.bmp")])
                   ).grid(row=0, column=0, sticky="w")
        ttk.Button(logo_panel, text="Bỏ ảnh", command=lambda: self.logo.set("")
                   ).grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(logo_panel, textvariable=self.logo, wraplength=310
                  ).grid(row=0, column=2, columnspan=4, sticky="w")
        ttk.Label(logo_panel, text="Vị trí").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Combobox(logo_panel, textvariable=self.logo_position, values=list(LOGO_POSITIONS),
                     state="readonly", width=12).grid(row=1, column=1, sticky="w")
        ttk.Label(logo_panel, text="Kích thước (%)").grid(row=1, column=2, padx=6)
        ttk.Entry(logo_panel, textvariable=self.logo_size, width=6).grid(row=1, column=3, sticky="w")

        video_settings = ttk.LabelFrame(settings, text="Cắt và lặp video", padding=8)
        video_settings.grid(row=0, column=0, columnspan=2, sticky="ew")
        for col, label, variable in ((0, "Cắt đầu (giây)", self.trim_start), (2, "Cắt cuối (giây)", self.trim_end)):
            ttk.Label(video_settings, text=label).grid(row=0, column=col, padx=(0, 5), sticky="w")
            ttk.Combobox(video_settings, textvariable=variable, values=(0, 1, 2),
                         state="readonly", width=4).grid(row=0, column=col+1, padx=(0, 12), sticky="w")
        ttk.Label(video_settings, text="Lặp khi còn nhạc").grid(row=0, column=4, padx=(0, 5), sticky="w")
        self.repeat_picker = ttk.Combobox(video_settings, state="readonly", width=26)
        self.repeat_picker.grid(row=0, column=5, sticky="w")
        self.repeat_picker.bind("<<ComboboxSelected>>", self.choose_repeat_video)
        ttk.Checkbutton(video_settings, text="Lặp xuôi–ngược", variable=self.ping_pong).grid(
            row=0, column=6, padx=(12, 0), sticky="w")
        self.update_repeat_choices()

        export = ttk.Frame(self)
        export.grid(row=4, column=0, columnspan=2, sticky="ew", pady=6)
        self.combo(export, "Độ phân giải", self.resolution, RESOLUTIONS, 0)
        self.combo(export, "Khung hình", self.aspect, ("16:9", "9:16"), 1)
        self.combo(export, "Khung hình/giây", self.fps, ("24", "15"), 2)
        ttk.Checkbutton(export, text="Xuất nhanh · Lớp 16", variable=self.fast).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(export, text="Lặp sóng từ đầu mỗi vòng hình khi chữ đứng yên",
                        variable=self.loop_wave).grid(row=6, column=0, columnspan=4, sticky="w")
        ttk.Checkbutton(export, text="Tăng tốc chữ đổi chỗ · lặp cả sóng riêng (có thể cắt cảnh)",
                        variable=self.title_loop).grid(row=7, column=0, columnspan=4, sticky="w")
        ttk.Button(export, text="Đặt Turbo · chữ đứng yên", command=self.turbo).grid(
            row=8, column=0, columnspan=2, sticky="w")
        ttk.Label(export, text="Lặp hình và sóng, chỉ xuất MP4").grid(row=8, column=2, columnspan=2)
        self.button = ttk.Button(export, text="Tự động edit và xuất MP4", command=self.export)
        self.button.grid(row=0, column=2, rowspan=2, padx=10)
        ttk.Button(export, text="Xem MP4", command=self.preview).grid(row=0, column=3)
        self.preview_button = ttk.Button(export, text="Xem thử trong tool", command=self.show_preview)
        self.preview_button.grid(row=1, column=3)
        ttk.Button(export, text="Hàng đợi · 10 video", command=self.open_batch).grid(
            row=2, column=2, columnspan=2, sticky="ew", padx=10)
        ttk.Button(export, text="Thêm vào hàng chờ…", command=self.queue_current).grid(
            row=3, column=2, sticky="ew", padx=10)
        self.stop_button = ttk.Button(export, text="Dừng xuất", command=self.stop_export, state="disabled")
        self.stop_button.grid(row=3, column=3, sticky="ew")
        self.combo(export, "Chuyển cảnh", self.transition, TRANSITIONS, 4)
        ttk.Label(export, text="Âm thanh video gốc").grid(row=4, column=2, sticky="e", padx=(10, 6))
        self.audio_picker = ttk.Combobox(export, values=("Bật", "Tắt"), state="readonly", width=7)
        self.audio_picker.grid(row=4, column=3, sticky="w")
        self.audio_picker.bind("<<ComboboxSelected>>",
                               lambda _: self.original_audio.set(self.audio_picker.current() == 0))
        self.build_preset_controls(export).grid(row=5, column=0, columnspan=4, sticky="ew", pady=(5, 0))
        ttk.Label(self, textvariable=self.status, wraplength=620).grid(row=5, column=0, columnspan=2, sticky="w")
        self.export_status = tk.StringVar()
        self.export_note = ttk.Label(self, textvariable=self.export_status, wraplength=620)
        self.export_note.grid(row=6, column=0, columnspan=2, sticky="w")
        self.export_note.grid_remove()
        for key in SAVED_SETTINGS:
            getattr(self, key).trace_add("write", self.schedule_settings_save)
        for variable in (self.wave, self.custom_wave):
            variable.trace_add("write", self.describe_wave)
        self.describe_wave()
        for variable in (self.title_value, self.channel_label, self.text_color, self.channel_color,
                         self.style, self.font, self.move_minutes, self.title_size, self.channel_size,
                         self.wave, self.wave_color, self.custom_wave, self.tint_custom, self.transition,
                         self.original_audio, self.trim_start, self.trim_end,
                         *(getattr(self, key) for key in WAVE_KEY_DEFAULTS)):
            variable.trace_add("write", self.schedule_preview_update)
        self.original_audio.trace_add("write", self.update_audio_timing)
        self.ping_pong.trace_add("write", self.update_ping_pong)
        self.update_audio_timing()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def update_audio_timing(self, *_):
        enabled = self.original_audio.get()
        self.audio_picker.current(0 if enabled else 1)
        self.tracks.empty_timing = ("MP4 dự kiến theo thời lượng video" if enabled
                                    else "MP4 dự kiến: chờ thêm nhạc")
        self.tracks.update_timing()

    def clear_media(self):
        self.videos.remove(all_items=True)
        self.tracks.remove(all_items=True)

    def update_repeat_choices(self):
        self.repeat_picker.configure(values=["Cả danh sách", *(
            f"Video {i} · {path.name}" for i, path in enumerate(self.videos.paths, 1))])
        if self.repeat_video not in self.videos.paths:
            self.repeat_video = None
        self.repeat_picker.current(self.videos.paths.index(self.repeat_video) + 1 if self.repeat_video else 0)
        self.schedule_preview_update()

    def choose_repeat_video(self, _event):
        selection = self.repeat_picker.current()
        self.repeat_video = self.videos.paths[selection - 1] if selection > 0 else None
        self.schedule_preview_update()

    def update_ping_pong(self, *_):
        self.repeat_picker.configure(state="disabled" if self.ping_pong.get() else "readonly")
        self.schedule_layout_preview()

    def build_preset_controls(self, parent):
        bar = ttk.Frame(parent)
        ttk.Label(bar, text="Tên mẫu").grid(row=0, column=0, sticky="w", padx=(0, 5))
        entry = ttk.Entry(bar, textvariable=self.preset_name, width=16)
        entry.grid(row=0, column=1, sticky="ew")
        entry.bind("<Return>", lambda _: self.save_named_preset(parent))
        ttk.Button(bar, text="Lưu mẫu", command=lambda: self.save_named_preset(parent)).grid(
            row=0, column=2, padx=(4, 12))
        ttk.Label(bar, text="Mẫu đã lưu").grid(row=0, column=3, padx=(0, 5))
        chooser = ttk.Combobox(bar, textvariable=self.selected_preset, state="readonly", width=16,
                               values=preset_names(self.preset_folder))
        chooser.configure(postcommand=lambda: chooser.configure(values=preset_names(self.preset_folder)))
        chooser.grid(row=0, column=4, sticky="ew")
        chooser.bind("<<ComboboxSelected>>", lambda _: self.load_named_preset(parent))
        ttk.Button(bar, text="Áp dụng", command=lambda: self.load_named_preset(parent)).grid(
            row=0, column=5, padx=(4, 0))
        ttk.Button(bar, text="Xóa mẫu", command=lambda: self.delete_named_preset(parent)).grid(
            row=0, column=6, padx=(4, 0))
        ttk.Label(bar, textvariable=self.preset_notice, wraplength=580).grid(
            row=1, column=0, columnspan=7, sticky="w")
        bar.columnconfigure(1, weight=1)
        bar.columnconfigure(4, weight=1)
        return bar

    def delete_named_preset(self, parent):
        if self.library_running:
            self.preset_notice.set("Đợi thao tác lưu mẫu hiện tại hoàn tất.")
            return
        name = self.selected_preset.get()
        if not name:
            self.preset_notice.set("Chọn mẫu đã lưu cần xóa.")
            return
        if not messagebox.askyesno("Xóa mẫu", f"Xóa mẫu “{name}” khỏi danh sách đã lưu?", parent=parent):
            return
        try:
            preset_file(self.preset_folder, name).unlink(missing_ok=True)
        except (OSError, ValueError) as error:
            messagebox.showerror("Xóa mẫu", str(error), parent=parent)
            return
        self.selected_preset.set("")
        if self.preset_name.get().casefold() == name.casefold():
            self.preset_name.set("")
        self.preset_notice.set(f"Đã xóa mẫu “{name}”.")

    def save_named_preset(self, parent):
        if self.library_running:
            self.preset_notice.set("Đợi thao tác lưu mẫu hiện tại hoàn tất.")
            return
        try:
            name = clean_name(self.preset_name.get())
            options = self.options()
            options.update(fps=int(self.fps.get()), fast=self.fast.get(), loop_wave=self.loop_wave.get(), title_loop=self.title_loop.get(), save_wave=self.save_wave.get())
            replace = preset_file(self.preset_folder, name).exists()
        except (OSError, ValueError) as error:
            messagebox.showerror("Lưu mẫu", str(error), parent=parent)
            return
        if replace and not messagebox.askyesno("Lưu mẫu", f"Thay nội dung mẫu “{name}”?", parent=parent):
            return
        self.preset_notice.set("Đang lưu mẫu…")
        self.begin_work("Đang lưu mẫu bố cục…")

        def worker():
            try:
                saved = save_preset(self.preset_folder, name, options, replace=replace)
                self.events.put(("preset_saved", saved))
            except (OSError, ValueError, TypeError) as error:
                self.events.put(("preset_error", str(error)))

        Thread(target=worker, daemon=True).start()

    def load_named_preset(self, parent):
        name = self.selected_preset.get()
        if not name:
            self.preset_notice.set("Chọn một mẫu đã lưu.")
            return
        try:
            options = load_preset(self.preset_folder, name)
            if (options["wave"] not in WAVES or options["resolution"] not in RESOLUTIONS
                    or options["style"] not in FONTS or options["logo_position"] not in LOGO_POSITIONS
                    or options["transition"] not in TRANSITIONS):
                raise ValueError("Một thiết lập của mẫu chưa có trong bản Dance Editor này.")
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Mở mẫu", str(error), parent=parent)
            return
        for key in ("resolution", "fps", "fast", "loop_wave", "title_loop", "transition", "save_wave", "wave", "wave_color", "tint_custom",
                    "text_color", "style", "move_minutes", "title_size", "channel_label",
                    "channel_color", "channel_size", "logo_position", "logo_size", "original_audio",
                    "trim_start", "trim_end", "ping_pong", *WAVE_KEY_DEFAULTS):
            getattr(self, key).set(options[key])
        for key in ("custom_wave", "font", "logo"):
            getattr(self, key).set(str(options[key]) if options[key] else "")
        for key in ("wave_width_percent", "wave_height_percent", "wave_center_x", "wave_center_y",
                    "title_position", "title_alternate_position", "channel_position"):
            setattr(self, key, options[key])
        self.aspect.set("9:16" if options["portrait"] else "16:9")
        self.title_value.set(options["text"])
        self.preset_name.set(name)
        self.preset_notice.set(f"Đã áp dụng mẫu “{name}”.")
        if self.videos.paths and self.preview_window and self.preview_window.winfo_exists():
            self.refresh_preview()

    def build_text_fields(self, text_panel):
        title_entry = tk.Text(text_panel, height=3, width=28, wrap="word")
        title_entry.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        self.combo(text_panel, "Mẫu chữ", self.style, FONTS, 1)
        self.color(text_panel, "Màu tên bài / chữ chính", self.text_color, 2)
        ttk.Button(text_panel, text="Thêm phông chữ…",
                   command=lambda: self.pick(self.font, [("Phông chữ", "*.ttf *.otf")], text_panel)).grid(row=3, column=0, sticky="w")
        ttk.Button(text_panel, text="Dùng mẫu chữ", command=lambda: self.font.set("")).grid(row=3, column=1, sticky="w")
        ttk.Label(text_panel, textvariable=self.font, wraplength=260).grid(row=4, column=0, columnspan=2, sticky="w")

        ttk.Label(text_panel, text="Chữ chính đổi mỗi (phút)").grid(row=5, column=0, sticky="w", pady=3)
        ttk.Entry(text_panel, textvariable=self.move_minutes, width=8).grid(row=5, column=1, sticky="w")
        ttk.Label(text_panel, text="Tên kênh cố định").grid(row=6, column=0, sticky="w")
        channel_entry = ttk.Entry(text_panel, textvariable=self.channel_label, width=18)
        channel_entry.grid(row=6, column=1, sticky="w")

        self.color(text_panel, "Màu tên kênh", self.channel_color, 7)

        ttk.Label(text_panel, text="Cỡ chữ chính (%)").grid(row=8, column=0, sticky="w", pady=2)
        ttk.Entry(text_panel, textvariable=self.title_size, width=8).grid(row=8, column=1, sticky="w")
        ttk.Label(text_panel, text="Cỡ tên kênh (%)").grid(row=9, column=0, sticky="w", pady=2)
        ttk.Entry(text_panel, textvariable=self.channel_size, width=8).grid(row=9, column=1, sticky="w")
        ttk.Button(text_panel, text="Khôi phục khung chữ", command=self.reset_text_frames).grid(
            row=10, column=0, columnspan=2, sticky="w", pady=(5, 0))

        def update_text(*_):
            value = self.title_value.get()
            if title_entry.get("1.0", "end-1c") != value:
                title_entry.delete("1.0", "end")
                title_entry.insert("1.0", value)
                title_entry.edit_modified(False)

        def edited(_):
            if title_entry.edit_modified():
                title_entry.edit_modified(False)
                value = title_entry.get("1.0", "end-1c")
                if value != self.title_value.get():
                    self.title_value.set(value)

        trace = self.title_value.trace_add("write", update_text)
        title_entry.bind("<<Modified>>", edited)
        title_entry.bind("<Destroy>", lambda _: self.title_value.trace_remove("write", trace), add="+")
        update_text()
        return title_entry, channel_entry

    def combo(self, parent, label, value, choices, row):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
        menu = ttk.Combobox(parent, textvariable=value, values=list(choices), state="readonly",
                            width=max(14, min(25, max(map(len, choices)) + 2)))
        menu.grid(row=row, column=1, sticky="w")
        return menu

    def color(self, parent, label, variable, row):
        ttk.Button(parent, text=label, command=lambda: self.choose_color(variable, parent)).grid(
            row=row, column=0, sticky="w", pady=3)
        controls = ttk.Frame(parent)
        controls.grid(row=row, column=1, sticky="w")
        ttk.Entry(controls, textvariable=variable, width=9).pack(side="left")
        swatch = tk.Label(controls, width=3, relief="solid", borderwidth=1)
        swatch.pack(side="left", padx=4)

        def update(*_):
            try:
                hex_color(variable.get().strip())
                swatch.configure(background=variable.get().strip())
            except ValueError:
                swatch.configure(background="#777777")

        trace = variable.trace_add("write", update)
        swatch.bind("<Destroy>", lambda _: variable.trace_remove("write", trace), add="+")
        update()

    def choose_color(self, variable, parent=None):
        initial = variable.get().strip()
        try:
            hex_color(initial)
        except ValueError:
            initial = "#FFFFFF"
        _, value = colorchooser.askcolor(color=initial, parent=(parent or self).winfo_toplevel())
        if value:
            variable.set(value.upper())
        return value

    def choose_preview_wave_color(self, parent):
        if self.choose_color(self.wave_color, parent):
            self.tint_custom.set(True)
            self.refresh_preview()

    def describe_wave(self, *_):
        custom = self.custom_wave.get()
        if custom:
            note = f"Đang dùng sóng riêng · {Path(custom).name} (ưu tiên hơn mẫu)"
        elif self.wave.get() in ORIGINAL_WAVES:
            note = "Sóng gốc đã tách nền · phát lặp"
        else:
            note = "Bám nhạc đang ghép" if self.wave.get() != "Tắt" else ""
        self.wave_note.set(note)

    def pick(self, variable, filetypes, parent=None):
        value = filedialog.askopenfilename(filetypes=filetypes, parent=parent or self)
        if value:
            variable.set(value)

    def pick_wave(self, parent=None):
        options = {"initialdir": self.wave_library} if self.wave_library.is_dir() else {}
        value = filedialog.askopenfilename(filetypes=[("Video lớp sóng", "*.mov *.webm *.mp4 *.mkv")],
                                           parent=parent or self, **options)
        if value:
            self.use_wave_file(Path(value))
        return bool(value)

    def use_wave_file(self, path):
        self.wave_key.set(False)
        self.tint_custom.set(False)
        self.custom_wave.set(str(path) if path is not None else "")
        self.wave_save_name.set(path.stem if path is not None else "")

    def remove_preview_wave(self):
        self.wave.set("Tắt")
        self.use_wave_file(None)
        self.wave_save_notice.set("")
        self.save_wave.set(False)
        self.status.set("Đã gỡ sóng khỏi dự án. Tệp sóng gốc vẫn còn.")
        if self.preview_window and self.preview_window.winfo_exists():
            self.preview_window.bounds = None
            self.preview_window.draw_handles(None)
            if self.videos.paths:
                self.refresh_preview()

    def build_preview_wave_tools(self, panel, focus_wave, toggle_key, zoom_wave):
        panel.columnconfigure(0, weight=1)
        actions = ttk.Frame(panel)
        actions.grid(row=0, column=0, columnspan=2, sticky="w")

        def import_wave():
            if self.pick_wave(panel.winfo_toplevel()):
                focus_wave()
                self.refresh_preview()

        ttk.Button(actions, text="Nhập sóng…", command=import_wave).pack(side="left")
        ttk.Button(actions, text="Màu sóng…", command=lambda: self.choose_preview_wave_color(panel)
                   ).pack(side="left", padx=5)
        ttk.Button(actions, text="Tách nền…", command=toggle_key).pack(side="left")
        ttk.Button(actions, text="Phóng to", command=lambda: zoom_wave(1.2)).pack(side="left", padx=(5, 0))
        ttk.Button(actions, text="Thu nhỏ", command=lambda: zoom_wave(1 / 1.2)).pack(side="left", padx=5)
        ttk.Button(actions, text="Đặt lại khung", command=lambda: self.place_wave_from_preview(0, 0)
                   ).pack(side="left")
        ttk.Button(actions, text="Xóa sóng", command=self.remove_preview_wave).pack(side="left", padx=(5, 0))

        saving = ttk.Frame(panel)
        saving.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Label(saving, text="Tên sóng").pack(side="left", padx=(0, 5))
        name = ttk.Entry(saving, textvariable=self.wave_save_name, width=15)
        name.pack(side="left")
        name.bind("<Return>", lambda _: self.save_preview_wave(panel))
        ttk.Button(saving, text="Lưu sóng", command=lambda: self.save_preview_wave(panel)
                   ).pack(side="left", padx=5)
        ttk.Button(saving, text="Lưu ở…", command=lambda: self.save_preview_wave(panel, choose_location=True)
                   ).pack(side="left")
        library = ttk.Frame(panel)
        library.grid(row=1, column=1, sticky="e", pady=(6, 0))
        ttk.Label(library, text="Sóng đã lưu").pack(side="left", padx=(0, 5))
        picker = ttk.Combobox(library, state="readonly", width=19)
        picker.pack(side="left")

        def refresh_library():
            picker.configure(values=sorted((path.name for path in self.wave_library.glob("*")
                                            if path.suffix.lower() == ".mov" and path.is_file()),
                                           key=str.casefold))
            current = Path(self.custom_wave.get())
            picker.set(current.name if current.parent == self.wave_library else "")

        def use_saved(_event):
            name = picker.get()
            if name:
                self.use_wave_file(self.wave_library / name)
                focus_wave()
                self.refresh_preview()

        picker.configure(postcommand=refresh_library)
        picker.bind("<<ComboboxSelected>>", use_saved)
        refresh_library()
        trace = self.custom_wave.trace_add("write", lambda *_: refresh_library())
        picker.bind("<Destroy>", lambda _: self.custom_wave.trace_remove("write", trace), add="+")
        ttk.Label(panel, textvariable=self.wave_note, wraplength=290).grid(row=2, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.wave_save_notice, wraplength=250).grid(row=2, column=1, sticky="e")

    def build_wave_key_controls(self, panel):
        ttk.Checkbutton(panel, text="Tách nền lớp sóng đã thêm", variable=self.wave_key).grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.color(panel, "Màu nền cần bỏ", self.wave_key_color, 1)
        ttk.Checkbutton(panel, text="Tăng nét sóng", variable=self.wave_sharpen).grid(
            row=4, column=0, columnspan=2, sticky="w")
        for row, label, variable, minimum in (
            (2, "Ngưỡng (0,01–1)", self.wave_key_similarity, .01),
            (3, "Mềm viền (0–1)", self.wave_key_blend, 0),
        ):
            ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Spinbox(panel, from_=minimum, to=1, increment=.01, width=7, textvariable=variable).grid(
                row=row, column=1, sticky="w")

    def wave_key_values(self):
        color = self.wave_key_color.get().strip()
        hex_color(color)
        similarity = float(self.wave_key_similarity.get().replace(",", "."))
        blend = float(self.wave_key_blend.get().replace(",", "."))
        if not .01 <= similarity <= 1 or not 0 <= blend <= 1:
            raise ValueError("Ngưỡng tách nền từ 0,01 đến 1. Độ mềm viền từ 0 đến 1.")
        return color, similarity, blend

    def save_preview_wave(self, parent, *, choose_location=False):
        if self.library_running:
            self.wave_save_notice.set("Đang xử lý tác vụ lưu trước đó…")
            return
        custom = self.custom_wave.get()
        source = Path(custom) if custom else ORIGINAL_WAVES.get(self.wave.get())
        if not source:
            self.wave_save_notice.set("Bấm Nhập sóng… để chọn lớp sóng cần lưu.")
            return
        edits = {key: getattr(self, key).get() for key in
                 ("wave", "custom_wave", "tint_custom", "wave_color", *WAVE_KEY_DEFAULTS)}
        name = self.wave_save_name.get().strip()
        if name.lower().endswith(".mov"):
            name = name[:-4].strip()
        if not name and choose_location:
            name = source.stem + "-sua"
        if (not name or len(name) > 80 or name.endswith(".") or not name.isprintable()
                or re.search(r'[<>:"/\\|?*]', name) or re.fullmatch(
                    r"(?i:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", name.split(".", 1)[0])):
            self.wave_save_notice.set("Nhập tên sóng hợp lệ, tối đa 80 ký tự.")
            return
        try:
            settings = self.wave_key_values() if custom and self.wave_key.get() else ()
            tint = self.wave_color.get().strip() if self.tint_custom.get() else None
            if tint is not None:
                hex_color(tint)
            self.wave_library.mkdir(parents=True, exist_ok=True)
        except (ValueError, OSError) as error:
            messagebox.showerror("Lưu sóng", str(error), parent=parent)
            return
        destination = self.wave_library / f"{name}.mov"
        if choose_location:
            value = filedialog.asksaveasfilename(parent=parent.winfo_toplevel(), initialdir=self.wave_library,
                                                 initialfile=destination.name, defaultextension=".mov",
                                                 filetypes=[("Lớp sóng trong suốt", "*.mov")])
            if not value:
                return
            destination = Path(value)
        if destination.suffix.lower() != ".mov":
            messagebox.showerror("Lưu sóng", "Hãy lưu với đuôi .mov.", parent=parent)
            return
        if source.resolve() == destination.resolve():
            self.wave_save_notice.set("Nhập tên khác để lưu bản mới của sóng này.")
            return
        if not choose_location and destination.exists() and not messagebox.askyesno(
                "Lưu sóng", f"Thay tệp sóng “{destination.name}”?", parent=parent.winfo_toplevel()):
            return
        self.wave_save_notice.set("Đang lưu lớp sóng…")
        self.begin_work("Đang lưu lớp sóng…")

        def worker():
            try:
                save_keyed_wave(source, destination, *settings, tint=tint, sharpen=edits["wave_sharpen"])
                self.events.put(("keyed_wave", (edits, destination)))
            except (OSError, ValueError) as error:
                self.events.put(("keyed_wave_error", str(error)))

        Thread(target=worker, daemon=True).start()

    def import_sample(self):
        if self.library_running:
            return
        types = [("Video sóng nền đen", "*.mp4 *.mov *.webm *.mkv")]
        value = filedialog.askopenfilename(filetypes=types, parent=self)
        if not value:
            return
        settings = CropDialog(self, title="Cắt mẫu sóng").result
        if settings is None:
            return
        start, length, *crop = settings
        source = Path(value)
        library = self.wave_library
        try:
            library.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            messagebox.showerror("Không tạo được thư viện mẫu", str(error), parent=self)
            return
        picked = filedialog.asksaveasfilename(
            parent=self, initialdir=library, initialfile=source.stem + "-song.mov",
            defaultextension=".mov", filetypes=[("Lớp sóng trong suốt", "*.mov")])
        if not picked:
            return
        destination = Path(picked)
        if destination.suffix.lower() != ".mov":
            messagebox.showerror("Chọn định dạng MOV", "Hãy lưu mẫu với đuôi .mov.", parent=self)
            return
        self.begin_work("Đang cắt và lưu mẫu sóng…")

        def worker():
            try:
                save_wave_sample(source, destination, start=start, length=length, crop=crop)
                self.events.put(("sample", destination))
            except (OSError, ValueError) as error:
                self.events.put(("sample_error", str(error)))

        Thread(target=worker, daemon=True).start()

    def open_batch(self):
        self.get_batch().deiconify()
        self.batch_window.lift()

    def get_batch(self):
        if self.batch_window is None or not self.batch_window.winfo_exists():
            self.batch_window = BatchWindow(self)
            self.batch_window.withdraw()
        return self.batch_window

    def queue_current(self):
        job = self.get_batch().add(parent=self, auto_continue=True)
        if job:
            self.status.set(f"Đã thêm vào hàng chờ · {job['output'].name}")

    def begin_work(self, status):
        self.import_button.state(["disabled"])
        self.library_running = True
        self.status.set(status)
        self.schedule_events()

    def schedule_events(self):
        if self.event_timer is None:
            self.event_timer = self.after(80, self.check_events)

    def update_export_button(self):
        batch = self.batch_window
        busy = self.export_running or (batch and batch.running)
        self.button.state(["disabled" if busy else "!disabled"])
        cancel = self.export_cancel if self.export_running else batch.cancel if batch and batch.running else None
        self.stop_button.state(["!disabled" if cancel and not cancel.stopped.is_set() else "disabled"])

    def stop_export(self):
        if self.batch_window:
            self.batch_window.stop()
        if self.export_running:
            self.export_status.set("Đang dừng xuất MP4…")
            self.export_cancel.stop()
        self.update_export_button()

    def schedule_settings_save(self, *_):
        if self.pending_save:
            self.after_cancel(self.pending_save)
        self.pending_save = self.after(250, self.save_settings)

    def save_settings(self):
        self.pending_save = None
        data = {key: getattr(self, key).get() for key in SAVED_SETTINGS}
        data["wave_library"] = WAVE_LIBRARY
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=SETTINGS.parent) as temp:
                stage = Path(temp) / "wave.json"
                stage.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                stage.replace(SETTINGS)
        except OSError as error:
            self.status.set(f"Không lưu được thiết lập sóng: {error}")

    def preview(self):
        path = self.last_mp4
        if path is None or not path.is_file():
            selected = filedialog.askopenfilename(filetypes=[("Video hoàn chỉnh MP4", "*.mp4")],
                                                  parent=self)
            if not selected:
                return
            path = Path(selected).resolve()
        if path.suffix.lower() != ".mp4":
            messagebox.showinfo("Chọn MP4", "Hãy chọn bản hoàn chỉnh .mp4. Lớp sóng .mov dùng để dựng lại.",
                                parent=self)
            return
        try:
            play_mp4(path)
        except OSError as error:
            messagebox.showerror("Không mở được video", f"{path}\n{error}", parent=self)

    def options(self):
        wave = self.wave.get()
        custom = self.custom_wave.get()
        logo = self.logo.get()
        try:
            minutes = float(self.move_minutes.get().replace(",", "."))
            logo_size = float(self.logo_size.get().replace(",", ".")) if logo else 12
            title_size = float(self.title_size.get().replace(",", "."))
            channel_size = float(self.channel_size.get().replace(",", "."))
        except ValueError:
            raise ValueError("Nhập số hợp lệ cho thời gian đổi vị trí, cỡ chữ và kích thước logo.") from None
        try:
            color, similarity, blend = self.wave_key_values()
        except ValueError:
            if custom and self.wave_key.get():
                raise
            color, similarity, blend = (WAVE_KEY_DEFAULTS[key] for key in
                                        ("wave_key_color", "wave_key_similarity", "wave_key_blend"))
        return dict(videos=[path for path in self.videos.paths for _ in range(self.videos.plays.get(path, 1))],
                    tracks=list(self.tracks.paths), repeat_video=self.repeat_video,
                    trim_start=int(self.trim_start.get()), trim_end=int(self.trim_end.get()),
                    ping_pong=self.ping_pong.get(),
                    resolution=self.resolution.get(), portrait=self.aspect.get() == "9:16",
                    transition=self.transition.get(),
                    original_audio=self.original_audio.get(), wave_key=self.wave_key.get(),
                    wave_key_color=color, wave_key_similarity=similarity, wave_key_blend=blend,
                    wave_sharpen=self.wave_sharpen.get(),
                    wave=wave, wave_color=self.wave_color.get().strip(),
                    custom_wave=Path(custom) if custom else None,
                    text=self.title_text.get("1.0", "end-1c"), text_color=self.text_color.get().strip(),
                    style=self.style.get(), font=Path(self.font.get()) if self.font.get() else None,
                    move_minutes=minutes, channel_label=self.channel_label.get(),
                    channel_color=self.channel_color.get().strip(), tint_custom=self.tint_custom.get(),
                    logo=Path(logo) if logo else None, logo_position=self.logo_position.get(),
                    logo_size=logo_size, wave_width_percent=self.wave_width_percent,
                    wave_height_percent=self.wave_height_percent,
                    wave_center_x=self.wave_center_x, wave_center_y=self.wave_center_y,
                    title_position=self.title_position, title_alternate_position=self.title_alternate_position,
                    channel_position=self.channel_position,
                    title_size=title_size, channel_size=channel_size)

    def place_wave_from_preview(self, width_percent, height_percent, center_x=None, center_y=None):
        self.wave_width_percent = width_percent
        self.wave_height_percent = height_percent
        self.wave_center_x = center_x
        self.wave_center_y = center_y
        self.schedule_layout_preview()

    def place_text_from_preview(self, kind, x, y, size):
        if kind == "title":
            self.title_position = (x, y)
            self.title_size.set(str(size))
        elif kind == "alternate":
            self.title_alternate_position = (x, y)
            self.title_size.set(str(size))
        else:
            self.channel_position = (x, y)
            self.channel_size.set(str(size))
        self.schedule_layout_preview()

    def reset_text_frames(self):
        self.title_position = self.title_alternate_position = self.channel_position = None
        self.title_size.set(str(TEXT_SIZES["title"]))
        self.channel_size.set(str(TEXT_SIZES["channel"]))
        if self.preview_window and self.preview_window.winfo_exists():
            self.refresh_preview()

    def schedule_layout_preview(self):
        if self.preview_running:
            self.preview_pending = True
        self.schedule_preview_update(delay=120)

    def schedule_preview_update(self, *_, delay=450):
        window = self.preview_window
        if window and window.winfo_exists():
            if self.preview_update_timer:
                self.after_cancel(self.preview_update_timer)
            self.preview_update_timer = self.after(delay, self.refresh_edited_preview)

    def refresh_edited_preview(self):
        self.preview_update_timer = None
        window = self.preview_window
        if not window or not window.winfo_exists() or not self.videos.paths:
            return
        try:
            minutes = float(self.move_minutes.get().replace(",", "."))
            if not math.isfinite(minutes) or not 0 <= minutes <= 600:
                return
            hex_color(self.text_color.get().strip())
            hex_color(self.channel_color.get().strip())
            if self.tint_custom.get():
                hex_color(self.wave_color.get().strip())
            if self.wave_key.get() and self.custom_wave.get():
                self.wave_key_values()
            if not all(1 <= float(var.get().replace(",", ".")) <= 25
                       for var in (self.title_size, self.channel_size)):
                return
        except ValueError:
            return
        self.refresh_preview()

    def show_preview(self):
        self.refresh_preview()
        if self.preview_window and self.preview_window.winfo_exists():
            self.preview_window.lift()

    def refresh_preview(self):
        if not self.videos.paths:
            messagebox.showinfo("Xem thử", "Hãy thêm video vào danh sách.", parent=self)
            return
        try:
            options = self.options()
        except ValueError as error:
            messagebox.showerror("Kiểm tra thiết lập", str(error), parent=self)
            return
        if not self.preview_window or not self.preview_window.winfo_exists():
            self.preview_window = PreviewWindow(self, self.refresh_preview, self.place_wave_from_preview,
                                                self.build_text_fields, self.place_text_from_preview,
                                                self.build_preset_controls, self.choose_preview_wave_color,
                                                self.build_wave_key_controls, self.build_preview_wave_tools,
                                                self.ping_pong)
        if self.preview_update_timer:
            self.after_cancel(self.preview_update_timer)
            self.preview_update_timer = None
        window = self.preview_window
        if self.preview_running:
            self.preview_pending = True
            return
        text_phase = window.text_phase()
        window_id = str(window)
        self.preview_pending = False
        self.preview_running = True
        window.render_status.set("Đang cập nhật xem thử…")
        self.schedule_events()

        def worker():
            try:
                self.events.put(("preview", (window_id, make_preview(options, text_phase))))
            except Exception as error:
                self.events.put(("preview_error", (window_id, str(error))))

        Thread(target=worker, daemon=True).start()

    def turbo(self):
        self.fast.set(True)
        self.loop_wave.set(True)
        self.save_wave.set(False)
        self.move_minutes.set("0")
        self.status.set("Turbo · Giữ chữ tại vị trí đầu và lặp sóng theo hình. Đặt lại phút đổi chữ để bật chuyển động.")

    def export_options(self, parent=None):
        parent = parent or self
        if not self.videos.paths or (not self.tracks.paths and not self.original_audio.get()):
            messagebox.showerror("Thiếu tệp", "Hãy thêm video và bài hát, hoặc bật âm thanh video gốc.", parent=parent)
            return
        try:
            params = self.options()
        except ValueError as error:
            messagebox.showerror("Kiểm tra thiết lập", str(error), parent=parent)
            return
        value = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("Video MP4", "*.mp4")], parent=parent)
        if not value:
            return
        output = Path(value)
        save_wave = self.save_wave.get()
        if save_wave and (params["custom_wave"] or WAVES[params["wave"]] or params["wave"] in ORIGINAL_WAVES) and output.with_name(output.stem + "-song-nhac.mov").exists():
            if not messagebox.askyesno("Ghi đè", "Ghi đè lớp sóng nhạc đã có?", parent=parent):
                return
        params.update(output=output, save_wave=save_wave, fast=self.fast.get(), loop_wave=self.loop_wave.get(), title_loop=self.title_loop.get(), fps=int(self.fps.get()))
        return params

    def export(self):
        if self.export_running or (self.batch_window and self.batch_window.running):
            return
        params = self.export_options()
        if not params:
            return
        try:
            batch = self.batch_window
            queued = [job for index, job in batch.jobs.items() if batch.states[index] != "done"] if batch else []
            check_jobs(queued, active=params)
        except ValueError as error:
            messagebox.showerror("Lỗi xuất", str(error), parent=self)
            return
        output = params["output"]
        cancel = self.export_cancel = ExportCancellation()
        self.active_export = params
        self.export_running = True
        self.update_export_button()
        self.export_status.set("Đang chuẩn bị xuất…")
        self.export_note.grid()
        self.after_idle(lambda: self.viewport.yview_moveto(1))
        self.schedule_events()

        def worker():
            try:
                started = time.monotonic()
                result = render_montage(**params, threads=min(12, cpu_budget()), progress=lambda text: self.events.put(("progress", text)),
                                        cancel=cancel)
                note = f"100% · MP4 hoàn chỉnh: {output} · Video dài {result['seconds']:.2f} giây · Thời gian xuất {time.monotonic()-started:.1f} giây."
                note += "\n" + result["timing"]
                if result["wave_file"]:
                    note += f"\nLớp sóng dùng để dựng lại: {result['wave_file']}"
                self.events.put(("done", (output.resolve(), note)))
            except ExportStopped:
                self.events.put(("export_stopped", None))
            except Exception as error:
                self.events.put(("export_error", str(error)))

        Thread(target=worker, daemon=True).start()

    def check_events(self):
        self.event_timer = None
        while True:
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                break
            if kind in ("preview", "preview_error"):
                self.finish_preview(kind, value)
            elif kind == "progress":
                if not self.export_cancel.stopped.is_set():
                    self.export_status.set(value)
            elif kind in ("done", "export_error", "export_stopped"):
                self.export_running = False
                self.active_export = None
                self.export_cancel = None
                self.update_export_button()
                if kind == "done":
                    self.last_mp4, note = value
                    self.export_status.set(note)
                elif kind == "export_stopped":
                    self.export_status.set("Đã dừng xuất MP4.")
                else:
                    self.export_status.set(f"Xuất thất bại. {value.splitlines()[-1] if value else ''}")
                if self.batch_window:
                    self.batch_window.start_next()
            else:
                self.library_running = False
                self.import_button.state(["!disabled"])
                if kind == "sample":
                    self.custom_wave.set(str(value))
                    self.wave_key.set(False)
                    self.tint_custom.set(False)
                    self.status.set(f"Đã lưu mẫu sóng: {value}")
                elif kind == "keyed_wave":
                    edits, destination = value
                    if all(getattr(self, key).get() == old for key, old in edits.items()):
                        self.use_wave_file(destination)
                    self.status.set(f"Đã lưu lớp sóng: {destination}")
                    self.wave_save_notice.set(f"Đã lưu {destination.name}")
                elif kind == "keyed_wave_error":
                    self.status.set("Lưu sóng thất bại.")
                    self.wave_save_notice.set(f"Lưu sóng thất bại. {value}")
                elif kind == "preset_saved":
                    self.selected_preset.set(value)
                    self.preset_notice.set(f"Đã lưu mẫu “{value}”.")
                    self.status.set("Mẫu bố cục đã lưu.")
                elif kind == "preset_error":
                    self.preset_notice.set("Lưu mẫu thất bại.")
                    self.status.set("Lưu mẫu thất bại.")
                    messagebox.showerror("Lưu mẫu", value, parent=self)
                else:
                    self.status.set("Cắt mẫu sóng thất bại.")
                    messagebox.showerror("Lỗi cắt mẫu", value, parent=self)
        if self.library_running or self.export_running or self.preview_running:
            self.schedule_events()

    def finish_preview(self, kind, value):
        self.preview_running = False
        window_id, result = value
        window = self.preview_window
        if not window or not window.winfo_exists():
            self.preview_pending = False
            return
        if self.preview_pending:
            self.preview_pending = False
            if self.videos.paths:
                self.refresh_preview()
            else:
                window.render_status.set("Hãy thêm video để cập nhật xem thử.")
        elif str(window) == window_id:
            if kind == "preview":
                window.set_frames(result)
                window.render_status.set("")
            else:
                window.render_status.set(result)

    def close(self):
        if self.library_running or self.export_running or (self.batch_window and self.batch_window.running):
            messagebox.showinfo("Đang xử lý", "Hãy chờ tác vụ hoàn tất trước khi đóng.", parent=self)
            return
        for timer in (self.event_timer, self.preview_update_timer):
            if timer is not None:
                self.after_cancel(timer)
        if self.pending_save:
            self.after_cancel(self.pending_save)
            self.save_settings()
        self.winfo_toplevel().destroy()


def main():
    try:
        root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
        drag = bool(TkinterDnD)
    except RuntimeError:
        root = tk.Tk()
        drag = False
    root.title("Dance Editor")
    MontageApp(root, drag)
    root.update_idletasks()
    width = min(1380, root.winfo_screenwidth() - 36)
    height = min(root.winfo_reqheight(), root.winfo_screenheight() - 70)
    root.geometry(f"{width}x{height}")
    if sys.platform == "win32":
        root.state("zoomed")
    root.mainloop()


if __name__ == "__main__":
    main()
