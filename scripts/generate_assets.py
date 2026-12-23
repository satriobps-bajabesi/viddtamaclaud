#!/usr/bin/env python3
"""Generate crisp 2D textures (face cards, signs, clock, plate, sky) and HUD overlays using Pillow."""
import json
import os
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
FACES_DIR = ASSETS_DIR / "faces"
TEX_DIR = ASSETS_DIR / "textures"
OVERLAYS_DIR = ROOT / "build" / "overlays"


def find_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates_bold = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
    ]
    candidates_reg = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
        "/usr/share/fonts/GoogleSans-Regular.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    for path in (candidates_bold if bold else candidates_reg):
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _new_face(size=512):
    return Image.new("RGBA", (size, size), (0, 0, 0, 0))


def draw_eyebags(draw, cx, cy, w=68, h=22, alpha=165):
    """Distinct purple-charcoal tired eyebags under eyes."""
    col = (78, 52, 92, alpha)
    dark = (52, 34, 64, min(230, alpha + 45))
    draw.pieslice([cx - w, cy - 2, cx + w, cy + h * 2], 0, 180, fill=col)
    draw.arc([cx - w + 4, cy + 4, cx + w - 4, cy + h * 2 - 4], 15, 165, fill=dark, width=6)
    draw.arc([cx - w + 16, cy + 12, cx + w - 16, cy + h * 2 + 2], 25, 155, fill=dark, width=4)


