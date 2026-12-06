"""Lớp sóng trực tiếp và bộ mẫu tách từ clip nền đen."""
NEON = "Neon theo bass"
BARS = "Cột xanh theo bass"
WAVE_WIDTH, WAVE_HEIGHT = 320, 48


def write_gradient(path, color, bars):
    # The user's color blends into purple at the center and back on the other side.
    primary = tuple(bytes.fromhex(color[1:]))
    violet = (194, 82, 255)
    row = bytearray()
    for x in range(WAVE_WIDTH):
        mix = 0 if bars else 1 - abs(2 * x / (WAVE_WIDTH - 1) - 1)
        row.extend(round(start + (end - start) * mix) for start, end in zip(primary, violet))
    path.write_bytes(f"P6\n{WAVE_WIDTH} {WAVE_HEIGHT}\n255\n".encode() + row * WAVE_HEIGHT)


def live_wave(bass, bars, mode, color, fps):
    size = f"{WAVE_WIDTH}x{WAVE_HEIGHT}" if bass else "640x144"
    levels = "lowpass=f=175:p=2,highpass=f=30:p=2,volume=2," if bass else ""
    ink = "white" if bass else "0x" + color[1:]
    definition = (f"[musicviz]aformat=channel_layouts=mono,{levels}apad=pad_dur=0.12,"
                  f"showwaves=s={size}:mode={mode}:r={fps}:scale=sqrt:draw=full:colors={ink},"
                  "format=rgba")
    if not bass:
        return [definition + "[wave]"]
    mask = ",alphaextract"
    if bars:
        mask += ",geq=lum='if(lt(mod(X,6),3),lum(X,Y),0)',format=gray"
    return [
        definition + mask + "[mask]",
        f"movie=neon-gradient.ppm,loop=loop=-1:size=1,setpts=N/({fps}*TB),format=rgba[neonink]",
        "[neonink][mask]alphamerge=shortest=1[wave]",
    ]


def crop_wave_filter(crop, fps):
    x, y, width, height = crop
    return (f"crop=iw*{width / 100}:ih*{height / 100}:iw*{x / 100}:ih*{y / 100},fps={fps},"
            "scale=640:144:force_original_aspect_ratio=decrease,format=rgba,"
            "colorkey=0x000000:0.10:0.18,pad=640:144:(ow-iw)/2:(oh-ih)/2:color=black@0")


def tint_wave(color):
    red, green, blue = bytes.fromhex(color[1:])
    return f",lutrgb=r={red}:g={green}:b={blue}"
