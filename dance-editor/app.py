"""Giao diện ghép video theo danh sách nhạc."""
import json
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Thread
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from montage import FONTS, RESOLUTIONS, WAVES, render_montage

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:
    TkinterDnD = None

SETTINGS = Path.home() / ".dance-editor" / "wave.json"
DEFAULT_WAVE = {"wave": "Sóng nét", "wave_color": "#26E6CF", "custom_wave": "", "save_wave": True}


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
        self.pending_save = None
        try:
            saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if not isinstance(saved, dict):
            saved = {}
        self.wave = tk.StringVar(value=saved.get("wave", DEFAULT_WAVE["wave"]))
        if self.wave.get() not in WAVES:
            self.wave.set(DEFAULT_WAVE["wave"])
        self.wave_color = tk.StringVar(value=saved.get("wave_color", DEFAULT_WAVE["wave_color"]))
        self.custom_wave = tk.StringVar(value=saved.get("custom_wave", ""))
        self.save_wave = tk.BooleanVar(value=saved.get("save_wave") is not False)
        self.text_color = tk.StringVar(value="#FFFFFF")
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
        self.combo(wave_panel, "Kiểu sóng", self.wave, WAVES, 0)
        self.color(wave_panel, "Màu sóng", self.wave_color, 1)
        ttk.Button(wave_panel, text="Thêm lớp sóng video…",
                   command=lambda: self.pick(self.custom_wave, [("Video lớp sóng", "*.mov *.webm *.mp4")])).grid(row=2, column=0, sticky="w", pady=3)
        ttk.Button(wave_panel, text="Bỏ lớp thêm", command=lambda: self.custom_wave.set("")).grid(row=2, column=1, sticky="w")
        ttk.Label(wave_panel, textvariable=self.custom_wave, wraplength=280).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(wave_panel, text="Lưu lớp sóng riêng (.mov)", variable=self.save_wave).grid(row=4, column=0, columnspan=2, sticky="w")

        text_panel = ttk.LabelFrame(self, text="Văn bản / tên kênh", padding=8)
        text_panel.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=6)
        self.title_text = tk.Text(text_panel, height=3, width=28, wrap="word")
        self.title_text.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        self.combo(text_panel, "Mẫu chữ", self.style, FONTS, 1)
        self.color(text_panel, "Màu chữ", self.text_color, 2)
        ttk.Button(text_panel, text="Thêm phông chữ…",
                   command=lambda: self.pick(self.font, [("Phông chữ", "*.ttf *.otf")])).grid(row=3, column=0, sticky="w")
        ttk.Button(text_panel, text="Dùng mẫu chữ", command=lambda: self.font.set("")).grid(row=3, column=1, sticky="w")
        ttk.Label(text_panel, textvariable=self.font, wraplength=260).grid(row=4, column=0, columnspan=2, sticky="w")

        export = ttk.Frame(self)
        export.grid(row=3, column=0, columnspan=2, sticky="ew", pady=6)
        self.combo(export, "Độ phân giải", self.resolution, RESOLUTIONS, 0)
        self.combo(export, "Khung hình", self.aspect, ("16:9", "9:16"), 1)
        self.button = ttk.Button(export, text="Tự động edit và xuất MP4", command=self.export)
        self.button.grid(row=0, column=2, rowspan=2, padx=14)
        ttk.Label(self, textvariable=self.status, wraplength=620).grid(row=4, column=0, columnspan=2, sticky="w")
        for variable in (self.wave, self.wave_color, self.custom_wave, self.save_wave):
            variable.trace_add("write", self.schedule_settings_save)
        root.protocol("WM_DELETE_WINDOW", self.close)

    def combo(self, parent, label, value, choices, row):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
        ttk.Combobox(parent, textvariable=value, values=list(choices), state="readonly",
                     width=14).grid(row=row, column=1, sticky="w")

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

    def schedule_settings_save(self, *_):
        if self.pending_save:
            self.after_cancel(self.pending_save)
        self.pending_save = self.after(250, self.save_settings)

    def save_settings(self):
        self.pending_save = None
        data = {key: getattr(self, key).get() for key in DEFAULT_WAVE}
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=SETTINGS.parent) as temp:
                stage = Path(temp) / "wave.json"
                stage.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                stage.replace(SETTINGS)
        except OSError as error:
            self.status.set(f"Không lưu được thiết lập sóng: {error}")

    def export(self):
        if not self.videos.paths or not self.tracks.paths:
            messagebox.showerror("Thiếu tệp", "Hãy thêm video và bài hát.", parent=self)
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
                      style=self.style.get(), font=Path(self.font.get()) if self.font.get() else None)
        self.button.state(["disabled"])
        self.running = True
        self.status.set("Đang chuẩn bị…")

        def worker():
            try:
                result = render_montage(**params, progress=lambda text: self.events.put(("progress", text)))
                note = f"Đã lưu {output} · {result['seconds']:.2f} giây"
                if result["wave_file"]:
                    note += f"\nLớp sóng đã lưu tại {result['wave_file']}"
                self.events.put(("done", note))
            except Exception as error:
                self.events.put(("error", str(error)))

        Thread(target=worker, daemon=True).start()
        self.after(100, self.check_export)

    def check_export(self):
        try:
            while True:
                kind, text = self.events.get_nowait()
                if kind == "progress":
                    self.status.set(text)
                    continue
                self.running = False
                self.button.state(["!disabled"])
                self.status.set(text if kind == "done" else "Xuất thất bại.")
                if kind == "error":
                    messagebox.showerror("Lỗi xuất", text, parent=self)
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