def draw_restu_face(expr: str, path: Path):
    """Restu expressive 2D cartoon face card (transparent background, thick outlines)."""
    img = _new_face(512)
    d = ImageDraw.Draw(img)
    ink = (28, 22, 24, 255)
    white = (252, 250, 246, 255)
    blush = (224, 130, 118, 90)
    lx, rx, ey = 166, 346, 218

    # Soft nose dot
    d.arc([240, 256, 272, 286], 20, 160, fill=(140, 88, 66, 220), width=6)

    if expr == "zombie":
        draw_eyebags(d, lx, ey + 18, 62, 24, 185)
        draw_eyebags(d, rx, ey + 18, 62, 24, 185)
        # Droopy half-lids
        for ex in (lx, rx):
            d.ellipse([ex - 52, ey - 32, ex + 52, ey + 28], fill=white, outline=ink, width=9)
            d.ellipse([ex - 11, ey - 2, ex + 11, ey + 18], fill=ink)
            # Heavy top drooping eyelid rectangle covering 65%
            d.rectangle([ex - 58, ey - 42, ex + 58, ey + 2], fill=(224, 180, 146, 255))
            d.line([(ex - 54, ey + 2), (ex + 54, ey + 2)], fill=ink, width=10)
        # Sluggish angled brows
        d.line([(lx - 52, ey - 48), (lx + 42, ey - 34)], fill=ink, width=11)
        d.line([(rx - 42, ey - 34), (rx + 52, ey - 48)], fill=ink, width=11)
        # Slight open blank mouth + faint drool line
        d.rounded_rectangle([212, 330, 300, 372], radius=16, fill=(120, 48, 56, 255), outline=ink, width=8)
        d.rounded_rectangle([226, 336, 286, 349], radius=5, fill=white)
        d.line([(292, 366), (292, 396)], fill=(175, 225, 250, 230), width=7)
        d.ellipse([285, 390, 299, 405], fill=(185, 232, 255, 235))

    elif expr == "blink_drowsy":
        draw_eyebags(d, lx, ey + 16, 60, 22, 175)
        draw_eyebags(d, rx, ey + 16, 60, 22, 175)
        for ex in (lx, rx):
            d.arc([ex - 50, ey - 10, ex + 50, ey + 34], 15, 165, fill=ink, width=11)
        d.line([(lx - 48, ey - 34), (lx + 40, ey - 28)], fill=ink, width=9)
        d.line([(rx - 40, ey - 28), (rx + 48, ey - 34)], fill=ink, width=9)
        d.line([(218, 346), (294, 346)], fill=ink, width=9)

    elif expr == "squint_idea":
        draw_eyebags(d, lx, ey + 18, 58, 20, 165)
        draw_eyebags(d, rx, ey + 18, 58, 20, 165)
        for ex in (lx, rx):
            d.ellipse([ex - 48, ey - 30, ex + 48, ey + 30], fill=white, outline=ink, width=9)
            d.ellipse([ex - 13, ey - 8, ex + 13, ey + 18], fill=ink)
            d.ellipse([ex - 4, ey - 5, ex + 4, ey + 3], fill=white)
            d.rectangle([ex - 54, ey - 38, ex + 54, ey - 12], fill=(224, 180, 146, 255))
            d.line([(ex - 50, ey - 12), (ex + 50, ey - 12)], fill=ink, width=9)
        # One brow raised!
        d.line([(lx - 50, ey - 46), (lx + 42, ey - 38)], fill=ink, width=10)
        d.arc([rx - 46, ey - 74, rx + 46, ey - 24], 190, 350, fill=ink, width=11)
        # Small sleepy "o" mouth
        d.ellipse([232, 326, 282, 378], fill=(120, 48, 56, 255), outline=ink, width=8)

    elif expr == "nod_satisfied":
        draw_eyebags(d, lx, ey + 14, 56, 18, 150)
        draw_eyebags(d, rx, ey + 14, 56, 18, 150)
        for ex in (lx, rx):
            d.arc([ex - 46, ey - 12, ex + 46, ey + 34], 195, 345, fill=ink, width=11)
        d.ellipse([lx - 56, ey + 42, lx - 6, ey + 78], fill=blush)
        d.ellipse([rx + 6, ey + 42, rx + 56, ey + 78], fill=blush)
        # Content tired smirk
        d.arc([198, 304, 314, 372], 20, 160, fill=ink, width=10)

    elif expr == "chef_focused":
        draw_eyebags(d, lx, ey + 16, 58, 20, 160)
        draw_eyebags(d, rx, ey + 16, 58, 20, 160)
        for ex in (lx, rx):
            d.ellipse([ex - 48, ey - 24, ex + 48, ey + 24], fill=white, outline=ink, width=9)
            d.ellipse([ex - 12, ey - 6, ex + 12, ey + 18], fill=ink)
            d.rectangle([ex - 54, ey - 32, ex + 54, ey - 4], fill=(224, 180, 146, 255))
            d.line([(ex - 50, ey - 4), (ex + 50, ey - 4)], fill=ink, width=9)
        d.line([(lx - 48, ey - 42), (lx + 42, ey - 24)], fill=ink, width=11)
        d.line([(rx - 42, ey - 24), (rx + 48, ey - 42)], fill=ink, width=11)
        d.line([(212, 346), (298, 342)], fill=ink, width=10)

    elif expr == "awkward_grin":
        # PUNCHLINE: Giant stiff awkward grin + huge eyebags + tiny staring pinprick pupils + sweat drop
        draw_eyebags(d, lx, ey + 28, 70, 26, 210)
        draw_eyebags(d, rx, ey + 28, 70, 26, 210)
        for ex in (lx, rx):
            d.ellipse([ex - 56, ey - 46, ex + 56, ey + 44], fill=white, outline=ink, width=10)
            # Tiny stunned pinprick pupils dead center
            d.ellipse([ex - 10, ey - 10, ex + 10, ey + 10], fill=ink)
        # Awkward high slanted brows
        d.line([(lx - 54, ey - 58), (lx + 38, ey - 74)], fill=ink, width=10)
        d.line([(rx - 38, ey - 74), (rx + 54, ey - 58)], fill=ink, width=10)
        # Giant stiff wide toothy grin box
        d.rounded_rectangle([146, 306, 366, 396], radius=24, fill=white, outline=ink, width=10)
        d.line([(152, 351), (360, 351)], fill=ink, width=7)
        for gx in (190, 232, 278, 320):
            d.line([(gx, 310), (gx, 392)], fill=ink, width=6)
        # Light nervous cheek blush
        d.ellipse([104, 278, 162, 312], fill=(235, 118, 108, 115))
        d.ellipse([350, 278, 408, 312], fill=(235, 118, 108, 115))
        # Cartoon sweat drop on temple
        d.polygon([(422, 134), (402, 190), (442, 190)], fill=(120, 212, 255, 255))
        d.ellipse([402, 172, 442, 212], fill=(120, 212, 255, 255))
        d.arc([402, 172, 442, 212], 0, 180, fill=(38, 108, 160, 255), width=6)
        d.line([(422, 134), (402, 186)], fill=(38, 108, 160, 255), width=6)
        d.line([(422, 134), (442, 186)], fill=(38, 108, 160, 255), width=6)
        d.ellipse([411, 180, 421, 192], fill=white)

    img.save(path, "PNG")


