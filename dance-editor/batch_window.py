"""Hàng đợi xuất trong ứng dụng desktop."""
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import messagebox, ttk

from batch import MAX_JOBS, MAX_LANES, check_jobs, render_jobs
from dance_edit import ExportCancellation


class BatchWindow(tk.Toplevel):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.title("Hàng đợi xuất video · tối đa 10")
        self.jobs = {}
        self.states = {}
        self.details = {}
        self.count = 0
        self.running = False
        self.cancel = None
        self.auto_continue = False
        self.events = Queue()
        self.lanes = tk.IntVar(value=1)
        self.tree = ttk.Treeview(self, columns=("file", "resolution", "state"), show="headings",
                                 selectmode="browse", height=MAX_JOBS)
        for column, text, width in (("file", "Tên MP4", 250), ("resolution", "Độ phân giải", 95),
                                    ("state", "Trạng thái", 200)):
            self.tree.heading(column, text=text)
            self.tree.column(column, width=width)
        self.tree.pack(fill="both", expand=True, padx=8, pady=8)
        controls = ttk.Frame(self)
        controls.pack(fill="x", padx=8, pady=(0, 6))
        self.add_button = ttk.Button(controls, text="Thêm dự án hiện tại", command=self.add)
        self.add_button.pack(side="left")
        self.remove_button = ttk.Button(controls, text="Xóa mục", command=self.remove)
        self.remove_button.pack(side="left", padx=(5, 8))
        ttk.Label(controls, text="Luồng").pack(side="left")
        ttk.Combobox(controls, textvariable=self.lanes, values=list(range(1, MAX_LANES + 1)),
                     state="readonly", width=3).pack(side="left", padx=4)
        self.start_button = ttk.Button(controls, text="Chạy hàng đợi", command=self.start)
        self.start_button.pack(side="left", padx=4)
        ttk.Button(controls, text="Chi tiết", command=self.show_detail).pack(side="left")
        self.summary = tk.StringVar(value="Chọn tệp và thiết lập ở cửa sổ chính, rồi thêm từng dự án.")
        ttk.Label(self, textvariable=self.summary, wraplength=560).pack(anchor="w", padx=8, pady=(0, 8))
        self.protocol("WM_DELETE_WINDOW", self.withdraw)

    def add(self, *, parent=None, auto_continue=False):
        parent = parent or self
        if len(self.jobs) >= MAX_JOBS:
            messagebox.showinfo("Hàng đợi", "Đã đủ 10 video. Xóa một mục trước khi thêm.", parent=parent)
            return
        job = self.editor.export_options(parent=parent)
        if not job:
            return
        try:
            check_jobs([*self.jobs.values(), job], active=self.editor.active_export)
        except ValueError as error:
            messagebox.showerror("Hàng đợi", str(error), parent=parent)
            return
        index = self.count
        self.count += 1
        self.jobs[index] = job
        self.states[index] = "pending"
        self.tree.insert("", "end", iid=str(index),
                         values=(job["output"].name, job["resolution"], "Đang chờ"))
        self.tree.selection_set(str(index))
        if auto_continue:
            self.auto_continue = True
        self.start_next()
        return job

    def selection(self):
        selected = self.tree.selection()
        return int(selected[0]) if selected else None

    def remove(self):
        index = self.selection()
        if not self.running and index is not None:
            self.tree.delete(str(index))
            del self.jobs[index], self.states[index]
            self.details.pop(index, None)

    def show_detail(self):
        index = self.selection()
        if index is not None:
            detail = self.details.get(index, "Đang chờ chạy")
            messagebox.showinfo("Chi tiết tác vụ", f"{self.jobs[index]['output']}\n\n{detail}",
                                parent=self)

    def start(self):
        if self.running:
            return
        for index, state in self.states.items():
            if state in ("error", "stopped"):
                self.states[index] = "pending"
                self.tree.set(str(index), "state", "Đang chờ")
        self.auto_continue = True
        self.start_next()

    def start_next(self):
        if not self.auto_continue or self.running:
            return
        pending = [(index, job) for index, job in self.jobs.items() if self.states[index] == "pending"]
        if not pending:
            self.auto_continue = False
            return
        if self.editor.export_running:
            self.summary.set("Video trong hàng chờ sẽ xuất khi tác vụ hiện tại kết thúc.")
            return
        lanes = self.lanes.get()
        cancel = self.cancel = ExportCancellation()
        self.running = True
        self.set_controls(False)
        self.summary.set(f"Đang chạy {len(pending)} dự án, tối đa {lanes} luồng…")

        def worker():
            try:
                render_jobs(pending, lanes, lambda *event: self.events.put(event), cancel=cancel)
            except Exception as error:
                self.events.put((None, "error", str(error)))
            finally:
                self.events.put((None, "finished", ""))

        Thread(target=worker, daemon=True).start()
        self.after(100, self.poll)

    def stop(self):
        self.auto_continue = False
        if self.running:
            self.summary.set("Đang dừng hàng đợi…")
            self.cancel.stop()
            self.editor.update_export_button()

    def set_controls(self, enabled):
        for widget in (self.remove_button, self.start_button):
            widget.state(["!disabled" if enabled else "disabled"])
        self.editor.update_export_button()

    def poll(self):
        try:
            while True:
                index, state, text = self.events.get_nowait()
                if state == "finished":
                    paused = self.cancel.stopped.is_set()
                    self.running = False
                    self.set_controls(True)
                    done = sum(state == "done" for state in self.states.values())
                    failed = sum(state == "error" for state in self.states.values())
                    remaining = sum(state == "pending" for state in self.states.values())
                    self.summary.set(f"Đã dừng · Còn chờ {remaining}" if paused else
                                     f"Hoàn tất {done} · Lỗi {failed} · Đang chờ {remaining}")
                    self.start_next()
                    return
                if index is None:
                    self.auto_continue = False
                    messagebox.showerror("Lỗi hàng đợi", text, parent=self)
                    continue
                self.states[index] = state
                self.details[index] = text
                self.tree.set(str(index), "state", text if state != "error" else "Lỗi · xem Chi tiết")
                if state == "done":
                    self.editor.last_mp4 = self.jobs[index]["output"].resolve()
        except Empty:
            self.after(100, self.poll)
