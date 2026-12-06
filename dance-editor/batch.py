"""Xuất nhiều dự án độc lập với giới hạn luồng theo CPU."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path

from montage import BUNDLED_WAVE, BUNDLED_WAVE_FILE, DEFAULT_WAVE_MODE, WAVES, render_montage

MAX_LANES = 5


def check_jobs(jobs):
    outputs = set()
    inputs = set()
    for job in jobs:
        output = job["output"].resolve()
        wave = job.get("wave", DEFAULT_WAVE_MODE)
        sample = job.get("custom_wave")
        if sample is None and wave == BUNDLED_WAVE and BUNDLED_WAVE_FILE.is_file():
            sample = BUNDLED_WAVE_FILE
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


def render_jobs(jobs, lanes, notify):
    """Run the snapshot; one job failure does not interrupt other jobs."""
    tasks = list(jobs)
    if not tasks or not 1 <= lanes <= MAX_LANES:
        raise ValueError("Hàng đợi phải có dự án và số luồng phải từ 1 đến 5.")
    check_jobs([options for _, options in tasks])
    workers = min(lanes, len(tasks))
    threads = max(1, min(4, cpu_budget() // workers))

    def execute(index, options):
        notify(index, "running", "Đang chuẩn bị…")
        return render_montage(**options, threads=threads,
                              progress=lambda text: notify(index, "running", text))

    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(execute, index, options): index for index, options in tasks}
        for future in as_completed(pending):
            index = pending[future]
            try:
                result = future.result()
            except Exception as error:
                notify(index, "error", str(error))
            else:
                notify(index, "done", f"Đã xuất {result['seconds']:.2f} giây")
