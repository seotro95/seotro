"""Mẫu sóng dựng lại theo thứ tự 19 clip tham chiếu."""
from dataclasses import dataclass
from pathlib import Path
import math


@dataclass(frozen=True)
class WaveStyle:
    colors: tuple[str, ...]
    profile: str
    decoration: str = ""
    height: float = .14


STYLE_DATA = {
    "01 · Vòng cam tím": WaveStyle(("8F48D8", "FFD16B", "8F48D8"), "side", "arcs", .23),
    "02 · Đường đôi hồng": WaveStyle(("FF337A", "FFD3E5", "FF337A"), "double", "ring"),
    "03 · Ánh lam hai mép": WaveStyle(("37E7FF", "74BCFF", "37E7FF"), "edges", "ring", .24),
    "04 · Tia đỏ": WaveStyle(("F52652", "FF7478", "F52652"), "thin"),
    "05 · Đĩa neon đa sắc": WaveStyle(("FF4B78", "63ECFF", "D37DFF", "FF4B78"), "side", "disc"),
    "06 · Dải đỏ uốn": WaveStyle(("FF386F", "FF8D9C", "FB224B"), "left", "", .20),
    "07 · Thanh lam hai bánh": WaveStyle(("D298FF", "30F1ED", "D298FF"), "bars", "wheels", .20),
    "08 · Tai nghe đổi màu": WaveStyle(("C9FF51", "FFE4F9", "6BA7FF"), "double", "headset", .23),
    "09 · Vòng hồng mảnh": WaveStyle(("B14D6D", "FFDAEB", "B14D6D"), "thin", "ring", .11),
    "10 · Dải cầu vồng": WaveStyle(("FC56CE", "FF8791", "F8DA44", "4CFF91"), "ribbon"),
    "11 · Nhịp kim cương băng": WaveStyle(("2D5B83", "DEF9FF", "2D5B83"), "diamond", "disc", .19),
    "12 · Đĩa trắng ánh lam": WaveStyle(("1677AB", "E3FCFF", "1677AB"), "diamond", "ring", .20),
    "13 · Cột cầu vồng": WaveStyle(("34DDFF", "73FF39", "FF623E", "F7FD52", "34DDFF"), "bars", "", .20),
    "14 · Kim cương xanh đối xứng": WaveStyle(("317AC9", "D5FCFF", "317AC9"), "diamond", "disc", .24),
    "15 · Tia ngọc": WaveStyle(("22A58D", "E0FFF5", "22A58D"), "thin", "", .11),
    "16 · Tia tím đĩa trắng": WaveStyle(("5D52FC", "F3F0FF", "5D52FC"), "side", "ring", .16),
    "17 · Cột trắng giữa đĩa": WaveStyle(("ABB5C7", "FFFFFF", "ABB5C7"), "bars", "disc", .16),
    "18 · Cụm thoi trắng": WaveStyle(("948DEB", "FFFFFF", "948DEB"), "diamond", "ring", .19),
    "19 · Dải xanh mở đuôi": WaveStyle(("2CC375", "B2FFE0", "50F99A"), "right", "", .17),
}

# Native clips are optional so the source checkout can run without the media bundle.
SOURCE_WAVE_DIR = Path(__file__).resolve().parent / "waves"
ORIGINAL_WAVES = {
    f"{index:02} · Gốc · {title.split(' · ', 1)[1]}": path
    for index, title in enumerate(STYLE_DATA, 1)
    if (path := SOURCE_WAVE_DIR / f"{index:02}.mkv").is_file()
}

HD_NAMES = ("Lụa băng", "Hoàng hôn", "Quỹ đạo tím", "Ngọc lam", "Lửa vàng",
            "Vòng đôi hồng", "Mưa sao", "Dải ngân hà", "Phản chiếu", "Nhịp san hô",
            "Hào quang", "Cầu vồng")
ORIGINAL_WAVES.update({
    f"{i:02} · HD · {name}": path
    for i, name in enumerate(HD_NAMES, 20)
    if (path := SOURCE_WAVE_DIR / f"{i:02}.mkv").is_file()
})

WAVE_WIDTH, WAVE_HEIGHT = 384, 64


def pixel_color(stops, x):
    point = x * (len(stops) - 1)
    index = min(int(point), len(stops) - 2)
    weight = point - index
    return tuple(round(a + (b - a) * weight) for a, b in zip(stops[index], stops[index + 1]))


def wave_envelope(profile, x):
    if profile == "thin":
        return .16
    if profile == "left":
        return .22 + .78 * (1 - x) ** 2
    if profile == "right":
        return .22 + .78 * x ** 3
    if profile == "edges":
        return .28 + .72 * abs(2 * x - 1) ** 3
    if profile == "diamond":
        return max(.12, 1 - 6 * min(abs(x - .22), abs(x - .78)))
    if profile in ("side", "ribbon"):
        return max(.25, 1 - 3.2 * min(abs(x - .27), abs(x - .73)))
    return 1


