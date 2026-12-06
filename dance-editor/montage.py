"""Ghép video đã bỏ âm gốc, nhạc, sóng âm và chữ."""
import argparse
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from dance_edit import FFMPEG, FPS, probe


RESOLUTIONS = {"720p": (1280, 720), "1080p": (1920, 1080),
               "2K": (2560, 1440), "4K": (3840, 2160)}
WAVES = {"Tắt": None, "Sóng nét": "cline", "Sóng điểm": "point",
         "Sóng cột": "p2p", "Sóng hai phía": "line"}
FONTS = {"Đậm": ("DejaVu Sans:bold", "arialbd.ttf"),
         "Thanh lịch": ("DejaVu Serif", "georgia.ttf"),
         "Đơn cách": ("DejaVu Sans Mono", "consola.ttf")}
RATE = 48000


def command(args, **kwargs):
    result = subprocess.run(FFMPEG + ["-y"] + args, stderr=subprocess.PIPE, **kwargs)
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", errors="replace").strip()
                         or "FFmpeg không xử lý được tệp.")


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
                                capture_output=True, text=True)
        match = Path(result.stdout)
        if match.is_file():
            return match
    raise ValueError("Không tìm thấy phông chữ mẫu. Hãy chọn tệp phông .ttf hoặc .otf.")


def join_music(tracks, target, progress):
    with target.open("wb") as pcm:
        for i, track in enumerate(tracks, 1):
            progress(f"Đang nối bài hát {i}/{len(tracks)}…")
            index = stream(probe(track), track, "audio")["index"]
            before = pcm.tell()
            command(["-i", str(track), "-map", f"0:{index}", "-ac", "2", "-ar", str(RATE),
                     "-f", "s16le", "pipe:1"], stdout=pcm)
            if pcm.tell() == before:
                raise ValueError(f"Bài hát không có mẫu âm thanh: {track.name}")
    return target.stat().st_size / (4 * RATE)


def prepare_videos(videos, root, width, height, length, progress):
    filters = (f"fps={FPS},scale={width}:{height}:force_original_aspect_ratio=decrease:"
               f"force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1")
    budget = math.floor(length * FPS)
    if budget < len(videos):
        raise ValueError("Nhạc quá ngắn để hiển thị tất cả video.")
    inputs = []
    for video in videos:
        info = probe(video)
        selected = stream(info, video, "video")
        seconds = selected.get("duration")
        if seconds in (None, "N/A"):
            seconds = info["format"].get("duration", 0)
        frames = math.floor((float(seconds) - 1) * FPS + .0001)
        if frames < 1:
            raise ValueError(f"Video phải còn ít nhất một khung hình sau khi cắt: {video.name}")
        inputs.append((video, selected["index"], frames))
    source_frames = sum(frames for _, _, frames in inputs)
    # Reserve a frame for each clip, then split any remaining time proportionally.
    target_extra = max(0, min(budget, source_frames) - len(inputs))
    source_extra = max(1, source_frames - len(inputs))
    names = []
    consumed = 0
    for i, (video, index, available) in enumerate(inputs, 1):
        previous = consumed * target_extra // source_extra
        consumed += available - 1
        frames = 1 + consumed * target_extra // source_extra - previous
        progress(f"Đang cắt giây đầu video {i}/{len(videos)}…")
        segment = root / f"clip-{i:04d}.mp4"
        command(["-ss", "1", "-i", str(video), "-map", f"0:{index}", "-an",
                 "-filter_threads", "2", "-vf", filters, "-frames:v", str(frames),
                 "-c:v", "libx264", "-threads", "4", "-preset", "ultrafast", "-crf", "17",
                 "-pix_fmt", "yuv420p", str(segment)])
        info = probe(segment)
        clip_duration = float(info["format"].get("duration") or 0)
        if not clip_duration:
            raise ValueError(f"Video phải dài hơn một giây: {video.name}")
        names.append(segment.name)
    (root / "video-list.txt").write_text("".join(f"file '{name}'\n" for name in names),
                                         encoding="utf-8")


def waveform(root, length, mode, color, custom):
    output = str(root / "waves.mov")
    if custom:
        index = stream(probe(custom), custom, "video")["index"]
        args = ["-stream_loop", "-1", "-i", str(custom), "-map", f"0:{index}", "-an",
                "-vf", f"fps={FPS},format=rgba,scale=640:144:force_original_aspect_ratio=decrease,"
                       "pad=640:144:(ow-iw)/2:(oh-ih)/2:color=black@0"]
    else:
        wave = (f"aformat=channel_layouts=mono,showwaves=s=640x144:mode={mode}:"
                f"r={FPS}:scale=sqrt:draw=full:colors={hex_color(color)},format=rgba")
        args = ["-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", str(root / "music.pcm"),
                "-filter_complex_threads", "2",
                "-filter_complex", f"[0:a]apad=pad_dur=0.1,{wave}[wave]", "-map", "[wave]"]
    command(args + ["-filter_threads", "2", "-t", str(length), "-c:v", "qtrle",
                    "-pix_fmt", "argb", output])


