"""Ghép video đã bỏ âm gốc, nhạc, sóng âm và chữ."""
import argparse
import os
from concurrent.futures import ThreadPoolExecutor
import fastmux
import struct
import hashlib
import time
from contextlib import nullcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import shutil
import sys
import subprocess
import tempfile

from dance_edit import FFMPEG, FPS, HIDDEN_PROCESS, media_process, probe, process_result, run
from wave_styles import (ORIGINAL_WAVES, STYLE_DATA, crop_wave_filter, live_wave,
                         tint_wave, write_texture)


RESOLUTIONS = {"720p": (1280, 720), "1080p": (1920, 1080),
               "2K": (2560, 1440), "4K": (3840, 2160)}
WAVES = {**(dict.fromkeys(ORIGINAL_WAVES, None) if ORIGINAL_WAVES else STYLE_DATA), "Tắt": None}
DEFAULT_WAVE_MODE = next(iter(WAVES))
LOGO_POSITIONS = {"Trên phải": ("W-w-W/34", "H/28"), "Trên trái": ("W/34", "H/28"),
                  "Dưới phải": ("W-w-W/34", "H-h-H/9"),
                  "Dưới trái": ("W/34", "H-h-H/9")}

FONTS = {"Đậm": ("DejaVu Sans:bold", "arialbd.ttf"),
         "Thanh lịch": ("DejaVu Serif", "georgia.ttf"),
         "Đơn cách": ("DejaVu Sans Mono", "consola.ttf")}
RATE = 48000
TEXT_SIZES = {"title": 5.5, "channel": 3.4}
TEXT_LOG_IDS = {"title": 760, "channel": 761}
NO_TRANSITION = "Cắt thẳng"
TRANSITIONS = {
    NO_TRANSITION: None,
    "Hòa tan": "fade",
    "Qua nền đen": "fadeblack",
    "Qua nền trắng": "fadewhite",
    "Quét sang trái": "wipeleft",
    "Quét sang phải": "wiperight",
    "Quét lên trên": "wipeup",
    "Trượt sang trái": "slideleft",
    "Mở vòng tròn": "circleopen",
    "Tỏa theo vòng": "radial",
    "Vỡ điểm ảnh": "pixelize",
}



def command(args, **kwargs):
    result = process_result(FFMPEG + ["-y"] + args, stderr=subprocess.PIPE, **kwargs)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", errors="replace").strip()
                         or "FFmpeg không xử lý được tệp.")
    return result.stderr


def encode_progress(args, cwd, duration, resolution, progress, cancel=None):
    prefix = f"Đang xuất MP4 {resolution}"
    progress(f"{prefix} · 0%")
    last = 0
    with tempfile.TemporaryFile() as errors, media_process(
        FFMPEG + ["-y", "-nostats", "-progress", "pipe:1", *args],
        cwd=cwd, stderr=errors, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        errors="replace", cancel=cancel,
    ) as process:
        for line in process.stdout:
            key, _, value = line.strip().partition("=")
            if key in ("out_time_us", "out_time_ms") and value.isdigit():
                percentage = min(99, int(int(value) / (duration * 10000)))
                if percentage > last:
                    progress(f"{prefix} · {percentage}%")
                    last = percentage
        status = process.wait()
        errors.seek(0)
        log = errors.read()
    if status:
        raise ValueError(log.decode("utf-8", errors="replace").strip()
                         or "FFmpeg không xử lý được tệp.")
    return log


def stream(info, path, kind):
    streams = info["streams"]
    selected = next((s for s in streams if s["codec_type"] == kind
                     and not s.get("disposition", {}).get("attached_pic")), None)
    if selected is None:
        raise ValueError(f"Tệp không có luồng {'hình' if kind == 'video' else 'âm thanh'}: {path.name}")
    return selected


def hex_color(value):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError("Màu phải có dạng #RRGGBB.")
    return "0x" + value[1:]


def font_path(style):
    family, windows_file = FONTS[style]
    windows = Path("C:/Windows/Fonts") / windows_file
    if windows.is_file():
        return windows
    if shutil.which("fc-match"):
        result = subprocess.run(["fc-match", "-f", "%{file}", family],
                                capture_output=True, text=True, **HIDDEN_PROCESS)
        match = Path(result.stdout)
        if match.is_file():
            return match
    raise ValueError("Không tìm thấy phông chữ mẫu. Hãy chọn tệp phông .ttf hoặc .otf.")


def copy_playlist(tracks, root, progress, cancel):
    """Remux compatible, local AAC-LC tracks without a PCM round trip."""
    if not tracks or not all(t.suffix.lower() == ".m4a" for t in tracks):
        return None
    lines, total, config = [], 0., None
    try:
        for path in tracks:
            data = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_data_hash",
                                   "sha256", "-of", "json", str(path)], cancel=cancel))
            streams = data["streams"]
            a = streams[0]
            if (a.get("codec_name") != "aac" or a.get("profile") != "LC" or a.get("channels") not in (1, 2)
                    or not a.get("extradata_hash") or float(a.get("start_time", 0)) != 0
                    or any(not s["disposition"].get("attached_pic") for s in streams[1:])):
                return None
            # AAC-LC AudioSpecificConfig may explicitly signal that SBR is absent.
            # Its standard two-byte equivalent has exactly the same decoding parameters.
            signature = a["extradata_hash"]
            frequency = {"44100": 4, "48000": 3}.get(a["sample_rate"])
            if frequency:
                asc = ((2 << 11) | (frequency << 7) | (a["channels"] << 3)).to_bytes(2, "big")
                if signature in {"SHA256:" + hashlib.sha256(asc + tail).hexdigest()
                                 for tail in (b"", bytes.fromhex("56e500"))}:
                    signature = asc.hex()
            fmt = a["sample_rate"], a["time_base"], a["channels"], signature
            if config and fmt != config:
                return None
            config = fmt
            duration = float(a["duration"])
            name = path.as_posix()
            if not math.isfinite(duration) or duration <= 0 or "\n" in name or "\r" in name:
                return None
            escaped = name.replace("'", "'\\''")
            lines.append(f"file '{escaped}'\nduration {duration:.9f}\n")
            total += duration
        (root / "music.txt").write_text("".join(lines), encoding="utf-8")
        command(["-copyts", "-f", "concat", "-safe", "0", "-protocol_whitelist", "file", "-i", "music.txt",
                 "-map", "0:a:0", "-c:a", "copy", "tracks.m4a"],
                cwd=root, cancel=cancel)
        out = root / "tracks.m4a"
        actual = float(stream(probe(out, cancel=cancel), out, "audio")["duration"])
        if abs(total - actual) <= .03:
            progress("Đã ghép trực tiếp nhạc AAC · giữ nguyên dữ liệu âm thanh.")
            return actual
    except (KeyError, IndexError, TypeError, ValueError):
        pass
    return None