def ornament_alpha(decoration, x, y):
    ax = abs(x)
    radius = math.hypot(x, y)
    if decoration == "arcs":
        return 240 if 20 < math.hypot(ax - 18, y) < 23 and abs(y) < 17 and 27 < ax < 43 else 0
    if decoration == "wheels":
        radius = math.hypot(ax - 112, y)
        return 235 if 8 < radius < 11 or radius < 2 else 0
    if decoration == "headset":
        return 235 if (17 < radius < 20 and y < 3) or (15 < ax < 21 and 0 < y < 11) else 0
    if decoration == "ring":
        return 245 if 11 < radius < 14 or 5 < radius < 7 or radius < 2 else 0
    if decoration == "disc":
        return 248 if 10 < radius < 13 or 4 < radius < 6 or radius < 2 else 0
    return 0


def write_texture(path, style, override):
    """Create a compact gradient and a mask for the layout of each design."""
    stops = [bytes.fromhex(color) for color in style.colors]
    if override:
        stops = [bytes.fromhex(override[1:])] * 2
    gradient, mask, accents = bytearray(), bytearray(), bytearray()
    columns = [
        (pixel_color(stops, x / (WAVE_WIDTH - 1)), wave_envelope(style.profile, x / WAVE_WIDTH))
        for x in range(WAVE_WIDTH)
    ]
    for y in range(WAVE_HEIGHT):
        dy = y - WAVE_HEIGHT // 2
        for x, (color, envelope) in enumerate(columns):
            dx = x - WAVE_WIDTH // 2
            gradient.extend(color)
            strength = min(1.0, max(0.0, 4 + (envelope * 29 - abs(dy)) * .6))
            if style.profile == "bars" and x % 7 >= 4:
                strength = 0
            if style.decoration in ("ring", "disc", "headset") and abs(dx) < 18:
                strength = 0
            mask.append(round(255 * strength))
            if style.decoration:
                accents.extend((*color, ornament_alpha(style.decoration, dx, dy)))
    size = f"{WAVE_WIDTH} {WAVE_HEIGHT}\n255\n".encode()
    (path / "wave-color.ppm").write_bytes(b"P6\n" + size + gradient)
    (path / "wave-layout.pgm").write_bytes(b"P5\n" + size + mask)
    if style.decoration:
        header = f"P7\nWIDTH {WAVE_WIDTH}\nHEIGHT {WAVE_HEIGHT}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n"
        (path / "wave-decoration.pam").write_bytes(header.encode() + accents)


def live_wave(style, fps):
    """Shape the new soundtrack and apply the selected reference's colors and layout."""
    size = f"{WAVE_WIDTH}x{WAVE_HEIGHT}"
    image_loop = f"loop=loop=-1:size=1,setpts=N/({fps}*TB)"
    gain = .55 if style.profile == "thin" else 1.25
    contour = (",geq=lum='max(0,lum(X,Y)-min(lum(X,Y-1),lum(X,Y+1)))',format=gray"
               if style.profile in ("left", "right", "ribbon") else "")
    graph = [
        f"[musicviz]aformat=channel_layouts=mono,lowpass=f=185:p=2,highpass=f=28:p=2,"
        f"volume={gain},apad=pad_dur=0.12,showwaves=s={size}:mode=cline:r={fps}:"
        "scale=sqrt:draw=full:colors=white,format=rgba,alphaextract[reactive]",
        f"movie=wave-layout.pgm,{image_loop},format=gray[layout]",
        f"[reactive][layout]blend=all_mode=multiply:shortest=1{contour}[mask]",
        f"movie=wave-color.ppm,{image_loop},format=rgba[colors]",
        "[colors][mask]alphamerge=shortest=1" + ("[shaped]" if style.decoration or style.profile == "double" else "[wave]"),
    ]
    picture = "[shaped]"
    if style.profile == "double":
        label = "[with_echo]" if style.decoration else "[wave]"
        graph += [
            f"{picture}split[main][echo]",
            "[echo]colorchannelmixer=aa=.45[faint]",
            f"[main][faint]overlay=y=5:format=auto:shortest=1{label}",
        ]
        picture = "[with_echo]"
    if style.decoration:
        graph += [
            f"movie=wave-decoration.pam,{image_loop},format=rgba[decoration]",
            f"{picture}[decoration]overlay=format=auto:shortest=1[wave]",
        ]
    return graph


def crop_wave_filter(crop, fps):
    x, y, width, height = crop
    return (f"crop=iw*{width / 100}:ih*{height / 100}:iw*{x / 100}:ih*{y / 100},fps={fps},"
            "scale=640:144:force_original_aspect_ratio=decrease,format=rgba,"
            "colorkey=0x000000:0.10:0.18,pad=640:144:(ow-iw)/2:(oh-ih)/2:color=black@0")


def tint_wave(color):
    red, green, blue = bytes.fromhex(color[1:])
    return f",lutrgb=r={red}:g={green}:b={blue}"
