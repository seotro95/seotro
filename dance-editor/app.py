"""Giao diện ghép video theo danh sách nhạc."""
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from montage import (BUNDLED_WAVE, DEFAULT_WAVE_MODE, FONTS, RESOLUTIONS, WAVES,
                     render_montage, save_wave_sample)

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None

SETTINGS = Path.home() / ".dance-editor" / "wave.json"
DEFAULT_WAVE = {"wave": DEFAULT_WAVE_MODE, "wave_color": "#26CEFF", "custom_wave": "",
                "save_wave": True, "tint_custom": False}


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
        subprocess.Popen([player, "-loglevel", "warning", "-autoexit", str(path)])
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


class MediaList(ttk.Frame):
    def __init__(self, parent, title, extensions, drag):
        super().__init__(parent, padding=8)
        self.extensions = extensions
        self.paths = []
        ttk.Label(self, text=title).pack(anchor="w", pady=(0, 4))
        self.list = tk.Listbox(self, height=6, exportselection=False, selectmode="extended")
        self.list.pack(fill="both", expand=True)
        if drag:
            self.list.drop_target_register(DND_FILES)
            self.list.dnd_bind("<<Drop>>", lambda event: self.add(self.tk.splitlist(event.data)))
        actions = ttk.Frame(self)
        actions.pack(anchor="w", pady=(5, 0))
        ttk.Button(actions, text="Thêm tệp…", command=self.browse).pack(side="left")
        ttk.Button(actions, text="Xóa mục", command=self.remove).pack(side="left", padx=4)
        ttk.Button(actions, text="↑", width=3, command=lambda: self.move(-1)).pack(side="left")
        ttk.Button(actions, text="↓", width=3, command=lambda: self.move(1)).pack(side="left")

    def browse(self):
        self.add(filedialog.askopenfilenames(filetypes=[("Tệp phù hợp", " ".join(sorted(self.extensions))),
                                                       ("Tất cả", "*")]))

    def add(self, values):
        for value in values:
            path = Path(value)
            if path.is_file() and path not in self.paths:
                self.paths.append(path)
        self.redraw()

    def redraw(self):
        self.list.delete(0, "end")
        for path in self.paths:
            self.list.insert("end", path.name)

    def remove(self):
        for index in reversed(self.list.curselection()):
            del self.paths[index]
        self.redraw()

    def move(self, delta):
        selection = self.list.curselection()
        if len(selection) != 1:
            return
        old = selection[0]
        new = old + delta
        if 0 <= new < len(self.paths):
            self.paths.insert(new, self.paths.pop(old))
            self.redraw()
            self.list.selection_set(new)
            self.list.see(new)


