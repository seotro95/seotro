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
    def __init__(self, parent, refresh, place_wave, build_text_fields):
        super().__init__(parent)
        self.title("Xem và chỉnh bố cục")
        self.frames = []
        self.timer = None
        self.image = None
        self.bounds = None
        self.drag = None
        self.place_wave = place_wave
        self.text_editor_visible = False
        content = ttk.Frame(self)
        content.pack(fill="both", expand=True)
        picture = ttk.Frame(content)
        picture.pack(side="left", fill="both", expand=True)
        self.text_editor = ttk.LabelFrame(content, text="Sửa chữ trên bản xem thử", padding=8)
        self.title_entry, self.channel_entry = build_text_fields(self.text_editor)
        self.canvas = tk.Canvas(picture, width=640, height=360, background="#10151C",
                                borderwidth=0, highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        self.canvas.create_text(12, 12, anchor="nw", text="Đang tạo đoạn xem thử…", fill="white",
                                tags="waiting")
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<ButtonPress-1>", self.start_resize)
        self.canvas.bind("<B1-Motion>", self.drag_resize)
        self.canvas.bind("<ButtonRelease-1>", self.end_resize)
        self.canvas.bind("<Double-Button-1>", self.focus_preview_text)
        self.seek = tk.Scale(picture, orient="horizontal", from_=0, to=0, showvalue=False,
                             command=self.show_frame)
        self.seek.pack(fill="x", padx=8)
        controls = ttk.Frame(picture)
        controls.pack(fill="x", padx=8, pady=(4, 8))
        self.play = ttk.Button(controls, text="Phát", command=self.toggle)
        self.play.pack(side="left")
        ttk.Button(controls, text="Cập nhật xem thử", command=refresh).pack(side="left", padx=8)
        self.text_button = ttk.Button(controls, text="Sửa chữ", command=self.toggle_text_editor)
        self.text_button.pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="Khôi phục khung sóng", command=lambda: place_wave(0, 0)).pack(side="left")
        ttk.Label(picture, text="Kéo trong khung để di chuyển · Kéo tay nắm để đổi kích thước").pack(
            anchor="w", padx=8, pady=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self.close)

    def toggle_text_editor(self):
        if self.text_editor_visible:
            self.text_editor.pack_forget()
            self.text_button.configure(text="Sửa chữ")
            self.text_editor_visible = False
        else:
            self.open_text_editor(self.title_entry)

    def open_text_editor(self, field):
        self.pause()
        if not self.text_editor_visible:
            self.text_editor.pack(side="right", fill="y", anchor="n", padx=(0, 8), pady=8)
            self.text_editor_visible = True
            self.text_button.configure(text="Ẩn phần chữ")
        field.focus_set()

    def focus_preview_text(self, event):
        self.drag = None
        if self.image:
            is_channel = event.x >= self.image.width() * .55 and event.y < self.image.height() * .25
            self.open_text_editor(self.channel_entry if is_channel else self.title_entry)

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
        x, y, width, height = self.bounds
        if x <= event.x <= x + width and y <= event.y <= y + height:
            self.pause()
            self.drag = ("move", event.x, event.y, self.bounds)

    def drag_resize(self, event):
        if not self.drag:
            return None
        handle, start_x, start_y, (x, y, width, height) = self.drag
        dx, dy = event.x - start_x, event.y - start_y
        frame_width, frame_height = self.image.width(), self.image.height()
        if handle == "move":
            x += dx
            y += dy
        else:
            center_x = x + width / 2
            bottom = y + height
            if "left" in handle:
                width -= 2 * dx
            if "right" in handle:
                width += 2 * dx
            if "top" in handle:
                height -= dy
            width = max(8, min(frame_width, width))
            height = max(4, min(frame_height * .6, height))
            x = center_x - width / 2
            y = bottom - height
        x = max(0, min(frame_width - width, x))
        y = max(0, min(frame_height - height, y))
        moved = (x, y, width, height)
        self.draw_handles(moved)
        return moved

    def end_resize(self, event):
        moved = self.drag_resize(event)
        self.drag = None
        if moved and moved != self.bounds:
            self.bounds = moved
            x, y, width, height = moved
            frame_width, frame_height = self.image.width(), self.image.height()
            self.place_wave(
                round(100 * width / frame_width, 3), round(100 * height / frame_height, 3),
                round(100 * (x + width / 2) / frame_width, 3),
                round(100 * (y + height / 2) / frame_height, 3),
            )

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