def verify_mp4(path):
    info = probe(path)
    video = stream(info, path, "video")
    audio = stream(info, path, "audio")
    if (video.get("codec_tag_string"), video.get("pix_fmt"),
        audio.get("codec_name"), audio.get("profile")) != ("avc1", "yuv420p", "aac", "LC"):
        raise ValueError("MP4 xuất ra không đúng định dạng phát H.264 / AAC-LC.")
    command(["-xerror", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
             "-t", "0.25", "-f", "null", "-"])


def render_montage(videos, tracks, output, *, resolution="1080p", portrait=False,
                   wave="Sóng nét", wave_color="#26E6CF", custom_wave=None, save_wave=True,
                   text="", text_color="#FFFFFF", style="Đậm", font=None, progress=lambda _: None):
    if not videos or not tracks:
        raise ValueError("Hãy thêm ít nhất một video và một bài hát.")
    for executable in ("ffmpeg", "ffprobe"):
        if not shutil.which(executable):
            raise ValueError(f"Cần cài {executable} và thêm vào PATH.")
    videos = [path.resolve() for path in videos]
    tracks = [path.resolve() for path in tracks]
    custom_wave = custom_wave.resolve() if custom_wave else None
    output = output.resolve()
    if output.suffix.lower() != ".mp4" or not output.parent.is_dir():
        raise ValueError("Chọn thư mục có sẵn và tên tệp .mp4.")
    wave_file = output.with_name(output.stem + "-song-nhac.mov")
    sources = {path.resolve() for path in [*videos, *tracks, custom_wave, font] if path}
    wave_enabled = bool(custom_wave or WAVES[wave])
    if output in sources or (wave_enabled and save_wave and wave_file in sources):
        raise ValueError("Tệp xuất không được trùng với tệp nguồn.")
    width, height = RESOLUTIONS[resolution]
    if portrait:
        width, height = height, width
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".dance-") as temp:
        root = Path(temp)
        music = root / "music.pcm"
        length = join_music(tracks, music, progress)
        if length < 1 / FPS:
            raise ValueError("Tổng thời lượng nhạc quá ngắn để xuất video.")
        prepare_videos(videos, root, width, height, length, progress)
        inputs = ["-stream_loop", "-1", "-f", "concat", "-safe", "1", "-i", "video-list.txt",
                  "-f", "s16le", "-ar", str(RATE), "-ac", "2", "-i", "music.pcm"]
        filters = [f"[0:v]trim=end_frame={math.floor(length * FPS)}[base]"]
        picture = "[base]"
        if wave_enabled:
            progress("Đang tạo lớp sóng nhạc…")
            waveform(root, length, WAVES[wave], wave_color, custom_wave)
            inputs += ["-i", "waves.mov"]
            wave_width = round(width * .68 / 2) * 2
            filters += [f"[2:v]scale={wave_width}:-2[w]",
                        f"{picture}[w]overlay=(W-w)/2:H-h-H/18[with_wave]"]
            picture = "[with_wave]"
        if text.strip():
            (root / "title.txt").write_text(text, encoding="utf-8")
            shutil.copyfile(font or font_path(style), root / "font.ttf")
            border = max(1, height // 540)
            filters.append(
                f"{picture}drawtext=fontfile=font.ttf:textfile=title.txt:expansion=none:"
                f"fontcolor={hex_color(text_color)}:fontsize={round(min(width, height) * .05)}:"
                f"borderw={border}:bordercolor=black@0.7:x=(w-tw)/2:y=h/18[with_text]"
            )
            picture = "[with_text]"
        progress(f"Đang xuất MP4 {resolution}…")
        graph = ["-filter_complex_threads", "2", "-filter_complex", ";".join(filters)]
        command(inputs + graph + ["-map", picture, "-map", "1:a:0", "-t", f"{length:.9f}",
                                   "-c:v", "libx264", "-threads", "4", "-preset", "veryfast",
                                   "-crf", "19", "-pix_fmt", "yuv420p", "-tag:v", "avc1",
                                   "-profile:v", "high" if resolution == "4K" else "main",
                                   "-c:a", "aac", "-profile:a", "aac_low", "-b:a", "192k",
                                   "-movflags", "+faststart", "-f", "mp4", "result.mp4"], cwd=root)
        progress("Đang kiểm tra khả năng phát MP4…")
        result = root / "result.mp4"
        verify_mp4(result)
        if wave_enabled and save_wave:
            (root / "waves.mov").replace(wave_file)
        result.replace(output)
    return {"seconds": length, "width": width, "height": height,
            "wave_file": str(wave_file) if wave_enabled and save_wave else None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", action="append", type=Path, required=True, dest="videos")
    parser.add_argument("--music", action="append", type=Path, required=True, dest="tracks")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resolution", choices=RESOLUTIONS, default="1080p")
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--wave", choices=WAVES, default="Sóng nét")
    parser.add_argument("--wave-color", default="#26E6CF")
    parser.add_argument("--custom-wave", type=Path)
    parser.add_argument("--no-save-wave", action="store_false", dest="save_wave")
    parser.add_argument("--text", default="")
    parser.add_argument("--text-color", default="#FFFFFF")
    parser.add_argument("--style", choices=FONTS, default="Đậm")
    parser.add_argument("--font", type=Path)
    options = vars(parser.parse_args())
    try:
        print(json.dumps(render_montage(**options), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
