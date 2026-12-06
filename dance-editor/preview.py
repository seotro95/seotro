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
        info = render_montage(**options, output=video, preview_seconds=6, save_wave=False,
                              fps=15, fast=True)
        command(["-i", str(video), "-an", "-vf", f"fps={PREVIEW_FPS}", "-threads", "1",
                 str(root / "%03d.png")])
        frames = [file.read_bytes() for file in sorted(root.glob("*.png"))]
        if not frames:
            raise ValueError("Không đọc được hình xem thử.")
        return frames, info["wave_bounds"]


class PreviewWindow(tk.Toplevel):
    def __init__(self, parent, refresh, resize_wave):
        super().__init__(parent)
        self.title("Xem và chỉnh bố cục")
        self.frames = []
        self.timer = None
        self.image = None
        self.bounds = None
        self.drag = None
        self.resize_wave = resize_wave
        self.canvas = tk.Canvas(self, width=640, height=360, background="#10151C",
                                borderwidth=0, highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        self.canvas.create_text(12, 12, anchor="nw", text="Đang tạo đoạn xem thử…", fill="white",
                                tags="waiting")
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<ButtonPress-1>", self.start_resize)
        self.canvas.bind("<B1-Motion>", self.drag_resize)
        self.canvas.bind("<ButtonRelease-1>", self.end_resize)
        self.seek = tk.Scale(self, orient="horizontal", from_=0, to=0, showvalue=False,
                             command=self.show_frame)
        self.seek.pack(fill="x", padx=8)
        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=8, pady=(4, 8))
        self.play = ttk.Button(controls, text="Phát", command=self.toggle)
        self.play.pack(side="left")
        ttk.Button(controls, text="Cập nhật xem thử", command=refresh).pack(side="left", padx=8)
        ttk.Button(controls, text="Khôi phục cỡ sóng", command=lambda: resize_wave(0, 0)).pack(side="left")
        ttk.Label(self, text="Kéo tay nắm hai bên hoặc phía trên của sóng · Đoạn thử tắt tiếng").pack(
            anchor="w", padx=8, pady=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        self.pause()
        self.destroy()

    def set_frames(self, result):
        self.pause()
        frames, self.bounds = result
        self.frames = frames
        position = min(self.seek.get(), len(frames) - 1)
        self.seek.configure(to=len(frames) - 1)
        self.seek.set(position)
        self.show_frame(position)

    def show_frame(self, value):
        if self.frames:
            index = min(len(self.frames) - 1, int(float(value)))
            self.image = tk.PhotoImage(master=self, data=self.frames[index], format="png")
            self.canvas.configure(width=self.image.width(), height=self.image.height())
            self.canvas.itemconfigure(self.image_id, image=self.image)
            self.canvas.delete("waiting")
            self.draw_handles(self.bounds)

    def draw_handles(self, bounds):
        self.canvas.delete("wave_handles")
        if bounds:
            x, y, w, h = bounds
            self.canvas.create_rectangle(x, y, x+w, y+h, outline="#91DCFF", dash=(3, 3),
                                         tags="wave_handles")
            for hx, hy in self.handle_points(bounds).values():
                self.canvas.create_rectangle(hx-4, hy-4, hx+4, hy+4, fill="#A5E7FF",
                                             outline="#183555", tags="wave_handles")

    @staticmethod
    def handle_points(bounds):
        x, y, w, h = bounds
        return {"left": (x, y+h/2), "right": (x+w, y+h/2), "top": (x+w/2, y),
                "top_left": (x, y), "top_right": (x+w, y)}

    def start_resize(self, event):
        if not self.bounds:
            return
        for handle, (x, y) in self.handle_points(self.bounds).items():
            if abs(event.x-x) <= 11 and abs(event.y-y) <= 11:
                self.pause()
                self.drag = (handle, event.x, event.y, self.bounds)
                return

    def drag_resize(self, event):
        if not self.drag:
            return None
        handle, start_x, start_y, (_, y, w, h) = self.drag
        new_w, new_h = w, h
        if "left" in handle:
            new_w += 2 * (start_x - event.x)
        if "right" in handle:
            new_w += 2 * (event.x - start_x)
        if "top" in handle:
            new_h += start_y - event.y
        new_w = max(8, min(self.image.width(), new_w))
        new_h = max(4, min(self.image.height() * .6, new_h))
        resized = ((self.image.width() - new_w) / 2, y + h - new_h, new_w, new_h)
        self.draw_handles(resized)
        return resized

    def end_resize(self, event):
        resized = self.drag_resize(event)
        self.drag = None
        if resized and resized[2:] != self.bounds[2:]:
            self.bounds = resized
            _, _, width, height = resized
            self.resize_wave(round(100 * width / self.image.width(), 2),
                             round(100 * height / self.image.height(), 2))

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
