"""Xem đoạn dựng thử trong Tk, dùng khung hình do FFmpeg xuất."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk

from montage import command, render_montage

PREVIEW_FPS = 10


def make_preview(options):
    with TemporaryDirectory(prefix="dance-preview-") as directory:
        root = Path(directory)
        video = root / "preview.mp4"
        render_montage(**options, output=video, preview_seconds=6, save_wave=False,
                       fps=15, fast=True)
        command(["-i", str(video), "-an", "-vf", f"fps={PREVIEW_FPS}", "-threads", "1",
                 str(root / "%03d.png")])
        frames = [file.read_bytes() for file in sorted(root.glob("*.png"))]
        if not frames:
            raise ValueError("Không đọc được hình xem thử.")
        return frames


class PreviewWindow(tk.Toplevel):
    def __init__(self, parent, refresh):
        super().__init__(parent)
        self.title("Xem và chỉnh bố cục")
        self.frames = []
        self.timer = None
        self.image = None
        self.canvas = ttk.Label(self, text="Đang tạo đoạn xem thử…", anchor="center")
        self.canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.seek = tk.Scale(self, orient="horizontal", from_=0, to=0, showvalue=False,
                             command=self.show_frame)
        self.seek.pack(fill="x", padx=8)
        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=8, pady=(4, 8))
        self.play = ttk.Button(controls, text="Phát", command=self.toggle)
        self.play.pack(side="left")
        ttk.Button(controls, text="Cập nhật xem thử", command=refresh).pack(side="left", padx=8)
        self.notice = ttk.Label(controls, text="Đoạn xem thử tối đa 6 giây · tắt tiếng")
        self.notice.pack(side="left")
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        self.pause()
        self.destroy()

    def set_frames(self, frames):
        self.pause()
        self.frames = frames
        self.seek.configure(to=len(frames) - 1)
        self.seek.set(0)
        self.show_frame(0)

    def show_frame(self, value):
        if self.frames:
            index = min(len(self.frames) - 1, int(float(value)))
            self.image = tk.PhotoImage(master=self, data=self.frames[index], format="png")
            self.canvas.configure(image=self.image, text="")

    def pause(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        self.play.configure(text="Phát")

    def toggle(self):
        if self.timer:
            self.pause()
        elif self.frames:
            self.play.configure(text="Tạm dừng")
            self.advance()

    def advance(self):
        self.seek.set((self.seek.get() + 1) % len(self.frames))
        self.timer = self.after(1000 // PREVIEW_FPS, self.advance)
