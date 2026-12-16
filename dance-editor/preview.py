"""Xem đoạn dựng thử trong Tk, dùng khung hình do FFmpeg xuất."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import tkinter as tk
from tkinter import font as tkfont, ttk

from montage import render_montage

PREVIEW_FPS = 15
EDIT_TARGETS = {
    "Tự chọn khung": "auto",
    "Chữ chính · vị trí đầu": "title",
    "Chữ chính · vị trí đổi": "alternate",
    "Tên kênh · cố định": "channel",
    "Sóng nhạc": "wave",
}
FONT_FAMILIES = {"Đậm": ("Arial", "bold"), "Thanh lịch": ("Georgia", "normal"),
                 "Đơn cách": ("Consolas", "normal")}



def make_preview(options, text_phase="start"):
    with TemporaryDirectory(prefix="dance-preview-") as directory:
        root = Path(directory)
        video = root / "preview.rgb"
        info = render_montage(**options, output=video, preview_seconds=6, save_wave=False,
                              fps=PREVIEW_FPS, fast=True, preview_text_phase=text_phase, threads=2,
                              preview_raw=True)
        frames = read_preview_frames(video, info["width"], info["height"])
        return frames, info, options, text_phase


def read_preview_frames(video, width, height):
    header = f"P6\n{width} {height}\n255\n".encode("ascii")
    length = width * height * 3
    frames = []
    with video.open("rb") as source:
        while frame := source.read(length):
            if len(frame) != length:
                raise ValueError("Khung hình xem thử bị thiếu dữ liệu.")
            frames.append(header + frame)
    if not frames:
        raise ValueError("Không đọc được hình xem thử.")
    return frames


class PreviewWindow(tk.Toplevel):
    def __init__(self, parent, refresh, place_wave, build_text_fields, place_text, build_presets,
                 choose_wave_color, build_wave_key_controls, build_wave_tools, ping_pong):
        super().__init__(parent)
        self.title("Xem và chỉnh bố cục")
        self.frames = []
        self.timer = None
        self.image = None
        self.shown_frame = None
        self.bounds = None
        self.drag = None
        self.wave_outline = None
        self.wave_handles = {}
        self.place_wave = place_wave
        self.place_text = place_text
        self.text_frames = {}
        self.text_sizes = {}
        self.text_bounds = {}
        self.text_drag = None
        self.active_phase = "start"
        self.requested_phase = "start"
        self.placing = False
        self.edit_target = tk.StringVar(value=next(iter(EDIT_TARGETS)))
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
        self.canvas.bind("<Button-3>", lambda event: self.pick_wave_color(event, choose_wave_color))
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
        ttk.Checkbutton(controls, text="Lặp xuôi–ngược", variable=ping_pong).pack(side="left", padx=6)
        wave_editor = ttk.LabelFrame(content, text="Tách nền sóng", padding=8)
        build_wave_key_controls(wave_editor)
        wave_tools = ttk.LabelFrame(picture, text="Sóng nhạc", padding=6)
        wave_tools.pack(fill="x", padx=8, pady=(0, 8))
        build_wave_tools(wave_tools, self.focus_wave, lambda: self.toggle_wave_editor(wave_editor),
                         self.zoom_wave)
        ttk.Label(picture, text="Viền vàng: chữ chính · Viền xanh lá: tên kênh · Kéo tay nắm để đổi cỡ").pack(
            anchor="w", padx=8, pady=(0, 8))
        placement = ttk.Frame(picture)
        placement.pack(fill="x", padx=8, pady=(0, 8))
        target_menu = ttk.Combobox(placement, values=list(EDIT_TARGETS), textvariable=self.edit_target,
                                   width=21, state="readonly")
        target_menu.pack(side="left")
        target_menu.bind("<<ComboboxSelected>>", lambda _: self.target_changed(refresh))
        ttk.Button(placement, text="Đặt chữ trên hình", command=self.arm_place).pack(side="left", padx=6)
        self.placement_note = ttk.Label(placement)
        self.placement_note.pack(side="left")
        self.render_status = tk.StringVar()
        ttk.Label(picture, textvariable=self.render_status, wraplength=570).pack(anchor="w", padx=8)
        build_presets(picture).pack(fill="x", padx=8, pady=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self.close)

    def focus_wave(self):
        self.edit_target.set("Sóng nhạc")
        self.placing = False
        self.placement_note.configure(text="")

    def toggle_wave_editor(self, panel):
        if panel.winfo_manager():
            panel.pack_forget()
        else:
            self.pause()
            panel.pack(side="right", fill="y", anchor="n", padx=(0, 8), pady=8)

    def text_phase(self):
        return self.requested_phase

    def target_changed(self, refresh):
        self.placing = False
        self.placement_note.configure(text="")
        target = EDIT_TARGETS[self.edit_target.get()]
        if target in ("title", "alternate"):
            self.requested_phase = "alternate" if target == "alternate" else "start"
        if self.text_phase() != self.active_phase:
            refresh()
        else:
            self.draw_text_handles()

    def arm_place(self):
        target = EDIT_TARGETS[self.edit_target.get()]
        if target not in ("title", "alternate", "channel"):
            self.placement_note.configure(text="Chọn chữ chính hoặc tên kênh trước.")
            return
        self.pause()
        self.placing = True
        self.placement_note.configure(text="Bấm vào vị trí muốn đặt tâm chữ.")

    def position_clicked(self, event):
        if not self.placing or not self.image or self.active_phase != self.text_phase():
            return False
        target = EDIT_TARGETS[self.edit_target.get()]
        item = "channel" if target == "channel" else "title"
        self.placing = False
        self.placement_note.configure(text="")
        x = max(0, min(100, 100 * event.x / self.image.width()))
        y = max(0, min(100, 100 * event.y / self.image.height()))
        self.place_text(target, round(x, 3), round(y, 3), self.text_sizes[item])
        return True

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
        self.text_drag = None
        if self.image:
            channel = self.text_bounds.get("channel")
            on_channel = channel and self.contains(channel, event, 6)
            fallback = not self.text_bounds and event.x >= self.image.width() * .55 and event.y < self.image.height() * .25
            self.open_text_editor(self.channel_entry if on_channel or fallback else self.title_entry)

    def close(self):
        self.pause()
        self.destroy()

    def set_frames(self, result):
        resume = self.timer is not None
        self.pause()
        self.shown_frame = None
        frames, info, options, self.active_phase = result
        self.bounds = info["wave_bounds"]
        self.text_sizes = {"title": options.get("title_size", 5.5), "channel": options.get("channel_size", 3.4)}
        self.text_frames = dict(info["text_frames"])
        for kind, rect in self.estimate_text_bounds(options, info["width"], info["height"]).items():
            if not self.text_frames.get(kind):
                self.text_frames[kind] = [rect]
        self.frames = frames
        position = min(self.seek.get(), len(frames) - 1)
        self.seek.configure(to=len(frames) - 1)
        self.seek.set(position)
        self.show_frame(position)
        if resume:
            self.toggle()

    def estimate_text_bounds(self, options, frame_width, frame_height):
        """Fallback for FFmpeg builds that suppress the expression logs."""
        family, weight = FONT_FAMILIES.get(options.get("style"), FONT_FAMILIES["Đậm"])
        boxes = {}
        for kind, content, default in (
            ("title", options.get("text", ""), (None, .76)),
            ("channel", options.get("channel_label", ""), (.97, .03125)),
        ):
            if self.text_frames.get(kind) or not content.strip():
                continue
            size = max(1, round(min(frame_width, frame_height) * self.text_sizes[kind] / 100))
            face = tkfont.Font(root=self, family=family, size=-size, weight=weight)
            lines = content.splitlines() or [content]
            w = min(frame_width, max(1, max(map(face.measure, lines))))
            h = min(frame_height, max(1, len(lines) * face.metrics("linespace")))
            position = options.get(f"{kind}_position")
            if kind == "title" and self.active_phase == "alternate":
                position = options.get("title_alternate_position")
                x, y = frame_width * .045, frame_height * .055
            elif kind == "title":
                x, y = (frame_width-w)/2, frame_height*default[1]-h/2
            else:
                x, y = frame_width*default[0]-w, frame_height*default[1]
            if position is not None:
                x = frame_width * position[0] / 100 - w / 2
                y = frame_height * position[1] / 100 - h / 2
            boxes[kind] = (round(max(0, min(frame_width-w, x))),
                           round(max(0, min(frame_height-h, y))), w, h)
        return boxes

    def show_frame(self, value):
        if not self.frames:
            return
        index = min(len(self.frames) - 1, int(float(value)))
        if self.shown_frame == index:
            return
        first = self.shown_frame is None
        self.shown_frame = index
        if self.image is None:
            self.image = tk.PhotoImage(master=self, format="ppm", data=self.frames[index])
            self.canvas.itemconfigure(self.image_id, image=self.image)
        else:
            self.image.configure(format="ppm", data=self.frames[index])
        if first:
            self.canvas.configure(width=self.image.width(), height=self.image.height())
            self.canvas.delete("waiting")
            self.draw_handles(self.bounds)
        bounds = {
            name: rectangles[min(index, len(rectangles) - 1)]
            for name, rectangles in self.text_frames.items() if rectangles
        }
        if first or bounds != self.text_bounds:
            self.text_bounds = bounds
            self.draw_text_handles()

    @staticmethod
    def contains(bounds, event, padding=0):
        x, y, width, height = bounds
        return (x-padding <= event.x <= x+width+padding
                and y-padding <= event.y <= y+height+padding)

    def draw_text_handles(self, draft=None):
        self.canvas.delete("text_handles")
        for kind, rect in self.text_bounds.items():
            if draft and draft[0] == kind:
                rect = draft[1]
            x, y, w, h = rect
            color = "#FFC568" if kind == "title" else "#99F3AA"
            self.canvas.create_rectangle(x-2, y-2, x+w+2, y+h+2, outline=color,
                                         dash=(3, 2), tags="text_handles")
            self.canvas.create_rectangle(x+w-4, y+h-4, x+w+5, y+h+5, fill=color,
                                         outline="#183555", tags="text_handles")

    def start_text_drag(self, event):
        target = EDIT_TARGETS[self.edit_target.get()]
        if target == "wave" or self.active_phase != self.text_phase():
            return False
        target = "title" if target == "alternate" else target
        for kind, rect in reversed(tuple(self.text_bounds.items())):
            if target not in ("auto", kind):
                continue
            x, y, w, h = rect
            corner = abs(event.x-(x+w)) <= 10 and abs(event.y-(y+h)) <= 10
            if corner or self.contains(rect, event, 10):
                self.pause()
                self.text_drag = (kind, corner, event.x, event.y, rect)
                return True
        return False

    def text_drag_geometry(self, event):
        kind, corner, start_x, start_y, (x, y, width, height) = self.text_drag
        dx, dy = event.x-start_x, event.y-start_y
        frame_width, frame_height = self.image.width(), self.image.height()
        size = self.text_sizes[kind]
        if corner:
            width, height = max(1, width), max(1, height)
            growth = dx / width if abs(dx / width) >= abs(dy / height) else dy / height
            new_size = max(1, min(25, size * (1 + growth),
                                  size * min(frame_width / width, frame_height / height)))
            scale = new_size / size
            width, height = width*scale, height*scale
        else:
            x, y = x+dx, y+dy
            new_size = size
        x = max(0, min(frame_width-width, x))
        y = max(0, min(frame_height-height, y))
        return kind, (x, y, width, height), new_size

    def finish_text_drag(self, event):
        kind, box, size = self.text_drag_geometry(event)
        self.text_drag = None
        if box == self.text_bounds[kind] and size == self.text_sizes[kind]:
            return
        x, y, w, h = box
        self.draw_text_handles((kind, box))
        # Show the edited resting point, before the title's timed move.
        self.seek.set(0)
        edited = "alternate" if kind == "title" and self.active_phase == "alternate" else kind
        self.place_text(edited, round(100*(x+w/2)/self.image.width(), 3),
                        round(100*(y+h/2)/self.image.height(), 3), round(size, 2))

    def draw_handles(self, bounds):
        if not bounds:
            self.canvas.itemconfigure("wave_handles", state="hidden")
            return
        x, y, width, height = bounds
        if self.wave_outline is None:
            self.wave_outline = self.canvas.create_rectangle(0, 0, 0, 0, outline="#91DCFF",
                                                             dash=(3, 3), tags="wave_handles")
        self.canvas.coords(self.wave_outline, x, y, x + width, y + height)
        self.canvas.itemconfigure(self.wave_outline, state="normal")
        points = self.handle_points(bounds)
        for name, handle in self.wave_handles.items():
            if name not in points:
                self.canvas.itemconfigure(handle, state="hidden")
        for name, (hx, hy) in points.items():
            if name not in self.wave_handles:
                self.wave_handles[name] = self.canvas.create_rectangle(
                    0, 0, 0, 0, fill="#A5E7FF", outline="#183555", tags="wave_handles")
            handle = self.wave_handles[name]
            self.canvas.coords(handle, hx-4, hy-4, hx+4, hy+4)
            self.canvas.itemconfigure(handle, state="normal")

    def pick_wave_color(self, event, choose_wave_color):
        if self.bounds and self.contains(self.bounds, event, 4):
            choose_wave_color(self)

    def handle_points(self, bounds):
        x, y, w, h = bounds
        frame_width, frame_height = self.image.width(), self.image.height()

        def pin(px, py):
            return max(6, min(frame_width - 6, px)), max(6, min(frame_height - 6, py))

        if x >= frame_width or y >= frame_height or x+w <= 0 or y+h <= 0:
            return {"move": pin(x + w/2, y + h/2)}
        return {"left": pin(x, y+h/2), "right": pin(x+w, y+h/2),
                "top": pin(x+w/2, y), "bottom": pin(x+w/2, y+h),
                "top_left": pin(x, y), "top_right": pin(x+w, y),
                "bottom_left": pin(x, y+h), "bottom_right": pin(x+w, y+h)}

    def start_resize(self, event):
        if self.position_clicked(event) or self.start_text_drag(event):
            return
        if EDIT_TARGETS[self.edit_target.get()] not in ("auto", "wave") or not self.bounds:
            return
        handles = self.handle_points(self.bounds)
        handle, distance = min(
            ((key, (event.x-x)**2 + (event.y-y)**2) for key, (x, y) in handles.items()),
            key=lambda item: item[1])
        if distance <= 11**2:
            self.pause()
            self.drag = (handle, event.x, event.y, self.bounds)
            return
        x, y, width, height = self.bounds
        if x <= event.x <= x + width and y <= event.y <= y + height:
            self.pause()
            self.drag = ("move", event.x, event.y, self.bounds)

    def drag_resize(self, event):
        if self.text_drag:
            kind, box, _ = self.text_drag_geometry(event)
            self.draw_text_handles((kind, box))
            return None
        if not self.drag:
            return None
        handle, start_x, start_y, (x, y, width, height) = self.drag
        dx, dy = event.x - start_x, event.y - start_y
        if handle == "move":
            x += dx
            y += dy
        else:
            if "left" in handle:
                shift = min(dx, width - 2)
                x += shift
                width -= shift
            if "right" in handle:
                width = max(2, width + dx)
            if "top" in handle:
                shift = min(dy, height - 2)
                y += shift
                height -= shift
            if "bottom" in handle:
                height = max(2, height + dy)
        moved = (x, y, width, height)
        self.draw_handles(moved)
        return moved

    def end_resize(self, event):
        if self.text_drag:
            self.finish_text_drag(event)
            return
        moved = self.drag_resize(event)
        self.drag = None
        if moved:
            self.apply_wave_bounds(moved)

    def zoom_wave(self, factor):
        if not self.bounds:
            return
        self.pause()
        self.focus_wave()
        x, y, width, height = self.bounds
        scale = max(factor, 2 / min(width, height))
        new_width, new_height = width * scale, height * scale
        self.apply_wave_bounds((x + (width-new_width)/2, y + (height-new_height)/2, new_width, new_height))

    def apply_wave_bounds(self, bounds):
        if bounds == self.bounds:
            return
        self.bounds = bounds
        self.draw_handles(bounds)
        x, y, width, height = bounds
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
            self.play_anchor = self.seek.get()
            self.play_started = monotonic()
            self.advance()

    def advance(self):
        elapsed = monotonic() - self.play_started
        played = int(elapsed * PREVIEW_FPS)
        next_frame = (self.play_anchor + played) % len(self.frames)
        self.seek.set(next_frame)
        self.show_frame(next_frame)
        delay = max(1, round(1000 * ((played + 1) / PREVIEW_FPS - elapsed)))
        self.timer = self.after(delay, self.advance)