def draw_mekanik_face(expr: str, path: Path):
    """Mekanik expressive 2D cartoon face card (with grease smudge on cheek)."""
    img = _new_face(512)
    d = ImageDraw.Draw(img)
    ink = (22, 24, 30, 255)
    white = (252, 250, 246, 255)
    lx, rx, ey = 166, 346, 218

    # Subtle oil grease smudge on right cheek
    d.ellipse([348, 286, 412, 314], fill=(64, 58, 54, 105))
    d.ellipse([364, 294, 420, 308], fill=(48, 42, 38, 90))
    # Nose
    d.arc([240, 254, 272, 286], 20, 160, fill=(130, 82, 58, 220), width=7)

    if expr == "focused":
        for ex in (lx, rx):
            d.ellipse([ex - 44, ey - 28, ex + 44, ey + 28], fill=white, outline=ink, width=9)
            d.ellipse([ex - 13, ey + 4, ex + 13, ey + 28], fill=ink)
        d.line([(lx - 48, ey - 42), (lx + 42, ey - 32)], fill=ink, width=12)
        d.line([(rx - 42, ey - 32), (rx + 48, ey - 42)], fill=ink, width=12)
        d.line([(218, 348), (294, 348)], fill=ink, width=9)

    elif expr == "shocked_sniff":
        for ex in (lx, rx):
            d.ellipse([ex - 54, ey - 44, ex + 54, ey + 44], fill=white, outline=ink, width=10)
            d.ellipse([ex - 13, ey - 10, ex + 13, ey + 14], fill=ink)
        d.arc([lx - 48, ey - 80, lx + 44, ey - 36], 195, 345, fill=ink, width=12)
        d.arc([rx - 44, ey - 80, rx + 48, ey - 36], 195, 345, fill=ink, width=12)
        d.ellipse([230, 330, 282, 376], fill=(120, 48, 56, 255), outline=ink, width=8)

    elif expr == "lick_taste":
        for ex in (lx, rx):
            d.arc([ex - 46, ey - 14, ex + 46, ey + 28], 15, 165, fill=ink, width=11)
        d.line([(lx - 44, ey - 42), (lx + 42, ey - 34)], fill=ink, width=11)
        d.line([(rx - 42, ey - 34), (rx + 44, ey - 42)], fill=ink, width=11)
        # Mouth + bright pink cartoon tongue sticking out
        d.arc([204, 314, 308, 366], 15, 165, fill=ink, width=10)
        d.pieslice([224, 338, 294, 418], 0, 180, fill=(238, 108, 126, 255), outline=ink, width=8)
        d.line([(259, 344), (259, 394)], fill=(182, 62, 82, 255), width=5)

    elif expr == "deadpan_glare":
        # PUNCHLINE: Ultra-serious wide staring flat deadpan glare
        for ex in (lx, rx):
            d.ellipse([ex - 54, ey - 42, ex + 54, ey + 42], fill=white, outline=ink, width=10)
            d.ellipse([ex - 16, ey - 16, ex + 16, ey + 16], fill=ink)
            d.ellipse([ex - 6, ey - 9, ex + 2, ey - 1], fill=white)
        # Completely straight thick flat brows
        d.line([(lx - 54, ey - 54), (lx + 48, ey - 52)], fill=ink, width=14)
        d.line([(rx - 48, ey - 52), (rx + 54, ey - 54)], fill=ink, width=14)
        # Completely flat serious mouth
        d.line([(206, 350), (306, 350)], fill=ink, width=11)

    img.save(path, "PNG")


