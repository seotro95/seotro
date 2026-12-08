"""Xuất nhiều dự án độc lập với giới hạn luồng theo CPU."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path

from dance_edit import ExportStopped
from montage import DEFAULT_WAVE_MODE, WAVES, render_montage
from wave_styles import ORIGINAL_WAVES

MAX_LANES = 10
MAX_JOBS = 10


def check_jobs(jobs, *, active=None):
    if len(jobs) > MAX_JOBS:
        raise ValueError(f"Hàng đợi chứa tối đa {MAX_JOBS} video.")
    outputs = set()
    inputs = set()
    for job in [*jobs, *([active] if active is not None else [])]:
        output = job["output"].resolve()
        wave = job.get("wave", DEFAULT_WAVE_MODE)
        sample = job.get("custom_wave") or ORIGINAL_WAVES.get(wave)
        files = {output}
        if job.get("save_wave", True) and (sample or WAVES[wave]):
            files.add(output.with_name(output.stem + "-song-nhac.mov").resolve())
        overlap = outputs & files
        if overlap:
            raise ValueError(f"Hai tác vụ dùng chung tệp đích: {next(iter(overlap))}")
        outputs |= files
        inputs.update(path.resolve() for path in [
            *job["videos"], *job["tracks"], sample,
            job.get("logo"), job.get("font"),
        ] if path)
    if outputs & inputs:
        raise ValueError(f"Tệp đích cũng là nguồn của hàng đợi: {next(iter(outputs & inputs))}")


def cpu_budget():
    cores = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if quota != "max":
            cores = min(cores, max(1, int(quota) // int(period)))
    except (OSError, ValueError):
        pass
    return max(1, cores)


def render_jobs(jobs, lanes, notify, *, cancel=None):
    """Run the snapshot; one job failure does not interrupt other jobs."""
    tasks = list(jobs)
    if not tasks or not 1 <= lanes <= MAX_LANES:
        raise ValueError(f"Hàng đợi phải có dự án và số luồng phải từ 1 đến {MAX_LANES}.")
    check_jobs([options for _, options in tasks])
    workers = min(lanes, len(tasks))
    threads = max(1, min(4, cpu_budget() // workers))

    def execute(index, options):
        if cancel is not None and cancel.stopped.is_set():
            return
        notify(index, "running", "Đang chuẩn bị…")
        try:
            result = render_montage(**options, threads=threads,
                                    progress=lambda text: notify(index, "running", text), cancel=cancel)
        except ExportStopped:
            notify(index, "stopped", "Đã dừng · có thể chạy lại")
        except Exception as error:
            notify(index, "error", str(error))
        else:
            notify(index, "done", f"100% · Đã xuất {result['seconds']:.2f} giây")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(execute, index, options) for index, options in tasks]
        for future in futures:
            future.result()
