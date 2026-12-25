"""Lưu mẫu bố cục và sao chép các tệp dùng riêng cho bố cục."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from uuid import uuid4

from montage import NO_TRANSITION

ASSET_KEYS = ("custom_wave", "font", "logo")
WAVE_KEY_DEFAULTS = {
    "wave_key": False, "wave_key_color": "#000000", "wave_key_similarity": .10, "wave_key_blend": .05,
    "wave_sharpen": True,
}
OPTIONAL_LAYOUT = {"title_loop": True, "loop_wave": False, "transition": NO_TRANSITION, "original_audio": False, "trim_start": 1, "trim_end": 0,
                   "ping_pong": False, **WAVE_KEY_DEFAULTS}
LAYOUT_KEYS = (
    "resolution", "portrait", "fps", "fast", "save_wave",
    "wave", "wave_color", "tint_custom", "wave_width_percent", "wave_height_percent",
    "wave_center_x", "wave_center_y", "text", "text_color", "style", "move_minutes",
    "title_position", "title_alternate_position", "title_size",
    "channel_label", "channel_color", "channel_position", "channel_size",
    "logo_position", "logo_size", *ASSET_KEYS,
)


def clean_name(name):
    name = name.strip()
    if not name or len(name) > 80 or any(not ch.isprintable() for ch in name):
        raise ValueError("Nhập tên mẫu từ 1 đến 80 ký tự.")
    return name


def preset_file(folder, name):
    key = sha256(clean_name(name).casefold().encode("utf-8")).hexdigest()
    return folder / f"{key}.json"


def preset_names(folder):
    names = []
    for path in folder.glob("*.json"):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            name = record["name"]
            if record["version"] == 1 and isinstance(name, str):
                names.append(name)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sorted(names, key=str.casefold)


def save_preset(folder, name, options, *, replace=False):
    name = clean_name(name)
    dest = preset_file(folder, name)
    if dest.exists() and not replace:
        raise FileExistsError(f"Mẫu đã tồn tại: {name}")
    assets = folder / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    data = {key: options[key] for key in LAYOUT_KEYS}
    data.update({key: options.get(key, default) for key, default in OPTIONAL_LAYOUT.items()})
    registered = []
    try:
        with TemporaryDirectory(dir=folder) as temporary:
            staging = Path(temporary)
            for key in ASSET_KEYS:
                if not data[key]:
                    continue
                source = Path(data[key]).resolve()
                if not source.is_file():
                    raise ValueError(f"Không tìm thấy tệp để lưu mẫu: {source.name}")
                if source.parent == assets.resolve():
                    data[key] = source.name
                    continue
                target = assets / f"{key}-{uuid4().hex}{source.suffix.lower()}"
                scratch = staging / target.name
                shutil.copyfile(source, scratch)
                scratch.replace(target)
                registered.append(target)
                data[key] = target.name
            record = staging / "preset.json"
            record.write_text(json.dumps({"version": 1, "name": name, "layout": data}, ensure_ascii=False,
                                         indent=2, allow_nan=False), encoding="utf-8")
            if dest.exists() and not replace:
                raise FileExistsError(f"Mẫu đã tồn tại: {name}")
            record.replace(dest)
    except (OSError, ValueError, TypeError):
        for path in registered:
            path.unlink(missing_ok=True)
        raise
    return name


def load_preset(folder, name):
    record = json.loads(preset_file(folder, name).read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("version") != 1:
        raise ValueError("Mẫu dùng định dạng chưa được hỗ trợ.")
    layout = record.get("layout")
    if not isinstance(layout, dict) or not all(key in layout for key in LAYOUT_KEYS):
        raise ValueError("Mẫu đã lưu bị thiếu thiết lập.")
    data = {key: layout[key] for key in LAYOUT_KEYS}
    data.update({key: layout.get(key, default) for key, default in OPTIONAL_LAYOUT.items()})
    assets = (folder / "assets").resolve()
    for key in ASSET_KEYS:
        if data[key] is not None:
            path = (assets / str(data[key])).resolve()
            if path.parent != assets or not path.is_file():
                raise ValueError(f"Không tìm thấy tệp đính kèm của mẫu: {key}")
            data[key] = path
    return data