def prepare_aac(tracks, root, progress, cancel):
    """Normalize stream order, preserve compatible AAC and encode other songs concurrently."""
    if not tracks:
        return None, 0
    def inspect(path):
        info = stream(probe(path, cancel=cancel), path, "audio")
        if (info.get("codec_name") == "aac" and info.get("profile") == "LC"
                and info.get("channels") in (1, 2) and info.get("sample_rate") in ("44100", "48000")):
            return info["sample_rate"], info["channels"]
        return None
    try:
        with tempfile.TemporaryDirectory(dir=root) as folder, ThreadPoolExecutor(
                max_workers=min(4, os.cpu_count() or 2)) as pool:
            configs = list(pool.map(inspect, tracks))
            rate = "44100" if configs.count(("44100", 2)) > configs.count(("48000", 2)) else "48000"
            target = configs[0] if configs[0] and configs.count(configs[0]) == len(tracks) else (rate, 2)
            changed = len(tracks) - configs.count(target)
            progress(f"Chuẩn bị nhạc song song · giữ AAC {len(tracks)-changed}/{len(tracks)} bài")
            def convert(i):
                if cancel:
                    cancel.check()
                out = Path(folder) / f"{i}.m4a"
                options = (["-c:a", "copy"] if configs[i] == target else
                           ["-ac", "2", "-ar", rate, "-c:a", "aac", "-b:a", "320k"])
                command(["-threads", "1", "-i", str(tracks[i]), "-map", "0:a:0",
                         "-map_metadata", "-1", *options, str(out)], cancel=cancel)
                return out
            files = []
            for file in pool.map(convert, range(len(tracks))):
                files.append(file)
                progress(f"Đã chuẩn bị {len(files)}/{len(tracks)} bài")
            duration = copy_playlist(files, root, lambda _: None, cancel)
            if duration:
                return duration, changed
    except (ValueError, KeyError, TypeError):
        pass
    progress("Cấu hình nhạc khác nhau · dùng chế độ tương thích")
    return None, 0


def join_music(tracks, target, progress, limit=None, cancel=None):
    with target.open("wb") as pcm:
        for i, track in enumerate(tracks, 1):
            progress(f"Đang nối bài hát {i}/{len(tracks)}…")
            index = stream(probe(track, cancel=cancel), track, "audio")["index"]
            before = pcm.tell()
            cap = []
            if limit is not None:
                remaining = limit - before / (4 * RATE)
                if remaining <= 0:
                    break
                cap = ["-t", str(remaining)]
            command(["-i", str(track), "-map", f"0:{index}", "-ac", "2", "-ar", str(RATE),
                     *cap, "-f", "s16le", "pipe:1"], stdout=pcm, cancel=cancel)
            if pcm.tell() == before:
                raise ValueError(f"Bài hát không có mẫu âm thanh: {track.name}")
    return target.stat().st_size / (4 * RATE)


def transition_filters(effect, normalize, fps, index, frames, incoming, outgoing, next_index):
    # The final fps filter advertises a constant rate after resetting the timestamps.
    timing = f"settb=1/{fps},setpts=N,fps={fps}"
    main = (f"[0:{index}]{normalize},trim=start_frame={incoming}:end_frame={frames},"
            f"{timing}")
    if not outgoing:
        return f"{main}[sequence]"
    return (
        f"{main}[left];"
        f"[1:{next_index}]{normalize},trim=end_frame={outgoing + 1},"
        f"{timing}[right];"
        f"[left][right]xfade=transition={effect}:duration={outgoing/fps:.9f}:"
        f"offset={(frames-incoming-outgoing)/fps:.9f},format=yuv420p[sequence]"
    )

def segment_audio(index, source, start, end):
    if source is None:
        chain = f"anullsrc=r={RATE}:cl=stereo"
    else:
        chain = (f"[{index}:{source}]aresample={RATE}:async=1:first_pts=0,"
                 f"aformat=channel_layouts=stereo,apad=whole_len={end}")
    return f"{chain},atrim=start_sample={start}:end_sample={end},asetpts=N/SR/TB"


