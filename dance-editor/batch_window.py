"""Hàng đợi xuất trong ứng dụng desktop."""
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import messagebox, ttk

from batch import MAX_JOBS, MAX_LANES, check_jobs, render_jobs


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

    def add(self):
        if self.running or self.editor.running:
            return
        if len(self.jobs) >= MAX_JOBS:
            self.summary.set("Đã đủ 10 video. Xóa một mục trước khi thêm.")
            return
        job = self.editor.export_options(parent=self)
        if not job:
            return
        try:
            check_jobs([*self.jobs.values(), job])
        except ValueError as error:
            messagebox.showerror("Hàng đợi", str(error), parent=self)
            return
        index = self.count
        self.count += 1
        self.jobs[index] = job
        self.states[index] = "pending"
        self.tree.insert("", "end", iid=str(index),
                         values=(job["output"].name, job["resolution"], "Đang chờ"))
        self.tree.selection_set(str(index))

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
        if self.running or self.editor.running:
            return
        pending = [(index, job) for index, job in self.jobs.items() if self.states[index] != "done"]
        if not pending:
            self.summary.set("Thêm dự án mới để tiếp tục.")
            return
        lanes = self.lanes.get()
        self.running = True
        self.set_controls(False)
        self.summary.set(f"Đang chạy {len(pending)} dự án, tối đa {lanes} luồng…")

        def worker():
            try:
                render_jobs(pending, lanes, lambda *event: self.events.put(event))
            except Exception as error:
                self.events.put((None, "error", str(error)))
            finally:
                self.events.put((None, "finished", ""))

        Thread(target=worker, daemon=True).start()
        self.after(100, self.poll)

    def set_controls(self, enabled):
        for widget in (self.add_button, self.remove_button, self.start_button,
                       self.editor.button, self.editor.preview_button,
                       self.editor.import_button, self.editor.import_set_button, self.editor.import_tro_button):
            widget.state(["!disabled" if enabled else "disabled"])

    def poll(self):
        try:
            while True:
                index, state, text = self.events.get_nowait()
                if state == "finished":
                    self.running = False
                    self.set_controls(True)
                    done = sum(state == "done" for state in self.states.values())
                    failed = sum(state == "error" for state in self.states.values())
                    self.summary.set(f"Hoàn tất {done} · Lỗi {failed}")
                    return
                if index is None:
                    messagebox.showerror("Lỗi hàng đợi", text, parent=self)
                    continue
                self.states[index] = state
                self.details[index] = text
                self.tree.set(str(index), "state", text if state != "error" else "Lỗi · xem Chi tiết")
                if state == "done":
                    self.editor.last_mp4 = self.jobs[index]["output"].resolve()
        except Empty:
            self.after(100, self.poll)