def draw_villager_face(path: Path):
    img = _new_face(512)
    d = ImageDraw.Draw(img)
    ink = (28, 24, 24, 255)
    white = (252, 250, 246, 255)
    for ex in (166, 346):
        d.ellipse([ex - 42, 184, ex + 42, 254], fill=white, outline=ink, width=9)
        d.ellipse([ex - 14, 206, ex + 14, 232], fill=ink)
        d.arc([ex - 42, 134, ex + 42, 174], 195, 345, fill=ink, width=10)
    # Curious sniffing nose + round mouth
    d.arc([234, 254, 278, 290], 10, 170, fill=(130, 82, 58, 230), width=7)
    d.ellipse([238, 336, 274, 368], fill=(135, 62, 66, 255), outline=ink, width=7)
    img.save(path, "PNG")


def generate_textures():
    TEX_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Wall clock showing 05:30
    clk = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(clk)
    d.ellipse([16, 16, 496, 496], fill=(252, 249, 238, 255), outline=(44, 52, 60, 255), width=26)
    import math
    for i in range(60):
        ang = math.radians(i * 6 - 90)
        r_out = 212
        r_in = 182 if i % 5 == 0 else 198
        w = 10 if i % 5 == 0 else 4
        x1, y1 = 256 + math.cos(ang) * r_in, 256 + math.sin(ang) * r_in
        x2, y2 = 256 + math.cos(ang) * r_out, 256 + math.sin(ang) * r_out
        d.line([(x1, y1), (x2, y2)], fill=(36, 40, 46, 255), width=w)
    fnt = find_font(44, True)
    for num, deg in [(12, -90), (3, 0), (6, 90), (9, 180)]:
        ang = math.radians(deg)
        tx = 256 + math.cos(ang) * 145
        ty = 256 + math.sin(ang) * 145
        d.text((tx, ty), str(num), fill=(36, 40, 46, 255), font=fnt, anchor="mm")
    # Hour hand at 5:30 -> 165 deg - 90 = 75 deg
    h_ang = math.radians(165 - 90)
    d.line([(256, 256), (256 + math.cos(h_ang) * 108, 256 + math.sin(h_ang) * 108)], fill=(28, 32, 38, 255), width=18)
    # Minute hand at 30 -> 180 - 90 = 90 deg
    m_ang = math.radians(180 - 90)
    d.line([(256, 256), (256 + math.cos(m_ang) * 158, 256 + math.sin(m_ang) * 158)], fill=(28, 32, 38, 255), width=11)
    d.ellipse([238, 238, 274, 274], fill=(208, 48, 46, 255))
    clk.save(TEX_DIR / "clock_0530.png")

    # 2. Workshop signboard "SERVIS RESMI MOTOR"
    sign = Image.new("RGB", (1024, 320), (16, 62, 134))
    d = ImageDraw.Draw(sign)
    d.rectangle([0, 0, 1024, 26], fill=(214, 38, 42))
    d.rectangle([0, 294, 1024, 320], fill=(214, 38, 42))
    d.rounded_rectangle([24, 42, 1000, 278], radius=22, outline=(255, 255, 255), width=8)
    f_big = find_font(86, True)
    f_sub = find_font(38, True)
    d.text((512, 128), "SERVIS RESMI MOTOR", fill=(255, 255, 255), font=f_big, anchor="mm")
    d.text((512, 220), "GANTI OLI  •  TUNE UP  •  SPAREPART ASLI", fill=(255, 222, 108), font=f_sub, anchor="mm")
    sign.save(TEX_DIR / "sign_bengkel.png")

    # 3. License plate "B 5824 RST"
    plate = Image.new("RGB", (512, 210), (22, 24, 28))
    d = ImageDraw.Draw(plate)
    d.rounded_rectangle([10, 10, 502, 200], radius=18, outline=(245, 245, 245), width=10)
    d.text((256, 94), "B 5824 RST", fill=(248, 248, 248), font=find_font(76, True), anchor="mm")
    d.text((345, 162), "05 • 29", fill=(228, 228, 228), font=find_font(34, True), anchor="mm")
    plate.save(TEX_DIR / "plate_b5824rst.png")

    # 4. Warning note / kitchen calendar poster
    note = Image.new("RGB", (512, 640), (255, 248, 224))
    d = ImageDraw.Draw(note)
    d.rectangle([0, 0, 512, 130], fill=(208, 48, 42))
    d.text((256, 65), "JADWAL SHIFT", fill=(255, 255, 255), font=find_font(54, True), anchor="mm")
    rows = [
        ("SENIN", "LEMBUR", (200, 38, 38)),
        ("SELASA", "PAGI 07.00", (32, 92, 168)),
        ("RABU", "JUMPING!", (200, 38, 38)),
        ("KAMIS", "JUMPING!", (200, 38, 38)),
        ("JUMAT", "LEMBUR", (200, 38, 38)),
    ]
    y = 185
    for day, status, col in rows:
        d.line([(36, y + 60), (476, y + 60)], fill=(210, 198, 175), width=3)
        d.text((48, y + 20), day, fill=(42, 38, 34), font=find_font(36, True), anchor="lm")
        d.text((464, y + 20), status, fill=col, font=find_font(34, True), anchor="rm")
        y += 88
    note.save(TEX_DIR / "poster_jadwal.png")

    # 5. Crispy golden-brown air filter texture
    import random
    rng = random.Random(42)
    filt = Image.new("RGB", (512, 512), (176, 108, 34))
    d = ImageDraw.Draw(filt)
    for x in range(0, 512, 24):
        d.rectangle([x, 0, x + 12, 512], fill=(138, 76, 22))
        d.rectangle([x + 12, 0, x + 22, 512], fill=(216, 152, 54))
    # Crispy dark toasted crumbs & golden highlights
    for _ in range(420):
        rx = rng.randint(0, 512)
        ry = rng.randint(0, 512)
        rr = rng.randint(3, 13)
        c = rng.choice([(102, 52, 12), (242, 186, 74), (192, 118, 28), (74, 38, 10)])
        d.ellipse([rx - rr, ry - rr, rx + rr, ry + rr], fill=c)
    filt = filt.filter(ImageFilter.GaussianBlur(0.8))
    filt.save(TEX_DIR / "filter_crispy.png")

    # 6. Early dawn sky backdrop (for window & garage street)
    dawn = Image.new("RGB", (1024, 512))
    px = dawn.load()
    for y in range(512):
        t = y / 511.0
        # Top cool indigo -> mid steel blue -> warm peach sunrise horizon
        if t < 0.55:
            u = t / 0.55
            r = int(46 + (98 - 46) * u)
            g = int(76 + (136 - 76) * u)
            b = int(146 + (192 - 146) * u)
        else:
            u = (t - 0.55) / 0.45
            r = int(98 + (252 - 98) * u)
            g = int(136 + (186 - 136) * u)
            b = int(192 + (132 - 192) * u)
        for x in range(1024):
            px[x, y] = (r, g, b)
    d = ImageDraw.Draw(dawn)
    d.ellipse([660, 290, 840, 470], fill=(255, 224, 152))
    dawn.save(TEX_DIR / "sky_dawn.png")

    # 7. Workshop safety poster / oil guide chart
    chart = Image.new("RGB", (512, 640), (242, 246, 250))
    d = ImageDraw.Draw(chart)
    d.rectangle([0, 0, 512, 100], fill=(22, 86, 162))
    d.text((256, 50), "CEK OLI RUTIN", fill=(255, 255, 255), font=find_font(44, True), anchor="mm")
    d.ellipse([70, 150, 210, 290], fill=(32, 30, 28), outline=(80, 80, 80), width=6)
    d.text((250, 220), "OLI BEKAS\n(NORMAL)", fill=(34, 40, 48), font=find_font(32, True), anchor="lm")
    d.ellipse([70, 340, 210, 480], fill=(226, 164, 42), outline=(140, 90, 16), width=6)
    d.text((250, 410), "MINYAK GORENG\n(BAHAYA!)", fill=(204, 42, 38), font=find_font(30, True), anchor="lm")
    d.text((256, 560), "JANGAN DITUMIS!", fill=(204, 42, 38), font=find_font(42, True), anchor="mm")
    chart.save(TEX_DIR / "poster_oli.png")

    # 8. Buffering 2% texture card
    buf = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(buf)
    d.arc([76, 76, 436, 436], 0, 360, fill=(255, 255, 255, 95), width=36)
    d.arc([76, 76, 436, 436], -90, -45, fill=(255, 76, 62, 255), width=38)
    d.ellipse([128, 128, 384, 384], fill=(20, 26, 38, 215))
    d.text((256, 232), "2%", fill=(255, 220, 74, 255), font=find_font(124, True), anchor="mm")
    d.text((256, 326), "LOADING", fill=(242, 246, 255, 255), font=find_font(38, True), anchor="mm")
    buf.save(TEX_DIR / "buffering_2pct.png")