def reverse_segments(root, segments, width, height, fps, threads, original_audio, progress, cancel):
    # FFmpeg buffers the entire reversed interval. Bound each interval by its decoded size.
    chunk_frames = max(1, 160 * 1024**2 // (width * height * 2))
    backwards = []
    for index in range(len(segments) - 1, -1, -1):
        name, frames = segments[index]
        end = frames - int(index == len(segments) - 1)
        first = int(index == 0)
        progress(f"Đang dựng chiều ngược cho video {index + 1}/{len(segments)}…")
        while end > first:
            start = max(first, end - chunk_frames)
            count = end - start
            duration = f"{count / fps:.9f}"
            args = ["-ss", f"{max(0, start - .5) / fps:.9f}", "-threads", str(threads),
                    "-i", str(root / name)]
            if original_audio:
                args += ["-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=stereo",
                         "-map", "0:v:0", "-map", "1:a:0", "-c:a", "pcm_s16le"]
            else:
                args += ["-map", "0:v:0", "-an"]
            target = f"reverse-{len(backwards):05d}{Path(name).suffix}"
            command([*args, "-vf", f"trim=end_frame={count},reverse,settb=1/{fps},setpts=N",
                     "-t", duration, "-r", str(fps), "-c:v", "libx264", "-preset", "ultrafast",
                     "-crf", "17", "-threads", str(threads), "-pix_fmt", "yuv420p",
                     str(root / target)], cancel=cancel)
            backwards.append((target, count))
            end = start
    return backwards


def prepare_videos(videos, root, width, height, length, fps, threads, progress, fast,
                   cancel=None, transition=None, original_audio=False, trim_start=1, trim_end=0,
                   repeat_video=None, ping_pong=False, direct_cycle=None):
    normalize = (f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=decrease:"
                 f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p")
    inputs = []
    audio_streams = []
    for video in videos:
        info = probe(video, cancel=cancel)
        selected = stream(info, video, "video")
        seconds = selected.get("duration")
        precise = seconds not in (None, "N/A")
        if not precise:
            seconds = info["format"].get("duration", 0)
        frames = math.floor((float(seconds) - trim_start - trim_end) * fps + .0001)
        if frames < 1:
            raise ValueError(f"Video phải còn ít nhất một khung hình sau khi cắt: {video.name}")
        inputs.append((video, selected["index"], frames, precise))
        if original_audio:
            audio_streams.append(next((item["index"] for item in info["streams"]
                                       if item["codec_type"] == "audio"), None))
    source_frames = sum(frames for _, _, frames, _ in inputs)
    budget = source_frames if length is None else math.floor(length * fps)
    if budget < len(videos):
        raise ValueError("Thời lượng quá ngắn để hiển thị tất cả video.")
    if ping_pong and length is not None:
        budget = max(len(videos), (budget + 2) // 2)
    # Reserve a frame for each clip, then split any remaining time proportionally.
    target_extra = max(0, min(budget, source_frames) - len(inputs))
    source_extra = max(1, source_frames - len(inputs))
    consumed = 0
    planned = []
    for video, index, available, precise in inputs:
        previous = consumed * target_extra // source_extra
        consumed += available - 1
        frames = 1 + consumed * target_extra // source_extra - previous
        planned.append((video, index, frames, precise and frames < available))

    overlaps = [0] * len(planned)
    if transition:
        for i, (_, _, frames, _) in enumerate(planned[:-1]):
            following = planned[i + 1][2]
            overlaps[i] = min(round(fps / 2), (frames - 1) // 2, (following - 1) // 2)
        # Spend spare source frames on the overlaps before the sequence needs to repeat.
        extra = sum(overlaps)
        for i, (video, index, frames, precise) in enumerate(planned):
            available = inputs[i][2]
            additional = min(extra, available - frames)
            planned[i] = (video, index, frames + additional, precise)
            extra -= additional

    seek = ["-ss", str(trim_start)] if trim_start else []
    # For a reusable loop all sources can go straight to the final filters.
    direct = (direct_cycle and all(item[3] for item in inputs) and source_frames < budget
              and direct_cycle(source_frames / fps) == source_frames / fps)
    if (not ping_pong and not original_audio and not any(overlaps) and fast and len(planned) <= 4
            and (direct or all(precise for _, _, _, precise in planned))):
        progress("Đang cắt và ghép trực tiếp, bỏ bước mã hóa trung gian…")
        arguments, filters, streams = [], [], []
        decode_threads = max(1, threads // len(planned))
        for i, (video, index, frames, _) in enumerate(planned):
            arguments += [*seek, "-threads", str(decode_threads), "-i", str(video)]
            label = f"[input_clip_{i}]"
            filters.append(f"[{i}:{index}]{normalize},trim=end_frame={frames},setpts=PTS-STARTPTS{label}")
            streams.append(label)
        if len(streams) > 1:
            filters.append("".join(streams) + f"concat=n={len(streams)}:v=1:a=0[sequence]")
        sequence = "[sequence]" if len(streams) > 1 else streams[0]
        if direct:
            filters.append(sequence + "null[direct_cycle]")
            sequence = "[direct_cycle]"
        return arguments, filters, sequence, len(planned), sum(item[2] for item in planned) / fps

    segments = []
    prepared_frames = 0
    for i, (video, index, frames, _) in enumerate(planned, 1):
        incoming = overlaps[i - 2] if i > 1 else 0
        outgoing = overlaps[i - 1]
        progress(f"Đang {'tạo chuyển cảnh cho' if outgoing else 'chuẩn bị'} video {i}/{len(videos)}…")
        segment = root / f"clip-{i:04d}.{'mkv' if original_audio else 'mp4'}"
        args = [*seek, "-threads", str(threads), "-i", str(video)]
        if outgoing or incoming or original_audio:
            next_index = None
            if outgoing:
                next_video, next_index, _, _ = planned[i]
                args += [*seek, "-threads", "1", "-i", str(next_video)]
            graph = transition_filters(transition, normalize, fps, index, frames,
                                       incoming, outgoing, next_index)
            if original_audio:
                samples = RATE // fps
                left = segment_audio(0, audio_streams[i - 1], incoming*samples, frames*samples)
                if outgoing:
                    right = segment_audio(1, audio_streams[i], 0, outgoing*samples)
                    graph += (f";{left}[a1];{right}[a2];[a1][a2]acrossfade=ns={outgoing*samples}[original]")
                else:
                    graph += f";{left}[original]"
            args += ["-filter_complex_threads", str(min(2, threads)),
                     "-filter_complex", graph, "-map", "[sequence]"]
        else:
            args += ["-map", f"0:{index}", "-filter_threads", str(min(2, threads)), "-vf", normalize]
        audio_args = (["-map", "[original]", "-c:a", "pcm_s16le", "-t", f"{(frames-incoming)/fps:.9f}"]
                      if original_audio else ["-an", "-frames:v", str(frames - incoming)])
        command([*args, *audio_args,
                 "-c:v", "libx264", "-threads", str(threads), "-preset", "ultrafast", "-crf", "17",
                 "-pix_fmt", "yuv420p", str(segment)], cancel=cancel)
        info = probe(segment, cancel=cancel)
        clip_duration = float(info["format"].get("duration") or 0)
        if not clip_duration:
            raise ValueError(f"Video không có khung hình sau khi cắt: {video.name}")
        frames_reported = stream(info, segment, "video").get("nb_frames")
        actual_frames = int(frames_reported) if str(frames_reported).isdigit() else frames - incoming
        segments.append((segment.name, actual_frames))
        prepared_frames += actual_frames
    if ping_pong and prepared_frames > 2:
        backwards = reverse_segments(root, segments, width, height, fps, threads, original_audio,
                                     progress, cancel)
        segments.extend(backwards)
        prepared_frames += sum(frames for _, frames in backwards)
    playlist = "".join(f"file '{name}'\n" for name, _ in segments)
    if repeat_video is not None and length is not None and prepared_frames < budget:
        repeat_dir = root / "repeat"
        repeat_dir.mkdir()
        _, _, _, _, repeat_length = prepare_videos(
            [repeat_video], repeat_dir, width, height, None, fps, threads, progress, fast,
            cancel, None, original_audio, trim_start, trim_end)
        segment = next(repeat_dir.glob("clip-0001.*")).name
        remaining = budget - prepared_frames
        copies = math.ceil(remaining / round(repeat_length * fps))
        playlist += f"file 'repeat/{segment}'\n" * copies
    (root / "video-list.txt").write_text(playlist, encoding="utf-8")
    sequence_length = prepared_frames / fps
    return (["-stream_loop", "-1", "-f", "concat", "-safe", "1", "-threads", str(threads),
             "-i", "video-list.txt"], [], "[0:v]", 1, sequence_length)


def save_wave_sample(source, destination, *, start=2, length=8, crop=(22, 56, 58, 23)):
    if (len(crop) != 4 or not all(math.isfinite(v) for v in (*crop, start, length))
            or not 0 <= start or not 0 < length <= 30):
        raise ValueError("Chọn đoạn mẫu từ 0 đến 30 giây, với mốc bắt đầu không âm.")
    x, y, width, height = crop
    if min(x, y) < 0 or min(width, height) <= 0 or x + width > 100 or y + height > 100:
        raise ValueError("Vùng cắt phải nằm trong khung hình (0–100%).")
    source, destination = source.resolve(), destination.resolve()
    if source == destination:
        raise ValueError("Chọn tệp mẫu khác tệp nguồn.")
    index = stream(probe(source), source, "video")["index"]
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        sample = Path(temp) / "sample.mov"
        command(["-ss", str(start), "-i", str(source), "-map", f"0:{index}", "-an",
                 "-filter_threads", "2", "-vf", crop_wave_filter(crop, FPS), "-t", str(length),
                 "-c:v", "qtrle", "-pix_fmt", "argb", str(sample)])
        stream(probe(sample), sample, "video")
        sample.replace(destination)


def encoder_options(fast, width, height, fps, progress, cancel=None):
    if not fast:
        return ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19"]
    if sys.platform == "win32" or Path("/dev/dri").exists() or Path("/dev/nvidia0").exists():
        candidates = {
            "h264_nvenc": ["-preset", "p1", "-rc", "constqp", "-qp", "24"],
            "h264_qsv": ["-preset", "veryfast", "-global_quality", "24"],
            "h264_amf": ["-quality", "speed", "-qp_i", "24", "-qp_p", "24"],
        }
        for encoder, options in candidates.items():
            flags = ["-c:v", encoder, *options]
            try:
                command(["-f", "lavfi", "-i", f"color=s={width}x{height}:r={fps}",
                         "-pix_fmt", "yuv420p", "-frames:v", "1", *flags, "-f", "null", "-"],
                        timeout=10, cancel=cancel)
            except (ValueError, subprocess.TimeoutExpired):
                continue
            progress(f"Mã hóa nhanh bằng GPU · {encoder}")
            return flags
    progress("Mã hóa nhanh bằng CPU · x264 ultrafast")
    return ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "24"]


def text_position(position, default):
    if position is None:
        return default
    x, y = position
    return (f"clip(w*{x/100:.6f}-tw/2,0,max(w-tw,0))",
            f"clip(h*{y/100:.6f}-th/2,0,max(h-th,0))")


def moving_text(period, start=None, alternate=None):
    x, y = text_position(start, ("(w-tw)/2", "h*0.76-th/2"))
    if not period:
        return x, y
    travel = min(.7, period / 3)
    fraction = f"clip(mod(t,{period:.6f})/{travel:.6f},0,1)"
    smooth = f"({fraction})*({fraction})*(3-2*({fraction}))"
    position = (f"if(lt(t,{period:.6f}),0,"
                f"if(mod(floor(t/{period:.6f}),2),{smooth},1-({smooth})))")
    alternate_x, alternate_y = text_position(alternate, ("w*0.045", "h*0.055"))
    return (f"({x})+(({alternate_x})-({x}))*({position})",
            f"({y})+(({alternate_y})-({y}))*({position})")


def preview_text_metrics(kind, x, y):
    # drawtext evaluates y once per frame, with actual dimensions from the chosen font.
    base = TEXT_LOG_IDS[kind] * 10000
    fields = (f"clip({x},0,w)", f"clip({y},0,h)", "min(tw,w)", "min(th,h)")
    return f"({y})" + "".join(f"+0*print({base}+{offset}+({field}),32)"
                             for offset, field in zip((0, 1000, 2000, 3000), fields))


def read_text_metrics(log):
    fields = {key: [[], [], [], []] for key in TEXT_LOG_IDS}
    keys = {value: key for key, value in TEXT_LOG_IDS.items()}
    for match in re.finditer(rb"(?m)(?:^|\]\s+)(76[01][0-9]{4}(?:\.[0-9]+)?)\s*$", log):
        value = float(match[1])
        table, payload = divmod(value, 10000)
        column, coord = divmod(payload, 1000)
        if table in keys and column < 4:
            fields[keys[table]][int(column)].append(round(coord))
    return {name: list(zip(*columns)) for name, columns in fields.items() if all(columns)}


def verify_mp4(path, threads=4, cancel=None):
    info = probe(path, cancel=cancel)
    video = stream(info, path, "video")
    audio = stream(info, path, "audio")
    if (video.get("codec_tag_string"), video.get("pix_fmt"),
        audio.get("codec_name"), audio.get("profile")) != ("avc1", "yuv420p", "aac", "LC"):
        raise ValueError("MP4 xuất ra không đúng định dạng phát H.264 / AAC-LC.")
    command(["-xerror", "-threads", str(threads), "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
             "-t", "0.25", "-f", "null", "-"], cancel=cancel)


def wave_rectangle(width, height, height_ratio, native_size, width_percent, height_percent,
                   center_x=None, center_y=None):
    max_width = width * .92
    max_height = height * height_ratio
    default_width, default_height = max_width, max_height
    if native_size:
        source_width, source_height = native_size
        fit = min(max_width / source_width, max_height / source_height)
        default_width, default_height = source_width * fit, source_height * fit
    wave_width = max(2, round((width * width_percent / 100 if width_percent else default_width) / 2) * 2)
    wave_height = max(2, round((height * height_percent / 100 if height_percent else default_height) / 2) * 2)
    bottom = (height * 27 / 28 if native_size else
              min(height, height * .936 + default_height / 2))
    left = (width - wave_width) / 2 if center_x is None else width * center_x / 100 - wave_width / 2
    top = bottom - wave_height if center_y is None else height * center_y / 100 - wave_height / 2
    return round(left), round(top), wave_width, wave_height


def overlay_wave(filters, picture, layer, bounds, width, height, sharp=False):
    x, y, wave_width, wave_height = bounds
    left, top = max(0, x), max(0, y)
    right, bottom = min(width, x + wave_width), min(height, y + wave_height)
    if wave_width > 2 * width or wave_height > 2 * height:
        # Only allocate the visible part when the edit rectangle is much larger than the video.
        sx, ex = (left - x) / wave_width, (right - x) / wave_width
        sy, ey = (top - y) / wave_height, (bottom - y) / wave_height
        crop_x, crop_y = f"min(iw-1,floor(iw*{sx}))", f"min(ih-1,floor(ih*{sy}))"
        filters.append(
            f"{layer}format=rgba,crop=w='max(1,ceil(iw*{ex})-{crop_x})':"
            f"h='max(1,ceil(ih*{ey})-{crop_y})':x='{crop_x}':y='{crop_y}':exact=1[wave_crop]"
        )
        layer = "[wave_crop]"
        x, y = left, top
        wave_width, wave_height = right - left, bottom - top
    scaling = "lanczos" if sharp else "fast_bilinear"
    filters += [f"{layer}scale={wave_width}:{wave_height}:flags={scaling}[w]",
                f"{picture}[w]overlay={x}:{y}[with_wave]"]
    return "[with_wave]"

def wave_key_filters(source, color, similarity, blend, sharpen=False):
    alpha = "alphaextract,lut=y='255*pow(val/255,0.55)'" if sharpen else "alphaextract"
    return [
        f"{source}split=3[wave_color_pixels][wave_alpha][wave_key]",
        "[wave_alpha]alphaextract[old_alpha]",
        f"[wave_key]colorkey={hex_color(color)}:{similarity}:{blend},{alpha}[new_alpha]",
        "[old_alpha][new_alpha]blend=all_mode=multiply:shortest=1[combined_alpha]",
        "[wave_color_pixels][combined_alpha]alphamerge[wave_keyed]",
    ]

def save_keyed_wave(source, destination, color=None, similarity=.10, blend=.05, *, tint=None, sharpen=False):
    source, destination = source.resolve(), destination.resolve()
    if source == destination:
        raise ValueError("Chọn tên khác cho sóng trong suốt.")
    index = stream(probe(source), source, "video")["index"]
    filters = [f"[0:{index}]format=rgba[wave_rgba]"]
    layer = "[wave_rgba]"
    if color is not None:
        filters.extend(wave_key_filters(layer, color, similarity, blend, sharpen))
        layer = "[wave_keyed]"
    if tint is not None:
        hex_color(tint)
        filters.append(f"{layer}{tint_wave(tint).removeprefix(',')}[wave_tinted]")
        layer = "[wave_tinted]"
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        sample = Path(temporary) / "wave.mov"
        command(["-i", str(source), "-filter_complex_threads", "2", "-filter_complex", ";".join(filters),
                 "-map", layer, "-an", "-c:v", "qtrle", "-pix_fmt", "argb", str(sample)])
        stream(probe(sample), sample, "video")
        sample.replace(destination)

def has_loop_key(path, cancel=None):
    # The concat demuxer seeks to a keyframe. An earlier keyframe could
    # replay part of the intro on every repetition.
    data = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                "-read_intervals", "%+1.5", "-show_packets",
                "-show_entries", "packet=pts_time,flags", "-of", "json", str(path)],
               cancel=cancel)
    return any(pkt.get("pts_time") == "1.000000" and "K" in pkt.get("flags", "")
               for pkt in json.loads(data).get("packets", []))


def title_segments(span, period, length):
    """Offsets in a reel containing two title poses and one-second moves."""
    step = math.gcd(span, period)
    slots = span // step
    end = math.ceil(length)
    t = 0
    while t < end:
        phase, local = divmod(t, period)
        offset = t % span
        pose = phase % 2
        if phase and not local:
            start = 2 * span + (1 - pose) * slots + offset // step
            size = 1
        else:
            start = pose * span + offset
            size = min(period - local, span - offset, end - t)
        yield start, size
        t += size


def title_reel(graph, span, period, fps, title_xy, wave):
    # The same two poses recur. Only keep the first second at phases
    # where a title move can start. Each move lasts at most 0.7 seconds.
    step = math.gcd(span, period)
    slots = span // step
    script = graph[-1]
    if wave and not (wave == "hd" and (span * 2) % 9 == 0):
        script = script.replace("[wave]", f",trim=end_frame={span*fps},loop=loop=3:size={span*fps}:start=0,"
                                f"settb=1/{fps},setpts=N[wave]", 1)
    start = script.index("drawtext=fontfile=font.ttf:textfile=title.txt")
    select = (f"select='lt(n,{2*span*fps})+lt(mod(n,{step*fps}),{fps})',"
              f"settb=1/{fps},setpts=N,")
    clock = (f"if(lt(t,{span}),0,if(lt(t,{2*span}),{period+1},"
             f"if(lt(t,{2*span+slots}),{period},{2*period})+mod(t,1)))")
    before, after = script[:start], script[start:]
    for axis, expression in zip("xy", title_xy):
        value = re.sub(r"\bt\b", clock, expression)
        after = after.replace(f"{axis}='{expression}'", f"{axis}='{value}'", 1)
    # Discard unused transition frames on both inputs before the costly
    # overlay and resize. Keep the MOV branch on its own original clock.
    if wave and "[wave]scale=" in before and "[base][w]overlay=" in before:
        before = before.replace("[wave]scale=", "[wave]" + select + "scale=", 1)
        before = before.replace("[base][w]overlay=", "[base]" + select + "null[kept];[kept][w]overlay=", 1)
        select = ""
    return [*graph[:-1], before + select + after], 2 * (span + slots)


# One immutable entry shared by the queue. Never retain soundtrack data.
_last_reel = None


def reel_signature(root, inputs, graph, fps, resolution, portrait, cycle, cancel):
    # Only the tail trim varies with the length of a replacement playlist.
    script = re.sub(r"trim=end_frame=\d+,setpts=N/\(", "trim=end_frame=END,setpts=N/(", graph[-1], count=1)
    # Preserve input order and trim offsets in the key.
    digest = hashlib.sha256(repr((script, fps, resolution, portrait, cycle, inputs)).encode())
    paths = [p for p in root.iterdir() if p.name not in ("music.txt", "music.pcm", "tracks.m4a")]
    paths += [Path(inputs[i+1]) for i, flag in enumerate(inputs)
              if flag == "-i" and Path(inputs[i+1]).is_absolute()]
    for path in sorted(paths):
        if not path.is_file():
            continue
        digest.update(repr((path.name, path.stat().st_size)).encode())
        with path.open("rb") as f:
            for block in iter(lambda: f.read(1024*1024), b""):
                if cancel:
                    cancel.check()
                digest.update(block)
    return digest.digest()


def export_repeated_picture(inputs, graph, picture, cycle, length, fps, root, resolution,
                            threads, audio_format, progress, cancel, sidecar=None, portrait=False, moving=False, reel=None, music_input=None):
    progress("Đang dựng một vòng hình để dùng lại…")
    # The first second starts at rest. Later pairs of title moves must include
    # the animated return at t=2*period. Only repeat [1, cycle+1).
    if reel:
        span, period, title_xy, wave = reel
        graph, cycle = title_reel(graph, span, period, fps, title_xy, wave)
        progress(f"Xuất nhanh · mã hóa {cycle} giây cho cả danh sách, giữ chữ đổi mỗi {period} giây")
    prefix = int(moving and not reel)
    frame_count = round((cycle + prefix) * fps)
    key = ["-force_key_frames", "1"] if moving else []
    if reel:
        key = ["-force_key_frames", "expr:gte(t,n_forced)"]
    wave_frames = span * fps if reel else frame_count
    cycle_graph = [*graph[:-1], f"{graph[-1]};{picture}settb=1/{fps},setpts=N[cycle]"]
    # Keep the alpha layer lossless. Both outputs must end on the same frame.
    wave_args = (["-map", sidecar[1], "-frames:v", str(wave_frames), "-r", str(fps),
                  "-c:v", "qtrle", *([] if reel else key), "-pix_fmt", "argb", "cycle-wave.mov"] if sidecar else [])
    global _last_reel
    signature = None
    if (reel or "[direct_cycle]" in graph[-1]) and not sidecar:
        signature = reel_signature(root, inputs, cycle_graph, fps, resolution, portrait, cycle, cancel)
    cached = _last_reel
    hit = signature and cached and cached[0] == signature
    if hit:
        progress("Đã dùng lại hình từ lần xuất trước · không cần mã hóa lại")
        (root / "cycle.mp4").write_bytes(cached[1])
    else:
        size = RESOLUTIONS[resolution]
        encoder = encoder_options(True, *(size[::-1] if portrait else size), fps, lambda _: None, cancel)
        cpu = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"] if length >= cycle * 4
               else ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "24"])
        # A driver can pass the short encoder probe but fail on a real filter graph.
        # Retry only the short cycle, not the entire playlist.
        for flags in ([cpu] if encoder[1] == "libx264" else [encoder, cpu]):
            progress("Dựng vòng hình · " + (flags[1] if flags[1] != "libx264" else "CPU x264 " + flags[3]))
            try:
                encode_progress(inputs + cycle_graph + [
                    "-map", "[cycle]", "-an", "-frames:v", str(frame_count), "-r", str(fps),
                    *flags, *key, "-bf", "0", "-threads", str(threads), "-pix_fmt", "yuv420p", "cycle.mp4",
                    *wave_args,
                ], root, cycle, resolution, lambda msg: progress("Vòng hình · " + msg), cancel)
                if reel:
                    rows = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_packets",
                                "-show_entries", "packet=pts_time,flags", "-of", "json", str(root / "cycle.mp4")],
                               cancel=cancel)
                    keys = {float(pkt["pts_time"]) for pkt in json.loads(rows)["packets"] if "K" in pkt["flags"]}
                    if any(start not in keys for start, _ in title_segments(span, period, length)):
                        raise ValueError("Thiếu khung khóa đổi chữ.")
                elif moving and not has_loop_key(root / "cycle.mp4", cancel):
                    raise ValueError("Thiếu khung khóa tại điểm lặp.")
                break
            except ValueError:
                if flags is cpu:
                    progress("Không dựng được vòng hình. Đang chuyển sang xuất đầy đủ…")
                    return False
                progress("GPU không hoàn tất vòng hình. Thử lại vòng này bằng CPU…")
    if sidecar:
        wave = stream(probe(root / "cycle-wave.mov", cancel=cancel), root / "cycle-wave.mov", "video")
        if wave.get("nb_frames") != str(wave_frames) or (moving and not reel and not has_loop_key(root / "cycle-wave.mov", cancel)):
            return False
    video = stream(probe(root / "cycle.mp4", cancel=cancel), root / "cycle.mp4", "video")
    try:
        duration = int(video["duration_ts"]) * Fraction(video["time_base"])
        if duration != Fraction(frame_count, fps) or int(video["nb_frames"]) != frame_count:
            return False
    except (KeyError, TypeError, ValueError):
        return False
    if signature and not hit and (root / "cycle.mp4").stat().st_size <= 128 * 1024**2:
        _last_reel = (signature, (root / "cycle.mp4").read_bytes())
    progress("Ghép các đoạn đã mã hóa đến hết nhạc…" if reel else f"Dùng lại {cycle:g} giây hình · ghép đến hết nhạc…")
    if not sidecar and music_input == ["-i", "tracks.m4a"] and (reel or not moving):
        if reel:
            spans = ((start*fps, size*fps) for start, size in title_segments(span, period, length))
        else:
            spans = ((0, frame_count) for _ in range(math.ceil(length/cycle)+1))
        try:
            fastmux.assemble(root, fps, length, spans, progress, cancel)
            verify_mp4(root / "result.mp4", threads, cancel)
            progress("Đã ghi trực tiếp · MP4")
            return True
        except (ValueError, KeyError, IndexError, struct.error, OverflowError, MemoryError):
            progress("Chuyển sang ghép bằng FFmpeg để tương thích định dạng.")
    def repeat_input(name):
        if reel and name == "cycle.mp4":
            lines = [f"file '{name}'\ninpoint {start}\noutpoint {start+size}\nduration {size}\n"
                     for start, size in title_segments(span, period, length)]
            (root / "titles.txt").write_text("".join(lines), encoding="ascii")
            return ["-f", "concat", "-safe", "1", "-i", "titles.txt"]
        if not moving or reel:
            return ["-stream_loop", "-1", "-i", name]
        listing = name + ".txt"
        count = max(0, math.ceil((length - prefix) / cycle) - 1)
        (root / listing).write_text(f"file '{name}'\n" +
                                    f"file '{name}'\ninpoint 1\n" * count, encoding="ascii")
        return ["-f", "concat", "-safe", "1", "-i", listing]

    wave_input = repeat_input("cycle-wave.mov") if sidecar else []
    wave_copy = (["-map", "2:v:0", "-c:v", "copy", "-t", f"{length:.9f}", "waves.mov"]
                 if sidecar else [])
    encode_progress([
        *repeat_input("cycle.mp4"),
        *music_input, *wave_input,
        "-map", "0:v:0", "-map", "1:a:0", "-t", f"{length:.9f}",
        "-c:v", "copy", *audio_format,
        # Reserve space for the index instead of rewriting the whole MP4.
        "-moov_size", str(65536 + math.ceil(length) * 2048), "-f", "mp4", "result.mp4", *wave_copy,
    ], root, length, resolution, progress, cancel)
    return True