class MontageApp(ttk.Frame):
    def __init__(self, root, drag):
        super().__init__(root, padding=16)
        self.pack(fill="both", expand=True)
        self.columnconfigure((0, 1), weight=1)
        self.events = Queue()
        self.running = False
        self.last_mp4 = None
        self.pending_save = None
        try:
            saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        first_bundled_run = BUNDLED_WAVE in WAVES and not saved.get("bundled_wave_available")
        prior_wave = DEFAULT_WAVE_MODE if first_bundled_run else saved.get("wave", DEFAULT_WAVE_MODE)
        self.wave = tk.StringVar(value=prior_wave)
        if self.wave.get() not in WAVES:
            self.wave.set(DEFAULT_WAVE["wave"])
        self.wave_color = tk.StringVar(value=saved.get("wave_color", DEFAULT_WAVE["wave_color"]))
        self.custom_wave = tk.StringVar(value="" if first_bundled_run else saved.get("custom_wave", ""))
        self.save_wave = tk.BooleanVar(value=saved.get("save_wave") is not False)
        self.tint_custom = tk.BooleanVar(value=not first_bundled_run and saved.get("tint_custom") is True)
        self.text_color = tk.StringVar(value="#FFFF00")
        self.channel_color = tk.StringVar(value="#FFC24A")
        self.move_minutes = tk.StringVar(value="1")
        self.channel_label = tk.StringVar()
        self.fast = tk.BooleanVar(value=True)
        self.fps = tk.StringVar(value="24")
        self.style = tk.StringVar(value="Đậm")
        self.font = tk.StringVar()
        self.resolution = tk.StringVar(value="1080p")
        self.aspect = tk.StringVar(value="16:9")
        self.status = tk.StringVar(value="Thả tệp vào danh sách tương ứng hoặc dùng nút Thêm tệp."
                                   if drag else "Dùng Thêm tệp để chọn video và nhạc.")
        ttk.Label(self, text="Dance Editor", font=("TkDefaultFont", 19, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w")
        self.videos = MediaList(self, "Video · bỏ âm gốc và giây đầu", {"*.mp4", "*.mov", "*.mkv", "*.webm"}, drag)
        self.tracks = MediaList(self, "Nhạc · ghép theo thứ tự", {"*.mp3", "*.wav", "*.m4a", "*.aac", "*.flac", "*.ogg"}, drag)
        self.videos.grid(row=1, column=0, sticky="nsew")
        self.tracks.grid(row=1, column=1, sticky="nsew")

        wave_panel = ttk.LabelFrame(self, text="Sóng nhạc", padding=8)
        wave_panel.grid(row=2, column=0, sticky="nsew", padx=(0, 5), pady=6)
        wave_selector = self.combo(wave_panel, "Chọn sóng", self.wave, WAVES, 0)
        wave_selector.bind("<<ComboboxSelected>>", lambda _event: self.custom_wave.set(""))
        self.color(wave_panel, "Màu sóng", self.wave_color, 1)
        ttk.Button(wave_panel, text="Chọn lớp sóng…", command=self.pick_wave).grid(row=2, column=0, sticky="w")
        ttk.Button(wave_panel, text="Dùng kiểu ở trên", command=lambda: self.custom_wave.set("")).grid(row=2, column=1, sticky="w")
        self.import_button = ttk.Button(wave_panel, text="Cắt và lưu mẫu từ clip…", command=self.import_sample)
        self.import_button.grid(row=3, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Label(wave_panel, textvariable=self.custom_wave, wraplength=280).grid(row=4, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(wave_panel, text="Đổi màu lớp sóng trong suốt", variable=self.tint_custom).grid(
            row=5, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(wave_panel, text="Lưu lớp sóng để dựng lại (.mov)", variable=self.save_wave).grid(
            row=6, column=0, columnspan=2, sticky="w")

        text_panel = ttk.LabelFrame(self, text="Văn bản / tên kênh", padding=8)
        text_panel.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=6)
        self.title_text = tk.Text(text_panel, height=3, width=28, wrap="word")
        self.title_text.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        if BUNDLED_WAVE in WAVES:
            self.title_text.insert("1.0", "Nhạc dân tộc remix")
        self.combo(text_panel, "Mẫu chữ", self.style, FONTS, 1)
        self.color(text_panel, "Màu tên bài / chữ chính", self.text_color, 2)
        ttk.Button(text_panel, text="Thêm phông chữ…",
                   command=lambda: self.pick(self.font, [("Phông chữ", "*.ttf *.otf")])).grid(row=3, column=0, sticky="w")
        ttk.Button(text_panel, text="Dùng mẫu chữ", command=lambda: self.font.set("")).grid(row=3, column=1, sticky="w")
        ttk.Label(text_panel, textvariable=self.font, wraplength=260).grid(row=4, column=0, columnspan=2, sticky="w")

        ttk.Label(text_panel, text="Đổi vị trí mỗi (phút)").grid(row=5, column=0, sticky="w", pady=3)
        ttk.Entry(text_panel, textvariable=self.move_minutes, width=8).grid(row=5, column=1, sticky="w")
        ttk.Label(text_panel, text="Tên kênh góc phải").grid(row=6, column=0, sticky="w")
        ttk.Entry(text_panel, textvariable=self.channel_label, width=18).grid(row=6, column=1, sticky="w")

        self.color(text_panel, "Màu tên kênh góc phải", self.channel_color, 7)

        export = ttk.Frame(self)
        export.grid(row=3, column=0, columnspan=2, sticky="ew", pady=6)
        self.combo(export, "Độ phân giải", self.resolution, RESOLUTIONS, 0)
        self.combo(export, "Khung hình", self.aspect, ("16:9", "9:16"), 1)
        self.combo(export, "Khung hình/giây", self.fps, ("24", "15"), 2)
        ttk.Checkbutton(export, text="Xuất nhanh (ưu tiên GPU)", variable=self.fast).grid(
            row=3, column=0, columnspan=3, sticky="w", pady=4)
        self.button = ttk.Button(export, text="Tự động edit và xuất MP4", command=self.export)
        self.button.grid(row=0, column=2, rowspan=2, padx=10)
        ttk.Button(export, text="Xem MP4", command=self.preview).grid(row=0, column=3, rowspan=2)
        ttk.Label(self, textvariable=self.status, wraplength=620).grid(row=4, column=0, columnspan=2, sticky="w")
        for key in DEFAULT_WAVE:
            getattr(self, key).trace_add("write", self.schedule_settings_save)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def combo(self, parent, label, value, choices, row):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
        menu = ttk.Combobox(parent, textvariable=value, values=list(choices), state="readonly",
                            width=max(14, min(25, max(map(len, choices)) + 2)))
        menu.grid(row=row, column=1, sticky="w")
        return menu

    def color(self, parent, label, variable, row):
        ttk.Button(parent, text=label, command=lambda: self.choose_color(variable)).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Label(parent, textvariable=variable).grid(row=row, column=1, sticky="w")

    def choose_color(self, variable):
        _, value = colorchooser.askcolor(variable.get(), parent=self)
        if value:
            variable.set(value.upper())

    def pick(self, variable, filetypes):
        value = filedialog.askopenfilename(filetypes=filetypes)
        if value:
            variable.set(value)

    def pick_wave(self):
        library = SETTINGS.parent / "waves"
        options = {"initialdir": library} if library.is_dir() else {}
        value = filedialog.askopenfilename(filetypes=[("Video lớp sóng", "*.mov *.webm *.mp4")],
                                           parent=self, **options)
        if value:
            self.custom_wave.set(value)
            self.tint_custom.set(Path(value).parent == library)

    def import_sample(self):
        types = [("Video sóng nền đen", "*.mp4 *.mov *.webm *.mkv")]
        value = filedialog.askopenfilename(filetypes=types, parent=self)
        if not value:
            return
        settings = CropDialog(self, title="Cắt mẫu sóng").result
        if settings is None:
            return
        start, length, *crop = settings
        source = Path(value)
        library = SETTINGS.parent / "waves"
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
                self.events.put(("error", str(error)))

        Thread(target=worker, daemon=True).start()

    def begin_work(self, status):
        self.button.state(["disabled"])
        self.import_button.state(["disabled"])
        self.running = True
        self.status.set(status)
        self.after(100, self.check_export)

    def schedule_settings_save(self, *_):
        if self.pending_save:
            self.after_cancel(self.pending_save)
        self.pending_save = self.after(250, self.save_settings)

    def save_settings(self):
        self.pending_save = None
        data = {key: getattr(self, key).get() for key in DEFAULT_WAVE}
        data["bundled_wave_available"] = BUNDLED_WAVE in WAVES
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

    def export(self):
        if not self.videos.paths or not self.tracks.paths:
            messagebox.showerror("Thiếu tệp", "Hãy thêm video và bài hát.", parent=self)
            return
        try:
            minutes = float(self.move_minutes.get().replace(",", "."))
        except ValueError:
            messagebox.showerror("Số phút", "Hãy nhập số phút đổi vị trí. Nhập 0 để giữ nguyên.", parent=self)
            return
        value = filedialog.asksaveasfilename(defaultextension=".mp4", filetypes=[("Video MP4", "*.mp4")])
        if not value:
            return
        output = Path(value)
        save_wave = self.save_wave.get()
        custom = self.custom_wave.get()
        if save_wave and (custom or WAVES[self.wave.get()]) and output.with_name(output.stem + "-song-nhac.mov").exists():
            if not messagebox.askyesno("Ghi đè", "Ghi đè lớp sóng nhạc đã có?", parent=self):
                return
        params = dict(videos=list(self.videos.paths), tracks=list(self.tracks.paths), output=output,
                      resolution=self.resolution.get(), portrait=self.aspect.get() == "9:16",
                      wave=self.wave.get(), wave_color=self.wave_color.get(), save_wave=save_wave,
                      custom_wave=Path(custom) if custom else None,
                      text=self.title_text.get("1.0", "end-1c"), text_color=self.text_color.get(),
                      style=self.style.get(), font=Path(self.font.get()) if self.font.get() else None,
                      move_minutes=minutes, channel_label=self.channel_label.get(),
                      channel_color=self.channel_color.get(),
                      fast=self.fast.get(), fps=int(self.fps.get()), tint_custom=self.tint_custom.get())
        self.begin_work("Đang chuẩn bị…")

        def worker():
            try:
                result = render_montage(**params, progress=lambda text: self.events.put(("progress", text)))
                note = f"MP4 hoàn chỉnh: {output} · {result['seconds']:.2f} giây. Bấm Xem MP4 để phát."
                if result["wave_file"]:
                    note += f"\nLớp sóng dùng để dựng lại: {result['wave_file']}"
                self.events.put(("done", (output.resolve(), note)))
            except Exception as error:
                self.events.put(("error", str(error)))

        Thread(target=worker, daemon=True).start()

    def check_export(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "progress":
                    self.status.set(value)
                    continue
                self.running = False
                self.button.state(["!disabled"])
                self.import_button.state(["!disabled"])
                if kind == "sample":
                    self.custom_wave.set(str(value))
                    self.tint_custom.set(True)
                    self.status.set(f"Đã lưu mẫu sóng: {value}")
                elif kind == "done":
                    self.last_mp4, note = value
                    self.status.set(note)
                else:
                    self.status.set("Xuất thất bại.")
                    messagebox.showerror("Lỗi xuất", value, parent=self)
                return
        except Empty:
            self.after(100, self.check_export)

    def close(self):
        if self.running:
            messagebox.showinfo("Đang xuất", "Hãy chờ xuất xong trước khi đóng.", parent=self)
            return
        if self.pending_save:
            self.after_cancel(self.pending_save)
            self.save_settings()
        self.winfo_toplevel().destroy()


if __name__ == "__main__":
    try:
        root = TkinterDnD.Tk() if TkinterDnD else tk.Tk()
        drag = bool(TkinterDnD)
    except RuntimeError:
        root = tk.Tk()
        drag = False
    root.title("Dance Editor")
    MontageApp(root, drag)
    root.mainloop()