def render_overlay_card(
    width: int,
    height: int,
    out_path: Path,
    badge: str = "",
    badge_style: str = "none",
    subtitle: str = "",
    speaker_label: str = "",
    handle: str = "@bajabesi",
):
    """Render full-frame transparent PNG overlay with badge, creator watermark & clean subtitle."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = width / 720.0

    # Subtle creator watermark bottom-right above safe area
    if handle:
        f_wm = find_font(max(16, int(24 * s)), True)
        wm_x = int(width - 28 * s)
        wm_y = int(42 * s)
        d.text((wm_x + 2, wm_y + 2), handle, fill=(0, 0, 0, 140), font=f_wm, anchor="rm")
        d.text((wm_x, wm_y), handle, fill=(255, 255, 255, 210), font=f_wm, anchor="rm")

    # Top badge pill
    if badge and badge_style != "none":
        palette = {
            "danger": ((214, 40, 40, 240), (255, 255, 255, 255), (255, 210, 100, 255)),
            "warning": ((236, 152, 24, 242), (24, 20, 18, 255), (255, 255, 255, 220)),
            "clock": ((20, 34, 56, 232), (255, 228, 118, 255), (104, 186, 255, 255)),
            "info": ((24, 112, 198, 238), (255, 255, 255, 255), (185, 232, 255, 255)),
            "time": ((26, 28, 36, 232), (255, 230, 128, 255), (255, 255, 255, 190)),
        }
        bg, fg, border = palette.get(badge_style, palette["time"])
        f_badge = find_font(max(18, int(30 * s)), True)
        bbox = d.textbbox((0, 0), badge, font=f_badge)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad_x, pad_y = int(26 * s), int(14 * s)
        bx0 = int(28 * s)
        by0 = int(28 * s)
        bx1 = bx0 + tw + pad_x * 2
        by1 = by0 + th + pad_y * 2
        # Drop shadow
        d.rounded_rectangle([bx0 + 3, by0 + 5, bx1 + 3, by1 + 5], radius=int(24 * s), fill=(0, 0, 0, 110))
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=int(24 * s), fill=bg, outline=border, width=max(2, int(3 * s)))
        d.text(((bx0 + bx1) // 2, (by0 + by1) // 2), badge, fill=fg, font=f_badge, anchor="mm")

    # Crisp bottom subtitle pill
    if subtitle:
        f_sub = find_font(max(18, int(31 * s)), True)
        f_spk = find_font(max(14, int(21 * s)), True)
        max_chars = 30
        wrapped = textwrap.wrap(subtitle, width=max_chars)
        line_h = int(42 * s)
        total_h = len(wrapped) * line_h
        max_w = 0
        for ln in wrapped:
            bb = d.textbbox((0, 0), ln, font=f_sub)
            max_w = max(max_w, bb[2] - bb[0])
        pad_x, pad_y = int(28 * s), int(18 * s)
        box_w = min(int(width - 44 * s), max_w + pad_x * 2)
        cx = width // 2
        by1 = int(height - 96 * s)
        by0 = by1 - total_h - pad_y * 2
        bx0 = cx - box_w // 2
        bx1 = cx + box_w // 2

        d.rounded_rectangle([bx0 + 2, by0 + 5, bx1 + 2, by1 + 5], radius=int(22 * s), fill=(0, 0, 0, 125))
        d.rounded_rectangle([bx0, by0, bx1, by1], radius=int(22 * s), fill=(16, 18, 26, 212), outline=(255, 255, 255, 55), width=2)

        if speaker_label and speaker_label.lower() != "narator":
            spk_col = (255, 214, 72, 245) if speaker_label.lower() == "mekanik" else (120, 224, 198, 245)
            sb = d.textbbox((0, 0), speaker_label.upper(), font=f_spk)
            sw, sh = sb[2] - sb[0], sb[3] - sb[1]
            sx0 = bx0 + int(18 * s)
            sy0 = by0 - sh - int(14 * s)
            d.rounded_rectangle([sx0, sy0, sx0 + sw + int(22 * s), sy0 + sh + int(10 * s)], radius=int(12 * s), fill=spk_col)
            d.text((sx0 + int(11 * s), sy0 + sh // 2 + int(5 * s)), speaker_label.upper(), fill=(18, 20, 26, 255), font=f_spk, anchor="lm")

        cur_y = by0 + pad_y + line_h // 2
        for ln in wrapped:
            d.text((cx + 2, cur_y + 2), ln, fill=(0, 0, 0, 180), font=f_sub, anchor="mm")
            d.text((cx, cur_y), ln, fill=(255, 255, 255, 255), font=f_sub, anchor="mm")
            cur_y += line_h

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")


def generate_all():
    FACES_DIR.mkdir(parents=True, exist_ok=True)
    for expr in ("zombie", "blink_drowsy", "squint_idea", "nod_satisfied", "chef_focused", "awkward_grin"):
        draw_restu_face(expr, FACES_DIR / f"restu_{expr}.png")
    for expr in ("focused", "shocked_sniff", "lick_taste", "deadpan_glare"):
        draw_mekanik_face(expr, FACES_DIR / f"mekanik_{expr}.png")
    draw_villager_face(FACES_DIR / "villager_sniff.png")
    generate_textures()

    # Pre-generate base preview overlays (720x1280) for preview.html & default checks
    OVERLAYS_DIR.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "story.json", encoding="utf-8") as f:
        story = json.load(f)
    handle = story["meta"].get("creator_handle", "@bajabesi")
    for sc in story["scenes"]:
        sub = sc["lines"][0]["text"] if sc.get("lines") else ""
        spk = sc["lines"][0]["speaker"] if sc.get("lines") else ""
        spk_lbl = story["meta"]["voices"].get(spk, {}).get("label", "") if spk else ""
        render_overlay_card(
            720, 1280, OVERLAYS_DIR / f"{sc['id']}_preview.png",
            badge=sc.get("badge", ""),
            badge_style=sc.get("badge_style", "none"),
            subtitle=sub,
            speaker_label=spk_lbl,
            handle=handle,
        )
    print(f"Assets generated successfully in {ASSETS_DIR}")


if __name__ == "__main__":
    generate_all()