def repeated_picture_duration(sequence_length, length, fps, wave_visible, original_wave_info):
    frames = round(sequence_length * fps)
    if wave_visible:
        if original_wave_info is None:
            return None
        try:
            wave_frames = Fraction(original_wave_info["format"]["duration"]) * fps
        except (KeyError, TypeError, ValueError):
            return None
        if wave_frames <= 0 or wave_frames.denominator > 2:
            return None
        frames = math.lcm(frames, wave_frames.numerator)
    seconds = frames / fps
    return seconds if seconds and seconds <= 600 and length >= 2 * seconds else None


def render_montage(videos, tracks, output, *, resolution="1080p", portrait=False,
                   wave=DEFAULT_WAVE_MODE, wave_color="#26CEFF", custom_wave=None, save_wave=True,
                   text="", text_color="#FFC24A", style="Đậm", font=None, move_minutes=1,
                   channel_label="", channel_color=None, fast=True, fps=FPS, tint_custom=False,
                   logo=None, logo_position="Trên phải", logo_size=12, preview_seconds=None, threads=4,
                   wave_width_percent=0, wave_height_percent=0, wave_center_x=None, wave_center_y=None,
                   title_position=None, channel_position=None, title_size=5.5, channel_size=3.4,
                   title_alternate_position=None, preview_text_phase=None, progress=lambda _: None,
                   cancel=None, transition=NO_TRANSITION, original_audio=False,
                   wave_key=False, wave_key_color="#000000", wave_key_similarity=.10,
                   wave_key_blend=.05, wave_sharpen=True, preview_raw=False,
                   trim_start=1, trim_end=0, repeat_video=None, ping_pong=False, loop_wave=False, title_loop=False):
    started = time.monotonic()
    stamps = {}
    notify = progress
    def progress(message):
        if message.startswith(("Đang chuẩn bị video", "Đang cắt và ghép", "Đang tạo chuyển cảnh")):
            stamps.setdefault("video", time.monotonic())
        elif message.startswith(("Ghép các đoạn đã", "Dùng lại ")):
            stamps.setdefault("mux", time.monotonic())
        elif message.startswith("Đã ghi trực tiếp"):
            stamps["native"] = True
        elif message.startswith(("Dựng vòng hình ·", "Đã dùng lại hình", "Mã hóa nhanh")):
            stamps["encoder"] = message.split(" · ")[-1] if not message.startswith("Đã dùng") else "Dùng lại hình"
        notify(message)
    if cancel is not None:
        cancel.check()
    if transition not in TRANSITIONS:
        raise ValueError("Chọn hiệu ứng chuyển cảnh trong danh sách.")
    if trim_start not in (0, 1, 2) or trim_end not in (0, 1, 2):
        raise ValueError("Chọn 0, 1 hoặc 2 giây để cắt đầu và cuối video.")
    threads = max(1, int(threads))
    if not all(math.isfinite(size) and size >= 0 for size in (wave_width_percent, wave_height_percent)):
        raise ValueError("Chiều ngang và chiều cao sóng phải là số không âm.")
    if any(value is not None and not math.isfinite(value) for value in (wave_center_x, wave_center_y)):
        raise ValueError("Vị trí tâm sóng phải là số hữu hạn.")
    if any(not 1 <= size <= 25 for size in (title_size, channel_size)):
        raise ValueError("Cỡ chữ phải từ 1% đến 25% cạnh ngắn.")
    if any(position is not None and
           (len(position) != 2 or not all(0 <= value <= 100 for value in position))
           for position in (title_position, title_alternate_position, channel_position)):
        raise ValueError("Tâm khung chữ phải nằm trong khung hình.")
    if fps not in (15, FPS):
        raise ValueError("Chọn tốc độ khung hình 15 hoặc 24 fps.")
    if not math.isfinite(move_minutes) or not 0 <= move_minutes <= 600:
        raise ValueError("Số phút đổi vị trí chữ phải từ 0 đến 600.")
    if not videos or (not tracks and preview_seconds is None and not original_audio):
        raise ValueError("Hãy thêm video và bài hát, hoặc bật âm thanh video gốc.")
    if wave_key and custom_wave:
        hex_color(wave_key_color)
        if not .01 <= wave_key_similarity <= 1 or not 0 <= wave_key_blend <= 1:
            raise ValueError("Ngưỡng tách nền từ 1–100%, độ mềm viền từ 0–100%.")
    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            raise ValueError(f"Cần cài {executable} và thêm vào PATH.")
    videos = [path.resolve() for path in videos]
    if ping_pong:
        repeat_video = None
    if repeat_video is not None:
        repeat_video = repeat_video.resolve()
        if repeat_video not in videos:
            raise ValueError("Video cần lặp phải có trong danh sách.")
        if len(videos) == 1:
            repeat_video = None
    tracks = [path.resolve() for path in tracks]
    style_preset = WAVES[wave]
    original = ORIGINAL_WAVES.get(wave) if not custom_wave else None
    if original:
        custom_wave = original
    elif custom_wave:
        custom_wave = custom_wave.resolve()
    if logo:
        logo = logo.resolve()
        if not logo.is_file() or logo_position not in LOGO_POSITIONS or not 3 <= logo_size <= 40:
            raise ValueError("Kiểm tra tệp logo, vị trí và kích thước từ 3% đến 40%.")
    output = output.resolve()
    if preview_raw and not preview_seconds:
        raise ValueError("Khung hình RGB chỉ dùng cho bản xem thử.")
    if output.suffix.lower() != (".rgb" if preview_raw else ".mp4") or not output.parent.is_dir():
        raise ValueError("Chọn thư mục có sẵn và tên tệp .mp4.")
    wave_file = output.with_name(output.stem + "-song-nhac.mov")
    sources = {path.resolve() for path in [*videos, *tracks, custom_wave, font, logo] if path}
    wave_enabled = bool(custom_wave or WAVES[wave])
    if output in sources or (wave_enabled and save_wave and wave_file in sources):
        raise ValueError("Tệp xuất không được trùng với tệp nguồn.")
    width, height = (640, 360) if preview_seconds else RESOLUTIONS[resolution]
    if portrait:
        width, height = height, width
    wave_bounds = None
    wave_visible = False
    wave_info = None
    wave_export = wave_enabled and save_wave and not preview_raw
    if wave_enabled:
        wave_info = probe(custom_wave, cancel=cancel) if custom_wave else None
        selected = stream(wave_info, custom_wave, "video") if wave_info else None
        native_size = (selected["width"], selected["height"]) if original else None
        height_ratio = .27 if original else .17 if custom_wave else style_preset.height
        wave_bounds = wave_rectangle(width, height, height_ratio, native_size,
                                     wave_width_percent, wave_height_percent,
                                     wave_center_x, wave_center_y)
        x, y, wave_width, wave_height = wave_bounds
        wave_visible = x < width and y < height and x + wave_width > 0 and y + wave_height > 0
    wave_input = bool(custom_wave and (wave_visible or wave_export))
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dance-") as temp:
        root = Path(temp)
        music = root / "music.pcm"
        direct = (copy_playlist(tracks, root, progress, cancel)
                  if not preview_seconds and not original_audio
                  and (custom_wave or not wave_enabled) else None)
        changed = 0
        if (not direct and fast and not original_audio and not preview_seconds
                and (custom_wave or not wave_enabled)):
            direct, changed = prepare_aac(tracks, root, progress, cancel)
        music_input = (["-i", "tracks.m4a"] if direct else
                       ["-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "music.pcm"])
        length = direct or (join_music(tracks, music, progress, preview_seconds, cancel) if tracks else preview_seconds)
        if not tracks and not original_audio:
            command(["-f", "lavfi", "-i", f"anullsrc=r={RATE}:cl=stereo",
                     "-t", str(length), "-f", "s16le", str(music)], cancel=cancel)
        if length is not None and length < 1 / fps:
            raise ValueError("Tổng thời lượng nhạc quá ngắn để xuất video.")
        effect = TRANSITIONS[transition] or ("fade" if ping_pong else None)
        moving = bool(text.strip() and move_minutes and length and length > move_minutes * 60)

        def cycle_for(seconds):
            if (not fast or preview_seconds or original_audio or repeat_video
                    or (wave_export and not custom_wave)):
                return None
            if moving:
                if (wave_visible and not custom_wave) or ping_pong or effect:
                    return None
                pair = move_minutes * 120
                if pair < 2 or not math.isclose(pair, round(pair), abs_tol=1e-8):
                    return None
                if custom_wave and not original:
                    if not title_loop:
                        return None
                    bounded = math.ceil(seconds / pair) * round(pair)
                    return bounded if bounded <= min(600, (length - 1) / 2) else None
                # Prefer a seamless common period. The optional bounded mode
                # restarts the montage only after every source has been shown.
                frames = math.lcm(round(seconds * fps), round(pair) * fps)
                if original and not loop_wave:
                    frames = math.lcm(frames, 9 * fps)
                duration = frames / fps
                if duration <= min(600, length / 3):
                    return duration
                if title_loop:
                    duration = math.ceil(seconds / pair) * round(pair)
                    if duration <= min(600, (length - 1) / 2):
                        return duration
                return None
            match_wave = (wave_visible or wave_export) and not (loop_wave and custom_wave)
            return repeated_picture_duration(seconds, length, fps, match_wave,
                                             wave_info if original else None)

        def prepare(direct=None):
            return prepare_videos(videos, root, width, height, length, fps, threads, progress,
                                  fast, cancel, effect, original_audio, trim_start, trim_end,
                                  repeat_video, ping_pong, direct_cycle=direct)

        inputs, filters, sequence, next_input, sequence_length = prepare(None if moving else cycle_for)
        source_args = len(inputs)
        source_filters = len(filters)
        if not tracks and original_audio:
            length = min(length, sequence_length) if length is not None else sequence_length
        audio = "0:a:0" if original_audio else f"{next_input}:a:0"
        if tracks or not original_audio:
            inputs += music_input
            if original_audio:
                filters.append(f"[{next_input}:a:0][0:a:0]amix=inputs=2:duration=first:"
                               "weights='1 0.65':normalize=1[mixed]")
                audio = "[mixed]"
            next_input += 1
        filters.append(f"{sequence}trim=end_frame={math.floor(length * fps)},setpts=N/({fps}*TB)[base]")
        picture = "[base]"
        if wave_visible or wave_export:
            progress("Đang ghép lớp sóng nhạc…")
            if wave_input:
                index = selected["index"]
                inputs += ["-stream_loop", "-1", "-threads", str(threads), "-i", str(custom_wave)]
                tint = ""
                if tint_custom:
                    hex_color(wave_color)
                    tint = tint_wave(wave_color)
                if original:
                    shape = "null"
                else:
                    shape = ("scale=640:144:force_original_aspect_ratio=decrease:flags=lanczos,"
                             "pad=640:144:(ow-iw)/2:(oh-ih)/2:color=black@0")
                source = f"[{next_input}:{index}]"
                next_input += 1
                if wave_key and not original:
                    filters.append(f"{source}fps={fps},format=rgba[wave_rgba]")
                    filters.extend(wave_key_filters("[wave_rgba]", wave_key_color,
                                                   wave_key_similarity, wave_key_blend, wave_sharpen))
                    source = "[wave_keyed]"
                else:
                    shape = f"fps={fps},format=rgba,{shape}"
                if wave_sharpen:
                    # Work on the transparent layer before compositing, never on the footage.
                    if not tint_custom:
                        tint += ",lutrgb=r='clip((val-10)*1.12,0,255)':g='clip((val-10)*1.12,0,255)':b='clip((val-10)*1.12,0,255)'"
                    if original or wave_key or selected.get("pix_fmt", "").startswith(("rgba", "bgra", "yuva", "argb")):
                        tint += ",lutrgb=a='clip(val*1.18,0,255)'"
                filters.append(f"{source}{shape}{tint}[wave]")
            else:
                if tint_custom:
                    hex_color(wave_color)
                write_texture(root, style_preset, wave_color if tint_custom else None)
                filters.append(f"[{audio}]asplit[musicviz][soundtrack]")
                audio = "[soundtrack]"
                filters += live_wave(style_preset, fps)
            layer = "[wave]"
            if wave_visible and wave_export:
                filters.append("[wave]split[visible][saved]")
                layer = "[visible]"
            if wave_visible:
                picture = overlay_wave(filters, picture, layer, wave_bounds, width, height, sharp=wave_input)
        if logo:
            logo_index = next_input
            inputs += ["-i", str(logo)]
            box = max(2, round(min(width, height) * logo_size / 200) * 2)
            x, y = LOGO_POSITIONS[logo_position]
            if logo_position == "Trên phải" and channel_label.strip():
                y = "H/10"
            filters += [
                f"[{logo_index}:v]format=rgba,scale={box}:{box}:force_original_aspect_ratio=decrease[logo]",
                f"{picture}[logo]overlay=x={x}:y={y}[with_logo]",
            ]
            picture = "[with_logo]"
        titles = {}
        if text.strip():
            if preview_seconds and preview_text_phase == "alternate":
                title_xy = text_position(title_alternate_position, ("w*0.045", "h*0.055"))
            else:
                period = 0 if preview_seconds and preview_text_phase == "start" else move_minutes * 60
                title_xy = moving_text(period, title_position, title_alternate_position)
            titles["title"] = (text, text_color, title_size, title_xy)
        if channel_label.strip():
            titles["channel"] = (channel_label, channel_color or text_color, channel_size,
                                 text_position(channel_position, ("w-tw-w/34", "h/32")))
        if titles:
            shutil.copyfile(font or font_path(style), root / "font.ttf")
            for kind, (content, color, size, (x, y)) in titles.items():
                (root / f"{kind}.txt").write_text(content, encoding="utf-8")
                if preview_seconds:
                    y = preview_text_metrics(kind, x, y)
                label = f"[with_{kind}]"
                fontsize = max(1, round(min(width, height) * size / 100))
                border = max(1, height // 300)
                if kind == "channel":
                    border = max(border, round(fontsize * .15), 2)
                filters.append(
                    f"{picture}drawtext=fontfile=font.ttf:textfile={kind}.txt:expansion=none:"
                    f"fontcolor={hex_color(color)}:fontsize={fontsize}:"
                    f"borderw={border}:bordercolor=0x1E215C:x='{x}':y='{y}'{label}"
                )
                picture = label
        graph = ["-filter_complex_threads", str(min(2, threads)), "-filter_complex", ";".join(filters)]
        output_args = ["-map", picture, "-map", audio, "-t", f"{length:.9f}"]
        audio_format = ["-c:a", "copy"] if direct else ["-c:a", "aac", "-profile:a", "aac_low", "-b:a", "320k"]
        format_args = ["-threads", str(threads), "-pix_fmt", "yuv420p", "-tag:v", "avc1",
                       *audio_format, "-movflags", "+faststart", "-f", "mp4", "result.mp4"]
        sidecar = (["-map", "[saved]" if wave_visible else "[wave]", "-t", f"{length:.9f}", "-c:v", "qtrle",
                    "-pix_fmt", "argb", "waves.mov"] if wave_export else [])
        metadata = ["-loglevel", "repeat+info", "-nostats"] if preview_seconds and titles else []
        result = root / "result.mp4"
        log = b""
        cycle = cycle_for(sequence_length)
        reel = None
        if cycle and moving and title_loop and sequence_length.is_integer() and float(move_minutes*60).is_integer():
            span, interval = int(sequence_length), int(move_minutes*60)
            if (2 <= span <= 24 and interval >= span and length >= 5*span
                    and 2*(span + span//math.gcd(span, interval)) < cycle
                    and (not original or loop_wave)):
                reel = (span, interval, title_xy, "hd" if original and "· HD ·" in wave else wave_input)
        if cycle and moving and not reel:
            progress(f"Dựng {cycle:g} giây hình, sóng và chữ đổi vị trí rồi ghép lặp…")
        elif cycle and loop_wave and original:
            progress("Sóng mẫu sẽ bắt đầu lại theo mỗi vòng hình.")
        if preview_raw:
            if audio.startswith("["):
                filters.append(f"{audio}atrim=duration={length:.9f},anullsink")
                graph[-1] = ";".join(filters)
            result = root / "preview.rgb"
            log = encode_progress(metadata + inputs + graph +
                                  ["-map", picture, "-t", f"{length:.9f}", "-an",
                                   "-c:v", "rawvideo", "-threads", "1", "-pix_fmt", "rgb24",
                                   "-f", "rawvideo", result.name],
                                  root, length, resolution, progress, cancel)
        elif not (cycle and export_repeated_picture(inputs, graph, picture, cycle, length, fps, root,
                                                    resolution, threads, audio_format, progress, cancel, sidecar, portrait, moving, reel, music_input)):
            if sequence == "[direct_cycle]":
                # The source reported the wrong frame count or the first encoder
                # failed. Rebuild the input as an actual loop before full export.
                progress("Vòng hình không đủ khung hoặc bộ mã hóa lỗi. Đang ghép lại…")
                replacement, _, _, _, _ = prepare()
                # Keep numbered input slots for audio, logo and wave.
                inputs[:source_args] = replacement + ["-i", str(videos[0])] * (len(videos) - 1)
                graph[-1] = ";".join(filters[source_filters:]).replace("[direct_cycle]", "[0:v]")
            encoder = (["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"] if preview_seconds else
                       encoder_options(fast, width, height, fps, progress, cancel))
            try:
                log = encode_progress(metadata + inputs + graph + output_args + encoder + format_args + sidecar,
                                      root, length, resolution, progress, cancel)
            except ValueError:
                if encoder[1] == "libx264":
                    raise
                progress("GPU không hoàn tất xuất. Đang thử lại bằng CPU…")
                log = encode_progress(metadata + inputs + graph + output_args + ["-c:v", "libx264", "-preset",
                                      "ultrafast", "-crf", "24"] + format_args + sidecar,
                                      root, length, resolution, progress, cancel)
        progress("Đang kiểm tra khả năng phát MP4 · 99%")
        if not preview_seconds:
            verify_mp4(result, threads, cancel)
        with cancel.lock if cancel is not None else nullcontext():
            if cancel is not None:
                cancel.check()
            if wave_export:
                (root / "waves.mov").replace(wave_file)
            result.replace(output)
    progress("Đã xuất MP4 · 100%")
    end = time.monotonic()
    video_start = stamps.get("video", started)
    mux_start = stamps.get("mux", end)
    report = (f"Nhạc và đầu vào {video_start-started:.1f}s · Hình {mux_start-video_start:.1f}s · "
              f"Ghi MP4/kiểm tra {end-mux_start:.1f}s · {stamps.get('encoder', 'Xuất đầy đủ')}"
              if "mux" in stamps else "Dựng toàn bộ video · " + stamps.get("encoder", "Chế độ thường"))
    mode = "AAC gốc · không mã hóa lại" if direct else "AAC 320 kb/s · mã hóa lại"
    if changed:
        mode = f"AAC 320 kb/s · đổi {changed}/{len(tracks)} bài"
    if stamps.get("native"):
        mode += " · Ghi trực tiếp"
    return {"timing": report + " · " + mode, "seconds": length, "width": width, "height": height, "wave_bounds": wave_bounds,
            "wave_file": str(wave_file) if wave_export else None,
            "text_frames": read_text_metrics(log) if metadata else {},
            "text_sizes": {kind: item[2] for kind, item in titles.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="append", type=Path, required=True, dest="videos")
    parser.add_argument("--music", action="append", type=Path, default=[], dest="tracks")
    parser.add_argument("--original-audio", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resolution", choices=RESOLUTIONS, default="1080p")
    parser.add_argument("--transition", choices=TRANSITIONS, default=NO_TRANSITION)
    parser.add_argument("--trim-start", type=int, choices=(0, 1, 2), default=1)
    parser.add_argument("--trim-end", type=int, choices=(0, 1, 2), default=0)
    parser.add_argument("--repeat-video", type=Path)
    parser.add_argument("--ping-pong", action="store_true")
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--wave", choices=WAVES, default=DEFAULT_WAVE_MODE)
    parser.add_argument("--wave-color", default="#26CEFF")
    parser.add_argument("--custom-wave", type=Path)
    parser.add_argument("--tint-custom", action="store_true")
    parser.add_argument("--no-save-wave", action="store_false", dest="save_wave")
    parser.add_argument("--wave-width-percent", type=float, default=0)
    parser.add_argument("--wave-height-percent", type=float, default=0)
    parser.add_argument("--wave-center-x", type=float)
    parser.add_argument("--wave-center-y", type=float)
    parser.add_argument("--text", default="")
    parser.add_argument("--text-color", default="#FFC24A")
    parser.add_argument("--style", choices=FONTS, default="Đậm")
    parser.add_argument("--font", type=Path)
    parser.add_argument("--move-minutes", type=float, default=1)
    parser.add_argument("--channel-label", default="")
    parser.add_argument("--channel-color")
    parser.add_argument("--title-size", type=float, default=TEXT_SIZES["title"])
    parser.add_argument("--channel-size", type=float, default=TEXT_SIZES["channel"])
    parser.add_argument("--title-position", nargs=2, type=float)
    parser.add_argument("--title-alternate-position", nargs=2, type=float)
    parser.add_argument("--channel-position", nargs=2, type=float)
    parser.add_argument("--logo", type=Path)
    parser.add_argument("--logo-position", choices=LOGO_POSITIONS, default="Trên phải")
    parser.add_argument("--logo-size", type=float, default=12)
    parser.add_argument("--balanced", action="store_false", dest="fast")
    parser.add_argument("--fps", type=int, choices=(15, FPS), default=FPS)
    options = vars(parser.parse_args())
    try:
        print(json.dumps(render_montage(**options), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
