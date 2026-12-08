"""Dựng clip nhảy hai góc bằng FFmpeg."""
import argparse
from array import array
from contextlib import contextmanager
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from threading import Event, Lock


FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin"]
SIZES = {"16:9": (1920, 1080), "9:16": (1080, 1920)}
FPS = 24
HIDDEN_PROCESS = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


class ExportStopped(Exception):
    pass


class ExportCancellation:
    def __init__(self):
        self.stopped = Event()
        self.lock = Lock()
        self.processes = set()

    def check(self):
        if self.stopped.is_set():
            raise ExportStopped()

    def stop(self):
        with self.lock:
            self.stopped.set()
            for process in self.processes:
                process.kill()

    @contextmanager
    def track(self, process):
        with self.lock:
            if self.stopped.is_set():
                process.kill()
            self.processes.add(process)
        try:
            yield process
        finally:
            with self.lock:
                self.processes.remove(process)


@contextmanager
def media_process(command, *, cancel=None, **kwargs):
    if cancel is not None:
        cancel.check()
    with subprocess.Popen(command, **HIDDEN_PROCESS, **kwargs) as process:
        if cancel is None:
            yield process
        else:
            with cancel.track(process):
                yield process
            cancel.check()


def process_result(command, *, timeout=None, cancel=None, **kwargs):
    with media_process(command, cancel=cancel, **kwargs) as process:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            if cancel is not None:
                cancel.check()
            raise
        return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def run(command, *, timeout=None, cancel=None):
    result = process_result(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=timeout, cancel=cancel)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", errors="replace").strip()
                         or "Không đọc hoặc xử lý được tệp.")
    return result.stdout


def probe(path, *, timeout=None, cancel=None):
    if not path.is_file():
        raise ValueError(f"Không tìm thấy tệp {path}")
    output = run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                  "-of", "json", str(path)], timeout=timeout, cancel=cancel)
    return json.loads(output)


def duration(info):
    return float(info["format"].get("duration") or 0)


def beats(path, start, length, bpm, offset, loop):
    """Ước lượng nhịp từ các điểm tăng năng lượng dải trầm."""
    command = FFMPEG + (["-stream_loop", "-1"] if loop else [])
    pcm = run(command + ["-ss", str(start), "-i", str(path), "-t", str(length),
                         "-vn", "-af", "lowpass=f=160", "-ac", "1", "-ar", "4000",
                         "-f", "s16le", "-"])
    samples = array("h", pcm)
    if sys.byteorder != "little":
        samples.byteswap()
    levels = [math.sqrt(sum(x * x for x in samples[i:i + 40]) / 40)
              for i in range(0, len(samples) - 39, 40)]
    flux = [max(0, levels[i] - levels[i - 2]) for i in range(2, len(levels))]
    if bpm is None:
        if len(flux) < 350 or max(flux) < 80:
            raise ValueError("Âm thanh quá ngắn hoặc quá nhỏ để dò nhịp. Hãy nhập BPM.")
        mean = sum(flux) / len(flux)
        centered = [value - mean for value in flux]
        power = sum(value * value for value in centered)
        if not power:
            raise ValueError("Không tìm thấy nhịp. Hãy nhập BPM.")
        candidates = range(33, 101)
        scores = {lag: sum(a * b for a, b in zip(centered, centered[lag:])) / power
                  for lag in candidates}
        peak = max(scores.values())
        if peak < .12:
            raise ValueError("Không tìm thấy nhịp đều. Hãy nhập BPM.")
        lag = min(lag for lag in candidates if scores[lag] >= .90 * peak)
        bpm = 6000 / lag
    period = 60 / bpm
    if offset is None:
        bins = [0.0] * max(1, round(period * 100))
        for i, value in enumerate(flux):
            bins[round(((i + 2) / 100 % period) / period * len(bins)) % len(bins)] += value
        phase = max(range(len(bins)), key=lambda j: sum(bins[(j + k) % len(bins)]
                                                       for k in range(-2, 3)))
        offset = phase * period / len(bins)
    return bpm, offset % period


