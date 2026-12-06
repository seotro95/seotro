"""Giao diện desktop tiếng Việt cho Dance Editor."""
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dance_edit import SIZES, render


class Editor(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=24)
        self.grid(sticky="nsew")
        self.columnconfigure(1, weight=1)
        self.fields = {}
        ttk.Label(self, text="Dựng clip nhảy", font=("TkDefaultFont", 20, "bold")).grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 16))
        for row, (name, label) in enumerate((
            ("source", "Video nguồn"), ("music", "Nhạc thay thế"), ("output", "Lưu MP4"),
        ), 1):
            self.field(row, name, label)
            ttk.Button(self, text="Chọn tệp…", command=lambda key=name: self.choose(key)).grid(
                row=row, column=2, padx=(8, 0))
        for row, (name, label, value) in enumerate((
            ("start", "Bắt đầu trong nguồn (giây)", "0"),
            ("length", "Độ dài xuất (giây)", ""),
            ("cut", "Đổi góc trong đoạn xuất (giây)", ""),
            ("zoom", "Mức zoom (1–2×)", "1.18"),
            ("bpm", "BPM (trống để tự dò)", ""),
            ("offset", "Nhịp đầu (giây, tùy chọn)", ""),
        ), 4):
            self.field(row, name, label, value)
        ttk.Label(self, text="Tỉ lệ khung hình").grid(row=10, column=0, sticky="w")
        self.aspect = tk.StringVar(value="16:9")
        ttk.Combobox(self, values=list(SIZES), state="readonly", textvariable=self.aspect,
                     width=8).grid(row=10, column=1, sticky="w")
        self.snap = tk.BooleanVar()
        self.color = tk.BooleanVar(value=True)
        ttk.Checkbutton(self, text="Căn điểm đổi góc theo nhạc", variable=self.snap).grid(
            row=11, column=0, columnspan=3, sticky="w", pady=(10, 0))
        ttk.Checkbutton(self, text="Tăng nhẹ độ đậm màu", variable=self.color).grid(
            row=12, column=0, columnspan=3, sticky="w")
        self.button = ttk.Button(self, text="Xuất video", command=self.export)
        self.button.grid(row=13, column=0, sticky="w", pady=(12, 6))
        self.status = tk.StringVar(value="Để trống điểm đổi góc để dùng mốc của clip mẫu.")
        ttk.Label(self, textvariable=self.status, wraplength=520).grid(
            row=14, column=0, columnspan=3, sticky="w")
        self.results = Queue()
        self.running = False
        root.protocol("WM_DELETE_WINDOW", self.close)

    def field(self, row, key, label, default=""):
        variable = self.fields[key] = tk.StringVar(value=default)
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12))
        ttk.Entry(self, textvariable=variable, width=35).grid(
            row=row, column=1, sticky="ew", pady=4)

    def choose(self, name):
        if name == "output":
            value = filedialog.asksaveasfilename(defaultextension=".mp4",
                                                 filetypes=[("Video MP4", "*.mp4")])
        else:
            value = filedialog.askopenfilename()
        if value:
            self.fields[name].set(value)
            if name == "source" and not self.fields["output"].get():
                path = Path(value)
                self.fields["output"].set(str(path.with_name(path.stem + "-dance.mp4")))

    def export(self):
        data = {key: field.get().strip() for key, field in self.fields.items()}
        if not data["source"] or not data["output"]:
            messagebox.showerror("Thiếu tệp", "Chọn video nguồn và nơi lưu MP4.")
            return
        try:
            numbers = {key: float(data[key].replace(",", ".")) if data[key] else None
                       for key in ("start", "length", "cut", "zoom", "bpm", "offset")}
        except ValueError:
            messagebox.showerror("Thông số", "Kiểm tra các ô thời gian, zoom và BPM.")
            return
        numbers["start"] = 0 if numbers["start"] is None else numbers["start"]
        numbers["zoom"] = 1.18 if numbers["zoom"] is None else numbers["zoom"]
        source, output = Path(data["source"]), Path(data["output"])
        music = Path(data["music"]) if data["music"] else None
        if output.exists() and not messagebox.askyesno("Lưu MP4", "Ghi đè tệp đã có?"):
            return
        options = dict(aspect=self.aspect.get(), snap=self.snap.get(), color=self.color.get(), **numbers)
        self.running = True
        self.button.state(["disabled"])
        self.status.set("Đang dựng và xuất MP4…")

        def worker():
            try:
                result = render(source, output, music, **options)
                text = f"Đã lưu {output}\nĐiểm đổi góc ở {result['cut_seconds']:.3f} giây."
                if result["estimated_bpm"] is not None:
                    text += f" BPM dùng để căn nhịp {result['estimated_bpm']:.1f}."
                self.results.put((True, text))
            except (ValueError, OSError) as exc:
                self.results.put((False, str(exc)))

        Thread(target=worker, daemon=True).start()
        self.after(100, self.finish)

    def finish(self):
        try:
            success, text = self.results.get_nowait()
        except Empty:
            self.after(100, self.finish)
            return
        self.running = False
        self.button.state(["!disabled"])
        self.status.set(text if success else "Xuất video thất bại.")
        if not success:
            messagebox.showerror("Lỗi xuất video", text)

    def close(self):
        if self.running:
            messagebox.showinfo("Đang xuất", "Hãy chờ video xuất xong trước khi đóng.")
        else:
            self.winfo_toplevel().destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.title("Dance Editor")
    root.columnconfigure(0, weight=1)
    Editor(root)
    root.mainloop()