def render(source, output, music=None, *, start=0, length=None, cut=None,
           zoom=1.18, aspect="16:9", snap=False, bpm=None, offset=None, color=True):
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise ValueError(f"Cần cài {tool} và thêm vào PATH.")
    source, output = source.resolve(), output.resolve()
    music = music.resolve() if music else None
    if output.suffix.lower() != ".mp4" or output in (source, music):
        raise ValueError("Chọn tệp đầu ra MP4 khác với tệp đầu vào.")
    values = (start, length, cut, zoom, bpm, offset)
    if any(value is not None and not math.isfinite(value) for value in values):
        raise ValueError("Thông số phải là số hữu hạn.")
    if not 1 <= zoom <= 2 or start < 0 or (bpm is not None and not 60 <= bpm <= 180):
        raise ValueError("Zoom từ 1 đến 2, mốc bắt đầu từ 0 và BPM từ 60 đến 180.")
    info = probe(source)
    video = next((s for s in info["streams"] if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError("Tệp nguồn không có hình video.")
    available = float(video.get("duration") or duration(info)) - start
    length = available if length is None else length
    if not .25 <= length <= min(available + .001, 300):
        raise ValueError("Độ dài phải từ 0,25 đến 300 giây và nằm trong video nguồn.")
    if music:
        if not any(s["codec_type"] == "audio" for s in probe(music)["streams"]):
            raise ValueError("Tệp nhạc không có luồng âm thanh.")
    audio = music or (source if any(s["codec_type"] == "audio" for s in info["streams"]) else None)
    cut = length * (5.458333 / 10) if cut is None else cut
    frames = round(length * FPS)
    if not 0 < cut < length or not 0 < round(cut * FPS) < frames:
        raise ValueError("Điểm đổi góc phải nằm bên trong đoạn xuất.")
    detected = None
    if snap:
        if not audio:
            raise ValueError("Cần âm thanh để căn điểm cắt theo nhịp.")
        detected, phase = beats(audio, 0 if music else start, length, bpm, offset, bool(music))
        period = 60 / detected
        marks = (phase + i * period for i in range(math.ceil(length / period) + 1))
        candidates = [beat for beat in marks if 0 < round(beat * FPS) < frames]
        if not candidates:
            raise ValueError("Không có nhịp nằm trong đoạn xuất.")
        cut = min(candidates, key=lambda beat: abs(beat - cut))

    width, height = SIZES[aspect]
    frame = round(cut * FPS)
    # Zoompan tạo một khung đầu ra cho mỗi khung đã chuẩn hóa về 24 fps.
    filters = (f"fps={FPS},scale={width}:{height}:force_original_aspect_ratio=increase:"
               f"force_divisible_by=2,crop={width}:{height},setsar=1,"
               f"zoompan=z='if(gte(on,{frame}),{zoom:.4f},1)':"
               f"x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={width}x{height}:fps={FPS}")
    if color:
        filters += ",eq=saturation=1.10:contrast=1.025"
    command = FFMPEG + ["-y", "-ss", str(start), "-i", str(source)]
    if music:
        command += ["-stream_loop", "-1", "-i", str(music)]
    command += ["-map", f"0:{video['index']}", "-filter_threads", "2", "-vf", filters,
                "-t", str(frames / FPS), "-c:v", "libx264", "-preset", "fast",
                "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if audio:
        command += ["-map", "1:a:0" if music else "0:a:0",
                    "-af", "apad", "-c:a", "aac", "-b:a", "192k"]
    if not output.parent.is_dir():
        raise ValueError("Thư mục lưu không tồn tại.")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dance-") as temp:
        staged = Path(temp) / "export.mp4"
        run(command + [str(staged)])
        staged.replace(output)
    return {"cut_seconds": frame / FPS, "estimated_bpm": detected,
            "duration_seconds": frames / FPS, "width": width, "height": height}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--music", type=Path)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--length", type=float)
    parser.add_argument("--cut", type=float)
    parser.add_argument("--zoom", type=float, default=1.18)
    parser.add_argument("--aspect", choices=SIZES, default="16:9")
    parser.add_argument("--snap", action="store_true")
    parser.add_argument("--bpm", type=float)
    parser.add_argument("--offset", type=float)
    parser.add_argument("--no-color", action="store_false", dest="color")
    try:
        print(json.dumps(render(**vars(parser.parse_args())), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
