"""4x supersampled dark-glass Stream Deck icon renderer (144x144 PNG)."""

import math
import os
from PIL import Image, ImageDraw, ImageFont

S = 4  # 576x576 -> 144x144 LANCZOS
W = 144 * S
H = 144 * S


def pick_font(candidates):
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


FONT_BOLD = pick_font([
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
])
FONT_ITALIC = pick_font([
    r"C:\Windows\Fonts\georgiai.ttf",
    r"C:\Windows\Fonts\segoeuii.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
]) or FONT_BOLD
FONT_MONO = pick_font([
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\courbd.ttf",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
]) or FONT_BOLD

COLORS = {
    "sheets":  (34, 197, 94),    # Emerald green
    "docs":    (59, 130, 246),   # Docs royal blue
    "slides":  (245, 158, 11),   # Slides warm amber
    "gmail":   (239, 68, 68),    # Gmail red
    "cal":     (14, 165, 233),   # Calendar sky blue
    "drive":   (16, 185, 129),   # Drive emerald teal
    "meet":    (20, 184, 166),   # Meet teal
    "hub":     (139, 92, 246),   # Hub violet
    "paste":   (245, 158, 11),   # Amber gold
    "blue":    (59, 130, 246),   # Bright blue
    "text":    (6, 182, 212),    # Cyan
    "num":     (168, 85, 247),   # Violet
    "border":  (20, 184, 166),   # Teal
    "danger":  (244, 63, 94),    # Coral red
    "collab":  (251, 146, 60),   # Warm orange
    "formula": (236, 72, 153),   # Magenta-pink
    "nav":     (52, 211, 153),   # Mint green
    "indigo":  (99, 102, 241),   # Indigo
}


def font(path, px):
    if path is None:
        return ImageFont.load_default()
    return ImageFont.truetype(path, int(px * S))


def tint(accent, alpha=0.22, bg=(16, 22, 28)):
    return (
        int(accent[0] * alpha + bg[0] * (1 - alpha)),
        int(accent[1] * alpha + bg[1] * (1 - alpha)),
        int(accent[2] * alpha + bg[2] * (1 - alpha)),
        255,
    )


def draw_centered_text(draw, text, cx, cy, fnt, fill):
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]), text, font=fnt, fill=fill)


def make_base_tile(accent):
    img = Image.new("RGBA", (W, H), (14, 19, 24, 255))
    draw = ImageDraw.Draw(img)

    for y in range(H):
        t = y / (H - 1)
        r = int(22 * (1 - t) + 12 * t)
        g = int(28 * (1 - t) + 16 * t)
        b = int(34 * (1 - t) + 21 * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b, 255))

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for r_i in range(18, 0, -1):
        alpha = int(14 * (1 - r_i / 18))
        rad = r_i * 5 * S
        gdraw.ellipse([W // 2 - rad, -rad // 2, W // 2 + rad, rad], fill=(*accent, alpha))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img, "RGBA")

    pad = 5 * S
    draw.rounded_rectangle(
        [pad, pad, W - pad, H - pad],
        radius=16 * S,
        outline=(44, 56, 68, 255),
        width=2 * S,
    )

    bar_w = 56 * S
    bar_h = 5 * S
    draw.rounded_rectangle(
        [(W - bar_w) // 2, 10 * S, (W + bar_w) // 2, 10 * S + bar_h],
        radius=3 * S,
        fill=(*accent, 255),
    )
    return img, draw


def draw_label(draw, label):
    lines = label.split("\n")
    if len(lines) == 1:
        f_sz = 17 if len(label) <= 10 else (15 if len(label) <= 13 else 13)
        draw_centered_text(draw, label, W / 2, 117 * S, font(FONT_BOLD, f_sz), (244, 248, 252, 255))
    else:
        draw_centered_text(draw, lines[0], W / 2, 108 * S, font(FONT_BOLD, 15), (244, 248, 252, 255))
        draw_centered_text(draw, lines[1], W / 2, 126 * S, font(FONT_BOLD, 15), (210, 224, 236, 255))


def draw_arrow(draw, x1, y1, x2, y2, color, width=5, head=13):
    x1, y1, x2, y2 = x1 * S, y1 * S, x2 * S, y2 * S
    draw.line([(x1, y1), (x2, y2)], fill=color, width=int(width * S))
    ang = math.atan2(y2 - y1, x2 - x1)
    h = head * S
    p1 = (x2 - h * math.cos(ang - 0.65), y2 - h * math.sin(ang - 0.65))
    p2 = (x2 - h * math.cos(ang + 0.65), y2 - h * math.sin(ang + 0.65))
    draw.line([p1, (x2, y2), p2], fill=color, width=int(width * S), joint="curve")


def draw_sheet_grid(draw, x, y, w, h, color, dim=(75, 92, 108, 255), hl_row=None, hl_col=None, hl_fill=None):
    xs, ys, ws, hs = x * S, y * S, w * S, h * S
    cols, rows = 3, 3
    cw, rh = ws / cols, hs / rows
    if hl_row is not None and hl_fill:
        draw.rectangle([xs, ys + hl_row * rh, xs + ws, ys + (hl_row + 1) * rh], fill=hl_fill)
    if hl_col is not None and hl_fill:
        draw.rectangle([xs + hl_col * cw, ys, xs + (hl_col + 1) * cw, ys + hs], fill=hl_fill)
    for c in range(1, cols):
        draw.line([(xs + c * cw, ys), (xs + c * cw, ys + hs)], fill=dim, width=2 * S)
    for r in range(1, rows):
        draw.line([(xs, ys + r * rh), (xs + ws, ys + r * rh)], fill=dim, width=2 * S)
    draw.rounded_rectangle([xs, ys, xs + ws, ys + hs], radius=6 * S, outline=color, width=3 * S)


def draw_plus_badge(draw, bx, by, ac, bg=(12, 20, 16, 255)):
    bx, by, br = bx * S, by * S, 15 * S
    draw.ellipse([bx - br, by - br, bx + br, by + br], fill=ac)
    draw.line([(bx - 7 * S, by), (bx + 7 * S, by)], fill=bg, width=4 * S)
    draw.line([(bx, by - 7 * S), (bx, by + 7 * S)], fill=bg, width=4 * S)


def draw_envelope(draw, x, y, w, h, outline, flap_color, fill=None):
    xs, ys, ws, hs = x * S, y * S, w * S, h * S
    draw.rounded_rectangle([xs, ys, xs + ws, ys + hs], radius=7 * S, fill=fill, outline=outline, width=4 * S)
    draw.line([(xs + 4 * S, ys + 5 * S), (xs + ws / 2, ys + hs * 0.56), (xs + ws - 4 * S, ys + 5 * S)], fill=flap_color, width=4 * S, joint="curve")


def draw_glyph(draw, kind, accent):
    fg = (242, 247, 252, 255)
    ac = (*accent, 255)
    muted = (115, 134, 152, 255)
    dark = (16, 22, 28, 255)
    cx = 72

    # --- Sheets / Docs / Slides / Gmail app icons ---
    if kind == "new_sheet":
        draw_sheet_grid(draw, 44, 30, 50, 54, ac, dim=(60, 110, 82, 255))
        draw_plus_badge(draw, 93, 76, ac)

    elif kind == "sheets_home":
        draw_sheet_grid(draw, 44, 32, 56, 52, ac, dim=(68, 128, 92, 255), hl_row=0, hl_fill=tint(accent, 0.45))

    elif kind == "new_doc":
        draw.rounded_rectangle([46 * S, 28 * S, 92 * S, 84 * S], radius=7 * S, fill=tint(accent, 0.16), outline=ac, width=4 * S)
        for y, w in [(43, 30), (54, 30), (65, 22)]:
            draw.line([(54 * S, y * S), ((54 + w) * S, y * S)], fill=fg, width=3 * S)
        draw_plus_badge(draw, 92, 76, ac, bg=dark)

    elif kind == "docs_home":
        draw.rounded_rectangle([47 * S, 28 * S, 97 * S, 86 * S], radius=7 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        for y, w in [(43, 32), (55, 32), (67, 22)]:
            draw.line([(56 * S, y * S), ((56 + w) * S, y * S)], fill=fg, width=4 * S)

    elif kind == "new_deck":
        draw.rounded_rectangle([38 * S, 34 * S, 102 * S, 80 * S], radius=7 * S, fill=tint(accent, 0.16), outline=ac, width=4 * S)
        draw.rounded_rectangle([47 * S, 44 * S, 93 * S, 70 * S], radius=4 * S, outline=fg, width=2 * S)
        draw_plus_badge(draw, 96, 76, ac, bg=dark)

    elif kind == "slides_home":
        draw.rounded_rectangle([40 * S, 34 * S, 104 * S, 80 * S], radius=7 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw.rounded_rectangle([50 * S, 45 * S, 94 * S, 69 * S], radius=4 * S, fill=tint(accent, 0.35), outline=fg, width=3 * S)

    elif kind == "gmail_home":
        draw_envelope(draw, 40, 36, 64, 46, ac, ac, fill=tint(accent, 0.16))

    elif kind == "drive":
        pts = [(72 * S, 31 * S), (99 * S, 78 * S), (45 * S, 78 * S)]
        draw.polygon(pts, fill=tint(accent, 0.22), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
        draw.line([(61 * S, 51 * S), (83 * S, 51 * S)], fill=fg, width=3 * S)

    elif kind == "cal_event":
        draw.rounded_rectangle([40 * S, 32 * S, 92 * S, 80 * S], radius=7 * S, outline=fg, width=3 * S)
        draw.rectangle([40 * S, 32 * S, 92 * S, 45 * S], fill=ac)
        draw.line([(53 * S, 26 * S), (53 * S, 37 * S)], fill=fg, width=4 * S)
        draw.line([(79 * S, 26 * S), (79 * S, 37 * S)], fill=fg, width=4 * S)
        draw_plus_badge(draw, 93, 74, ac, bg=dark)

    elif kind == "cal_today":
        draw.rounded_rectangle([44 * S, 34 * S, 100 * S, 84 * S], radius=7 * S, outline=ac, width=4 * S)
        draw.rectangle([44 * S, 34 * S, 100 * S, 48 * S], fill=ac)
        draw.ellipse([64 * S, 58 * S, 80 * S, 74 * S], fill=ac)

    elif kind == "refresh":
        draw.arc([46 * S, 32 * S, 98 * S, 84 * S], 35, 315, fill=ac, width=6 * S)
        draw.polygon([(97 * S, 48 * S), (81 * S, 46 * S), (94 * S, 31 * S)], fill=fg)

    elif kind == "gear":
        draw.ellipse([58 * S, 44 * S, 86 * S, 72 * S], outline=fg, width=5 * S)
        for i in range(8):
            ang = math.radians(i * 45)
            x1 = 72 + 19 * math.cos(ang)
            y1 = 58 + 19 * math.sin(ang)
            x2 = 72 + 27 * math.cos(ang)
            y2 = 58 + 27 * math.sin(ang)
            draw.line([(x1 * S, y1 * S), (x2 * S, y2 * S)], fill=ac, width=6 * S)

    elif kind == "eye":
        draw.arc([36 * S, 36 * S, 108 * S, 80 * S], 180, 360, fill=fg, width=4 * S)
        draw.arc([36 * S, 36 * S, 108 * S, 80 * S], 0, 180, fill=fg, width=4 * S)
        draw.ellipse([60 * S, 46 * S, 84 * S, 70 * S], fill=tint(accent, 0.35), outline=ac, width=4 * S)
        draw.ellipse([68 * S, 54 * S, 76 * S, 62 * S], fill=fg)

    elif kind == "info":
        draw.ellipse([44 * S, 30 * S, 100 * S, 86 * S], fill=tint(accent, 0.20), outline=ac, width=4 * S)
        draw_centered_text(draw, "i", cx * S, 58 * S, font(FONT_BOLD, 38), fg)

    elif kind == "share":
        draw.line([(54 * S, 58 * S), (88 * S, 40 * S)], fill=fg, width=4 * S)
        draw.line([(54 * S, 58 * S), (88 * S, 76 * S)], fill=fg, width=4 * S)
        for bx, by in [(52, 58), (90, 39), (90, 77)]:
            draw.ellipse([(bx - 9) * S, (by - 9) * S, (bx + 9) * S, (by + 9) * S], fill=ac)

    elif kind == "grid_view":
        for gx in (44, 75):
            for gy in (32, 61):
                draw.rounded_rectangle([gx * S, gy * S, (gx + 24) * S, (gy + 23) * S], radius=5 * S, fill=tint(accent, 0.22), outline=ac, width=3 * S)

    elif kind == "rename":
        draw.rounded_rectangle([38 * S, 42 * S, 106 * S, 74 * S], radius=7 * S, outline=ac, width=4 * S)
        draw_centered_text(draw, "Abc", 64 * S, 58 * S, font(FONT_BOLD, 20), fg)
        draw.line([(92 * S, 47 * S), (92 * S, 69 * S)], fill=ac, width=4 * S)

    elif kind == "people":
        # Left person
        draw.ellipse([46 * S, 34 * S, 66 * S, 54 * S], outline=ac, width=4 * S)
        draw.arc([36 * S, 58 * S, 76 * S, 92 * S], 180, 360, fill=ac, width=4 * S)
        # Right person
        draw.ellipse([76 * S, 38 * S, 94 * S, 56 * S], outline=fg, width=4 * S)
        draw.arc([68 * S, 60 * S, 104 * S, 90 * S], 180, 360, fill=fg, width=4 * S)

    elif kind == "camera":
        draw.rounded_rectangle([38 * S, 40 * S, 82 * S, 76 * S], radius=8 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        pts = [(84 * S, 52 * S), (106 * S, 40 * S), (106 * S, 76 * S), (84 * S, 64 * S)]
        draw.polygon(pts, fill=tint(accent, 0.28), outline=fg)
        draw.line(pts + [pts[0]], fill=fg, width=3 * S)

    elif kind == "meet_new":
        draw.rounded_rectangle([36 * S, 40 * S, 78 * S, 74 * S], radius=7 * S, fill=tint(accent, 0.20), outline=ac, width=4 * S)
        pts = [(80 * S, 51 * S), (98 * S, 42 * S), (98 * S, 72 * S), (80 * S, 63 * S)]
        draw.line(pts + [pts[0]], fill=fg, width=3 * S)
        draw_plus_badge(draw, 94, 75, ac, bg=dark)

    elif kind == "hand":
        draw.rounded_rectangle([54 * S, 54 * S, 90 * S, 84 * S], radius=10 * S, fill=tint(accent, 0.25), outline=ac, width=4 * S)
        for fx, top in [(58, 34), (67, 28), (76, 30), (85, 38)]:
            draw.line([(fx * S, top * S), (fx * S, 56 * S)], fill=fg, width=5 * S)
        draw.line([(46 * S, 62 * S), (56 * S, 70 * S)], fill=fg, width=5 * S)

    elif kind == "hangup":
        draw.arc([38 * S, 46 * S, 106 * S, 94 * S], 200, 340, fill=ac, width=9 * S)
        draw.rounded_rectangle([38 * S, 58 * S, 56 * S, 72 * S], radius=4 * S, fill=ac)
        draw.rounded_rectangle([88 * S, 58 * S, 106 * S, 72 * S], radius=4 * S, fill=ac)

    elif kind == "hub":
        for gx, c in [(44, (34, 197, 94, 255)), (76, (59, 130, 246, 255))]:
            draw.rounded_rectangle([gx * S, 32 * S, (gx + 24) * S, 56 * S], radius=6 * S, fill=c)
        for gx, c in [(44, (245, 158, 11, 255)), (76, (239, 68, 68, 255))]:
            draw.rounded_rectangle([gx * S, 62 * S, (gx + 24) * S, 86 * S], radius=6 * S, fill=c)

    elif kind == "stardeck":
        # Stylized star/cockpit chevron emblem
        pts = [(72 * S, 26 * S), (98 * S, 82 * S), (72 * S, 68 * S), (46 * S, 82 * S)]
        draw.polygon(pts, fill=tint(accent, 0.28), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
        draw.line([(72 * S, 26 * S), (72 * S, 68 * S)], fill=fg, width=3 * S)

    elif kind == "left_arrow":
        draw_arrow(draw, 96, 58, 48, 58, ac, width=6, head=15)

    elif kind == "right_arrow":
        draw_arrow(draw, 48, 58, 96, 58, ac, width=6, head=15)

    elif kind == "lock":
        draw.arc([54 * S, 28 * S, 90 * S, 60 * S], 180, 360, fill=fg, width=5 * S)
        draw.rounded_rectangle([46 * S, 48 * S, 98 * S, 84 * S], radius=7 * S, fill=tint(accent, 0.24), outline=ac, width=4 * S)
        draw.ellipse([67 * S, 60 * S, 77 * S, 70 * S], fill=fg)

    elif kind == "screenshot":
        draw.rounded_rectangle([40 * S, 36 * S, 104 * S, 80 * S], radius=8 * S, outline=ac, width=4 * S)
        draw.ellipse([60 * S, 46 * S, 84 * S, 70 * S], outline=fg, width=4 * S)
        draw.rectangle([50 * S, 29 * S, 66 * S, 37 * S], fill=ac)

    # --- Edit / Clipboard / Search ---
    elif kind == "undo":
        draw.arc([58 * S, 46 * S, 96 * S, 82 * S], 270, 90, fill=fg, width=6 * S)
        draw.line([(46 * S, 46 * S), (78 * S, 46 * S)], fill=fg, width=6 * S)
        draw.line([(54 * S, 82 * S), (78 * S, 82 * S)], fill=fg, width=6 * S)
        draw.polygon([(35 * S, 46 * S), (53 * S, 33 * S), (53 * S, 59 * S)], fill=ac)

    elif kind == "redo":
        draw.arc([48 * S, 46 * S, 86 * S, 82 * S], 90, 270, fill=fg, width=6 * S)
        draw.line([(66 * S, 46 * S), (98 * S, 46 * S)], fill=fg, width=6 * S)
        draw.line([(66 * S, 82 * S), (90 * S, 82 * S)], fill=fg, width=6 * S)
        draw.polygon([(109 * S, 46 * S), (91 * S, 33 * S), (91 * S, 59 * S)], fill=ac)

    elif kind == "paste_val":
        draw.rounded_rectangle([46 * S, 33 * S, 98 * S, 86 * S], radius=7 * S, outline=fg, width=3 * S)
        draw.rounded_rectangle([58 * S, 26 * S, 86 * S, 39 * S], radius=4 * S, fill=ac)
        draw_centered_text(draw, "123", cx * S, 62 * S, font(FONT_BOLD, 24), ac)

    elif kind == "paste_plain":
        draw.rounded_rectangle([46 * S, 33 * S, 98 * S, 86 * S], radius=7 * S, outline=fg, width=3 * S)
        draw.rounded_rectangle([58 * S, 26 * S, 86 * S, 39 * S], radius=4 * S, fill=ac)
        draw_centered_text(draw, "TXT", cx * S, 62 * S, font(FONT_BOLD, 20), ac)

    elif kind == "paste_fmt":
        draw.rounded_rectangle([46 * S, 33 * S, 98 * S, 86 * S], radius=7 * S, outline=fg, width=3 * S)
        draw.rounded_rectangle([58 * S, 26 * S, 86 * S, 39 * S], radius=4 * S, fill=ac)
        draw.rounded_rectangle([56 * S, 49 * S, 86 * S, 61 * S], radius=3 * S, fill=ac)
        draw.line([(86 * S, 55 * S), (91 * S, 55 * S), (91 * S, 67 * S), (72 * S, 67 * S), (72 * S, 78 * S)], fill=fg, width=3 * S)

    elif kind == "copy_fmt":
        draw.rounded_rectangle([44 * S, 34 * S, 92 * S, 52 * S], radius=5 * S, fill=ac)
        draw.line([(92 * S, 43 * S), (100 * S, 43 * S), (100 * S, 60 * S), (70 * S, 60 * S), (70 * S, 84 * S)], fill=fg, width=5 * S)

    elif kind == "copy":
        draw.rounded_rectangle([42 * S, 30 * S, 78 * S, 70 * S], radius=6 * S, outline=muted, width=3 * S)
        draw.rounded_rectangle([58 * S, 42 * S, 98 * S, 84 * S], radius=6 * S, fill=dark, outline=ac, width=4 * S)

    elif kind == "cut":
        draw.ellipse([44 * S, 64 * S, 64 * S, 84 * S], outline=ac, width=4 * S)
        draw.ellipse([80 * S, 64 * S, 100 * S, 84 * S], outline=ac, width=4 * S)
        draw.line([(57 * S, 66 * S), (88 * S, 30 * S)], fill=fg, width=4 * S)
        draw.line([(87 * S, 66 * S), (56 * S, 30 * S)], fill=fg, width=4 * S)

    elif kind == "paste":
        draw.rounded_rectangle([46 * S, 33 * S, 98 * S, 86 * S], radius=7 * S, outline=ac, width=4 * S)
        draw.rounded_rectangle([58 * S, 26 * S, 86 * S, 39 * S], radius=4 * S, fill=ac)
        for y in [52, 64, 74]:
            draw.line([(56 * S, y * S), (88 * S, y * S)], fill=fg, width=3 * S)

    elif kind == "select_all":
        draw.rounded_rectangle([42 * S, 32 * S, 102 * S, 84 * S], radius=8 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw_centered_text(draw, "ALL", cx * S, 58 * S, font(FONT_BOLD, 24), fg)

    elif kind == "find_replace":
        draw.ellipse([38 * S, 28 * S, 68 * S, 58 * S], outline=ac, width=5 * S)
        draw.line([(64 * S, 54 * S), (72 * S, 62 * S)], fill=ac, width=6 * S)
        draw_centered_text(draw, "A→B", 82 * S, 76 * S, font(FONT_BOLD, 18), fg)

    elif kind == "find":
        draw.ellipse([46 * S, 32 * S, 84 * S, 70 * S], outline=ac, width=5 * S)
        draw.line([(79 * S, 65 * S), (96 * S, 82 * S)], fill=fg, width=7 * S)

    elif kind == "menu_search":
        draw.rounded_rectangle([38 * S, 36 * S, 106 * S, 80 * S], radius=10 * S, fill=tint(accent, 0.16), outline=ac, width=4 * S)
        draw_centered_text(draw, "MENU", cx * S, 58 * S, font(FONT_BOLD, 20), fg)

    # --- Typography & Paragraphs ---
    elif kind == "bold":
        draw_centered_text(draw, "B", cx * S, 58 * S, font(FONT_BOLD, 54), fg)
    elif kind == "italic":
        draw_centered_text(draw, "I", cx * S, 58 * S, font(FONT_ITALIC, 54), fg)
    elif kind == "underline":
        draw_centered_text(draw, "U", cx * S, 53 * S, font(FONT_BOLD, 46), fg)
        draw.line([(50 * S, 82 * S), (94 * S, 82 * S)], fill=ac, width=5 * S)
    elif kind == "strike":
        draw_centered_text(draw, "S", cx * S, 57 * S, font(FONT_BOLD, 48), fg)
        draw.line([(44 * S, 58 * S), (100 * S, 58 * S)], fill=ac, width=5 * S)
    elif kind == "currency":
        draw_centered_text(draw, "$", cx * S, 58 * S, font(FONT_BOLD, 54), ac)
    elif kind == "percent":
        draw_centered_text(draw, "%", cx * S, 58 * S, font(FONT_BOLD, 48), ac)
    elif kind == "decimal":
        draw_centered_text(draw, ".00", cx * S, 58 * S, font(FONT_BOLD, 40), ac)
    elif kind == "clear_fmt":
        draw_centered_text(draw, "Tx", cx * S, 56 * S, font(FONT_BOLD, 42), fg)
        draw.line([(46 * S, 78 * S), (98 * S, 36 * S)], fill=(244, 63, 94, 255), width=5 * S)
    elif kind == "size_up":
        draw_centered_text(draw, "A+", cx * S, 58 * S, font(FONT_BOLD, 44), ac)
    elif kind == "size_down":
        draw_centered_text(draw, "A-", cx * S, 58 * S, font(FONT_BOLD, 44), fg)
    elif kind == "superscript":
        draw_centered_text(draw, "X", 64 * S, 62 * S, font(FONT_BOLD, 42), fg)
        draw_centered_text(draw, "2", 89 * S, 42 * S, font(FONT_BOLD, 24), ac)
    elif kind == "subscript":
        draw_centered_text(draw, "X", 64 * S, 54 * S, font(FONT_BOLD, 42), fg)
        draw_centered_text(draw, "2", 89 * S, 72 * S, font(FONT_BOLD, 24), ac)
    elif kind == "word_count":
        draw_centered_text(draw, "123", cx * S, 48 * S, font(FONT_BOLD, 28), ac)
        draw_centered_text(draw, "ABC", cx * S, 74 * S, font(FONT_BOLD, 20), fg)
    elif kind == "voice":
        draw.rounded_rectangle([60 * S, 28 * S, 84 * S, 64 * S], radius=12 * S, fill=tint(accent, 0.25), outline=ac, width=4 * S)
        draw.arc([50 * S, 42 * S, 94 * S, 76 * S], 0, 180, fill=fg, width=4 * S)
        draw.line([(72 * S, 76 * S), (72 * S, 88 * S)], fill=fg, width=4 * S)
        draw.line([(58 * S, 88 * S), (86 * S, 88 * S)], fill=fg, width=4 * S)
    elif kind == "page_break":
        draw.rounded_rectangle([46 * S, 28 * S, 98 * S, 49 * S], radius=4 * S, outline=fg, width=3 * S)
        draw.rounded_rectangle([46 * S, 67 * S, 98 * S, 88 * S], radius=4 * S, outline=fg, width=3 * S)
        for x in range(42, 102, 12):
            draw.line([(x * S, 58 * S), ((x + 7) * S, 58 * S)], fill=ac, width=4 * S)
    elif kind == "footnote":
        draw_centered_text(draw, "Aa", 64 * S, 56 * S, font(FONT_BOLD, 34), fg)
        draw_centered_text(draw, "1", 92 * S, 42 * S, font(FONT_BOLD, 20), ac)
        draw.line([(46 * S, 80 * S), (98 * S, 80 * S)], fill=ac, width=4 * S)
    elif kind == "quote":
        draw.rounded_rectangle([42 * S, 34 * S, 50 * S, 82 * S], radius=4 * S, fill=ac)
        for y, w in [(40, 42), (55, 34), (70, 40)]:
            draw.rounded_rectangle([60 * S, y * S, (60 + w) * S, (y + 6) * S], radius=3 * S, fill=fg)
    elif kind == "align_left":
        for y, w in zip([38, 51, 64, 77], [56, 36, 52, 30]):
            draw.rounded_rectangle([44 * S, y * S, (44 + w) * S, (y + 6) * S], radius=3 * S, fill=ac if w > 45 else fg)
    elif kind == "align_center":
        for y, w in zip([38, 51, 64, 77], [56, 36, 52, 32]):
            x0 = 72 - w / 2
            draw.rounded_rectangle([x0 * S, y * S, (x0 + w) * S, (y + 6) * S], radius=3 * S, fill=ac if w > 45 else fg)
    elif kind == "align_right":
        for y, w in zip([38, 51, 64, 77], [56, 36, 52, 30]):
            draw.rounded_rectangle([(100 - w) * S, y * S, 100 * S, (y + 6) * S], radius=3 * S, fill=ac if w > 45 else fg)
    elif kind == "align_justify":
        for i, y in enumerate([38, 51, 64, 77]):
            draw.rounded_rectangle([44 * S, y * S, 100 * S, (y + 6) * S], radius=3 * S, fill=ac if i % 2 == 0 else fg)
    elif kind == "bullets":
        for y in [38, 54, 70]:
            draw.ellipse([44 * S, (y - 3) * S, 52 * S, (y + 5) * S], fill=ac)
            draw.rounded_rectangle([60 * S, (y - 2) * S, 100 * S, (y + 4) * S], radius=3 * S, fill=fg)
    elif kind == "numbered":
        for i, y in enumerate([38, 55, 72], start=1):
            draw_centered_text(draw, str(i), 48 * S, y * S, font(FONT_BOLD, 16), ac)
            draw.rounded_rectangle([60 * S, (y - 3) * S, 100 * S, (y + 3) * S], radius=3 * S, fill=fg)
    elif kind == "checklist":
        for i, y in enumerate([38, 56, 74]):
            draw.rounded_rectangle([42 * S, (y - 6) * S, 54 * S, (y + 6) * S], radius=3 * S, fill=ac if i == 0 else None, outline=ac, width=3 * S)
            draw.rounded_rectangle([62 * S, (y - 3) * S, 102 * S, (y + 3) * S], radius=3 * S, fill=fg)
    elif kind == "indent":
        draw_arrow(draw, 40, 58, 58, 58, ac, width=4, head=9)
        for y in [38, 52, 66, 80]:
            draw.rounded_rectangle([66 * S, y * S, 102 * S, (y + 5) * S], radius=2 * S, fill=fg)
    elif kind == "outdent":
        draw_arrow(draw, 58, 58, 40, 58, ac, width=4, head=9)
        for y in [38, 52, 66, 80]:
            draw.rounded_rectangle([66 * S, y * S, 102 * S, (y + 5) * S], radius=2 * S, fill=fg)

    # --- Sheets Fill / Dates / Formulas / Rows / Borders ---
    elif kind == "fill_down":
        draw.rounded_rectangle([46 * S, 30 * S, 98 * S, 48 * S], radius=4 * S, fill=ac)
        draw_arrow(draw, 72, 52, 72, 84, fg, width=5, head=12)
    elif kind == "fill_right":
        draw.rounded_rectangle([38 * S, 36 * S, 56 * S, 80 * S], radius=4 * S, fill=ac)
        draw_arrow(draw, 62, 58, 102, 58, fg, width=5, head=12)
    elif kind == "fill_range":
        draw_sheet_grid(draw, 44, 32, 56, 52, ac, dim=muted)
        draw.rounded_rectangle([50 * S, 46 * S, 94 * S, 70 * S], radius=5 * S, fill=(14, 19, 24, 230), outline=ac, width=2 * S)
        draw_centered_text(draw, "ALL", cx * S, 58 * S, font(FONT_BOLD, 17), fg)
    elif kind == "date":
        draw.rounded_rectangle([44 * S, 34 * S, 100 * S, 84 * S], radius=7 * S, outline=fg, width=3 * S)
        draw.rectangle([44 * S, 34 * S, 100 * S, 48 * S], fill=ac)
        draw.line([(57 * S, 27 * S), (57 * S, 39 * S)], fill=fg, width=4 * S)
        draw.line([(87 * S, 27 * S), (87 * S, 39 * S)], fill=fg, width=4 * S)
        draw_centered_text(draw, "20", cx * S, 66 * S, font(FONT_BOLD, 24), fg)
    elif kind == "time":
        draw.ellipse([44 * S, 30 * S, 100 * S, 86 * S], outline=ac, width=4 * S)
        draw.line([(72 * S, 58 * S), (72 * S, 42 * S)], fill=fg, width=4 * S)
        draw.line([(72 * S, 58 * S), (86 * S, 58 * S)], fill=ac, width=4 * S)
    elif kind == "datetime":
        draw.rounded_rectangle([38 * S, 34 * S, 86 * S, 80 * S], radius=6 * S, outline=fg, width=3 * S)
        draw.rectangle([38 * S, 34 * S, 86 * S, 46 * S], fill=ac)
        draw.ellipse([68 * S, 52 * S, 106 * S, 90 * S], fill=dark, outline=ac, width=4 * S)
        draw.line([(87 * S, 71 * S), (87 * S, 61 * S)], fill=fg, width=3 * S)
        draw.line([(87 * S, 71 * S), (95 * S, 71 * S)], fill=ac, width=3 * S)
    elif kind == "formulas":
        draw_centered_text(draw, "fx", cx * S, 56 * S, font(FONT_BOLD, 46), ac)
    elif kind == "link":
        draw.rounded_rectangle([38 * S, 48 * S, 72 * S, 68 * S], radius=10 * S, outline=fg, width=4 * S)
        draw.rounded_rectangle([72 * S, 48 * S, 106 * S, 68 * S], radius=10 * S, outline=ac, width=4 * S)
        draw.line([(58 * S, 58 * S), (86 * S, 58 * S)], fill=fg, width=4 * S)
    elif kind == "sel_row":
        draw_sheet_grid(draw, 42, 32, 60, 52, muted, dim=muted, hl_row=1, hl_fill=tint(accent, 0.55))
        draw.rectangle([42 * S, 49 * S, 102 * S, 67 * S], outline=fg, width=3 * S)
    elif kind == "sel_col":
        draw_sheet_grid(draw, 42, 32, 60, 52, muted, dim=muted, hl_col=1, hl_fill=tint(accent, 0.55))
        draw.rectangle([62 * S, 32 * S, 82 * S, 84 * S], outline=fg, width=3 * S)
    elif kind == "insert_rc":
        draw_sheet_grid(draw, 38, 32, 48, 52, muted, dim=muted, hl_row=1, hl_fill=tint(accent, 0.40))
        draw_plus_badge(draw, 94, 58, ac)
    elif kind == "delete_rc":
        draw_sheet_grid(draw, 38, 32, 48, 52, muted, dim=muted, hl_row=1, hl_fill=tint(accent, 0.40))
        bx, by, br = 94 * S, 58 * S, 15 * S
        draw.ellipse([bx - br, by - br, bx + br, by + br], fill=ac)
        draw.line([(bx - 7 * S, by), (bx + 7 * S, by)], fill=(255, 255, 255, 255), width=4 * S)
    elif kind == "hide_row":
        draw_sheet_grid(draw, 42, 32, 60, 52, muted, dim=muted, hl_row=1, hl_fill=tint(accent, 0.35))
        draw.line([(38 * S, 78 * S), (106 * S, 38 * S)], fill=ac, width=5 * S)
    elif kind == "hide_col":
        draw_sheet_grid(draw, 42, 32, 60, 52, muted, dim=muted, hl_col=1, hl_fill=tint(accent, 0.35))
        draw.line([(38 * S, 78 * S), (106 * S, 38 * S)], fill=ac, width=5 * S)
    elif kind.startswith("border_"):
        x0, y0, x1, y1 = 44 * S, 30 * S, 100 * S, 86 * S
        draw.rectangle([x0, y0, x1, y1], outline=(55, 70, 84, 255), width=2 * S)
        draw.line([(72 * S, y0), (72 * S, y1)], fill=(55, 70, 84, 255), width=2 * S)
        draw.line([(x0, 58 * S), (x1, 58 * S)], fill=(55, 70, 84, 255), width=2 * S)
        w_hi = 6 * S
        if kind == "border_outer":
            draw.rectangle([x0, y0, x1, y1], outline=ac, width=w_hi)
        elif kind == "border_top":
            draw.line([(x0, y0), (x1, y0)], fill=ac, width=w_hi)
        elif kind == "border_bottom":
            draw.line([(x0, y1), (x1, y1)], fill=ac, width=w_hi)
        elif kind == "border_left":
            draw.line([(x0, y0), (x0, y1)], fill=ac, width=w_hi)
        elif kind == "border_right":
            draw.line([(x1, y0), (x1, y1)], fill=ac, width=w_hi)
        elif kind == "border_clear":
            draw.line([(46 * S, 82 * S), (98 * S, 34 * S)], fill=(244, 63, 94, 255), width=5 * S)

    # --- Slides ---
    elif kind == "new_slide":
        draw.rounded_rectangle([38 * S, 34 * S, 96 * S, 78 * S], radius=7 * S, outline=ac, width=4 * S)
        draw_plus_badge(draw, 94, 74, ac, bg=dark)
    elif kind == "dup_slide":
        draw.rounded_rectangle([38 * S, 30 * S, 86 * S, 66 * S], radius=6 * S, outline=muted, width=3 * S)
        draw.rounded_rectangle([54 * S, 44 * S, 104 * S, 82 * S], radius=6 * S, fill=dark, outline=ac, width=4 * S)
    elif kind == "present":
        draw.polygon([(54 * S, 32 * S), (98 * S, 58 * S), (54 * S, 84 * S)], fill=tint(accent, 0.28), outline=ac)
        draw.line([(54 * S, 32 * S), (98 * S, 58 * S), (54 * S, 84 * S), (54 * S, 32 * S)], fill=ac, width=4 * S)
    elif kind == "present_start":
        draw.line([(46 * S, 34 * S), (46 * S, 82 * S)], fill=fg, width=5 * S)
        draw.polygon([(58 * S, 34 * S), (98 * S, 58 * S), (58 * S, 82 * S)], fill=tint(accent, 0.28), outline=ac)
        draw.line([(58 * S, 34 * S), (98 * S, 58 * S), (58 * S, 82 * S), (58 * S, 34 * S)], fill=ac, width=4 * S)
    elif kind == "group":
        draw.rounded_rectangle([38 * S, 30 * S, 106 * S, 86 * S], radius=8 * S, outline=ac, width=3 * S)
        draw.rounded_rectangle([48 * S, 40 * S, 72 * S, 64 * S], radius=4 * S, fill=tint(accent, 0.3), outline=fg, width=3 * S)
        draw.rounded_rectangle([70 * S, 54 * S, 96 * S, 76 * S], radius=4 * S, fill=dark, outline=fg, width=3 * S)
    elif kind == "ungroup":
        draw.rounded_rectangle([40 * S, 32 * S, 68 * S, 58 * S], radius=5 * S, outline=ac, width=4 * S)
        draw.rounded_rectangle([76 * S, 58 * S, 104 * S, 84 * S], radius=5 * S, outline=fg, width=4 * S)
    elif kind == "bring_front":
        draw.rounded_rectangle([54 * S, 44 * S, 100 * S, 82 * S], radius=6 * S, outline=muted, width=3 * S)
        draw.rounded_rectangle([42 * S, 30 * S, 88 * S, 68 * S], radius=6 * S, fill=tint(accent, 0.3), outline=ac, width=4 * S)
    elif kind == "send_back":
        draw.rounded_rectangle([42 * S, 30 * S, 88 * S, 68 * S], radius=6 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw.rounded_rectangle([54 * S, 44 * S, 100 * S, 82 * S], radius=6 * S, fill=dark, outline=fg, width=3 * S)
    elif kind == "zoom_in":
        draw.ellipse([44 * S, 30 * S, 82 * S, 68 * S], outline=ac, width=4 * S)
        draw.line([(77 * S, 63 * S), (96 * S, 82 * S)], fill=fg, width=6 * S)
        draw.line([(55 * S, 49 * S), (71 * S, 49 * S)], fill=fg, width=4 * S)
        draw.line([(63 * S, 41 * S), (63 * S, 57 * S)], fill=fg, width=4 * S)
    elif kind == "zoom_out":
        draw.ellipse([44 * S, 30 * S, 82 * S, 68 * S], outline=ac, width=4 * S)
        draw.line([(77 * S, 63 * S), (96 * S, 82 * S)], fill=fg, width=6 * S)
        draw.line([(55 * S, 49 * S), (71 * S, 49 * S)], fill=fg, width=4 * S)
    elif kind == "zoom_100":
        draw.rounded_rectangle([38 * S, 38 * S, 106 * S, 78 * S], radius=10 * S, fill=tint(accent, 0.16), outline=ac, width=3 * S)
        draw_centered_text(draw, "100%", cx * S, 58 * S, font(FONT_BOLD, 22), fg)
    elif kind == "exit_show":
        draw.rounded_rectangle([38 * S, 36 * S, 106 * S, 80 * S], radius=10 * S, fill=tint(accent, 0.18), outline=ac, width=4 * S)
        draw_centered_text(draw, "ESC", cx * S, 58 * S, font(FONT_BOLD, 24), fg)

    # --- Gmail ---
    elif kind == "compose":
        draw.rounded_rectangle([42 * S, 32 * S, 96 * S, 84 * S], radius=8 * S, outline=muted, width=3 * S)
        draw.line([(62 * S, 70 * S), (96 * S, 36 * S)], fill=ac, width=7 * S)
        draw.polygon([(54 * S, 78 * S), (60 * S, 64 * S), (68 * S, 72 * S)], fill=fg)
    elif kind == "send":
        pts = [(40 * S, 42 * S), (104 * S, 58 * S), (40 * S, 76 * S), (54 * S, 58 * S)]
        draw.polygon(pts, fill=tint(accent, 0.28), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
    elif kind == "reply":
        draw_arrow(draw, 94, 58, 46, 58, ac, width=6, head=15)
        draw.line([(94 * S, 58 * S), (94 * S, 78 * S)], fill=ac, width=6 * S)
    elif kind == "reply_all":
        draw_arrow(draw, 98, 58, 56, 58, ac, width=5, head=13)
        draw_arrow(draw, 74, 58, 40, 58, fg, width=5, head=13)
    elif kind == "forward":
        draw_arrow(draw, 48, 58, 96, 58, ac, width=6, head=15)
        draw.line([(48 * S, 58 * S), (48 * S, 78 * S)], fill=ac, width=6 * S)
    elif kind == "archive":
        draw.rounded_rectangle([42 * S, 32 * S, 102 * S, 46 * S], radius=4 * S, fill=ac)
        draw.rounded_rectangle([46 * S, 48 * S, 98 * S, 84 * S], radius=5 * S, outline=fg, width=4 * S)
        draw_arrow(draw, 72, 54, 72, 76, ac, width=4, head=9)
    elif kind == "trash":
        draw.line([(44 * S, 38 * S), (100 * S, 38 * S)], fill=ac, width=5 * S)
        draw.rounded_rectangle([60 * S, 29 * S, 84 * S, 38 * S], radius=3 * S, outline=ac, width=3 * S)
        draw.rounded_rectangle([50 * S, 42 * S, 94 * S, 84 * S], radius=5 * S, outline=fg, width=4 * S)
        draw.line([(64 * S, 50 * S), (64 * S, 76 * S)], fill=ac, width=3 * S)
        draw.line([(80 * S, 50 * S), (80 * S, 76 * S)], fill=ac, width=3 * S)
    elif kind == "star":
        pts = []
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            r = 28 if i % 2 == 0 else 12
            pts.append(((72 + r * math.cos(ang)) * S, (58 + r * math.sin(ang)) * S))
        draw.polygon(pts, fill=tint(accent, 0.35), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
    elif kind == "mark_read":
        draw.rounded_rectangle([42 * S, 44 * S, 102 * S, 82 * S], radius=6 * S, outline=fg, width=4 * S)
        draw.line([(44 * S, 46 * S), (72 * S, 28 * S), (100 * S, 46 * S)], fill=ac, width=4 * S)
    elif kind == "mark_unread":
        draw_envelope(draw, 42, 38, 60, 44, fg, ac, fill=tint(accent, 0.22))
        draw.ellipse([88 * S, 30 * S, 106 * S, 48 * S], fill=ac)
    elif kind == "spam":
        pts = [(56 * S, 32 * S), (88 * S, 32 * S), (102 * S, 46 * S), (102 * S, 70 * S), (88 * S, 84 * S), (56 * S, 84 * S), (42 * S, 70 * S), (42 * S, 46 * S)]
        draw.polygon(pts, fill=tint(accent, 0.25), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
        draw_centered_text(draw, "!", cx * S, 58 * S, font(FONT_BOLD, 34), fg)
    elif kind == "mute":
        draw.polygon([(44 * S, 50 * S), (58 * S, 50 * S), (74 * S, 36 * S), (74 * S, 80 * S), (58 * S, 66 * S), (44 * S, 66 * S)], fill=fg)
        draw.line([(82 * S, 48 * S), (100 * S, 68 * S)], fill=ac, width=5 * S)
        draw.line([(100 * S, 48 * S), (82 * S, 68 * S)], fill=ac, width=5 * S)
    elif kind == "label":
        pts = [(42 * S, 42 * S), (84 * S, 42 * S), (102 * S, 58 * S), (84 * S, 74 * S), (42 * S, 74 * S)]
        draw.polygon(pts, fill=tint(accent, 0.22), outline=ac)
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
        draw.ellipse([50 * S, 53 * S, 60 * S, 63 * S], fill=fg)
    elif kind == "move_folder":
        draw.rounded_rectangle([40 * S, 38 * S, 104 * S, 82 * S], radius=7 * S, outline=ac, width=4 * S)
        draw.rounded_rectangle([40 * S, 30 * S, 68 * S, 44 * S], radius=4 * S, fill=ac)
        draw_arrow(draw, 54, 62, 88, 62, fg, width=4, head=10)
    elif kind == "check_box":
        draw.rounded_rectangle([46 * S, 34 * S, 98 * S, 84 * S], radius=9 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw.line([(58 * S, 59 * S), (68 * S, 70 * S), (88 * S, 46 * S)], fill=fg, width=5 * S, joint="curve")

    # --- Comments / Navigation / Generic ---
    elif kind == "comment":
        draw.rounded_rectangle([42 * S, 32 * S, 102 * S, 72 * S], radius=10 * S, outline=ac, width=4 * S)
        draw.polygon([(54 * S, 72 * S), (54 * S, 86 * S), (70 * S, 72 * S)], fill=ac)
        draw.line([(54 * S, 47 * S), (90 * S, 47 * S)], fill=fg, width=3 * S)
        draw.line([(54 * S, 58 * S), (80 * S, 58 * S)], fill=fg, width=3 * S)
    elif kind == "note":
        draw.rounded_rectangle([46 * S, 32 * S, 98 * S, 84 * S], radius=6 * S, outline=ac, width=4 * S)
        draw.polygon([(80 * S, 32 * S), (98 * S, 32 * S), (98 * S, 50 * S)], fill=ac)
        draw.line([(56 * S, 54 * S), (86 * S, 54 * S)], fill=fg, width=3 * S)
        draw.line([(56 * S, 66 * S), (82 * S, 66 * S)], fill=fg, width=3 * S)
    elif kind == "thread":
        draw.rounded_rectangle([38 * S, 30 * S, 86 * S, 62 * S], radius=8 * S, outline=muted, width=3 * S)
        draw.rounded_rectangle([54 * S, 48 * S, 106 * S, 82 * S], radius=8 * S, fill=dark, outline=ac, width=4 * S)
        draw.line([(64 * S, 62 * S), (96 * S, 62 * S)], fill=fg, width=3 * S)
        draw.line([(64 * S, 71 * S), (88 * S, 71 * S)], fill=fg, width=3 * S)
    elif kind == "filter":
        pts = [(42 * S, 34 * S), (102 * S, 34 * S), (79 * S, 60 * S), (79 * S, 84 * S), (65 * S, 77 * S), (65 * S, 60 * S)]
        draw.polygon(pts, outline=ac, fill=tint(accent, 0.28))
        draw.line(pts + [pts[0]], fill=ac, width=4 * S)
    elif kind == "prev_tab":
        draw.rounded_rectangle([40 * S, 38 * S, 104 * S, 78 * S], radius=8 * S, outline=muted, width=3 * S)
        draw_arrow(draw, 86, 58, 56, 58, ac, width=6, head=14)
    elif kind == "next_tab":
        draw.rounded_rectangle([40 * S, 38 * S, 104 * S, 78 * S], radius=8 * S, outline=muted, width=3 * S)
        draw_arrow(draw, 58, 58, 88, 58, ac, width=6, head=14)
    elif kind == "up_arrow":
        draw_arrow(draw, 72, 82, 72, 34, ac, width=6, head=15)
    elif kind == "down_arrow":
        draw_arrow(draw, 72, 34, 72, 82, ac, width=6, head=15)
    elif kind == "new_tab":
        draw.rounded_rectangle([40 * S, 42 * S, 104 * S, 80 * S], radius=8 * S, outline=ac, width=4 * S)
        draw.line([(62 * S, 61 * S), (82 * S, 61 * S)], fill=fg, width=5 * S)
        draw.line([(72 * S, 51 * S), (72 * S, 71 * S)], fill=fg, width=5 * S)
    elif kind == "list_sheets":
        for y in [38, 54, 70]:
            draw.ellipse([44 * S, (y - 3) * S, 52 * S, (y + 5) * S], fill=ac)
            draw.rounded_rectangle([60 * S, (y - 2) * S, 100 * S, (y + 4) * S], radius=3 * S, fill=fg)
    elif kind == "page_next":
        draw.rounded_rectangle([38 * S, 32 * S, 106 * S, 84 * S], radius=12 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw_arrow(draw, 52, 58, 92, 58, fg, width=6, head=15)
    elif kind == "page_prev":
        draw.rounded_rectangle([38 * S, 32 * S, 106 * S, 84 * S], radius=12 * S, fill=tint(accent, 0.22), outline=ac, width=4 * S)
        draw_arrow(draw, 92, 58, 52, 58, fg, width=6, head=15)
    elif kind == "top_sheet":
        draw.line([(46 * S, 34 * S), (98 * S, 34 * S)], fill=ac, width=5 * S)
        draw_arrow(draw, 72, 82, 72, 44, fg, width=5, head=13)
    elif kind == "end_data":
        draw.line([(46 * S, 82 * S), (98 * S, 82 * S)], fill=ac, width=5 * S)
        draw_arrow(draw, 72, 34, 72, 72, fg, width=5, head=13)
    elif kind == "shortcuts":
        draw_centered_text(draw, "?", cx * S, 58 * S, font(FONT_BOLD, 54), ac)
    elif kind == "print":
        draw.rounded_rectangle([42 * S, 46 * S, 102 * S, 74 * S], radius=6 * S, outline=fg, width=4 * S)
        draw.rectangle([52 * S, 32 * S, 92 * S, 46 * S], outline=ac, width=3 * S)
        draw.rectangle([54 * S, 64 * S, 90 * S, 84 * S], fill=dark, outline=ac, width=3 * S)
    elif kind.startswith("badge:"):
        txt = kind[6:]
        f_sz = 34 if len(txt) <= 2 else (24 if len(txt) <= 4 else (19 if len(txt) <= 6 else 16))
        draw.rounded_rectangle([30 * S, 35 * S, 114 * S, 79 * S], radius=10 * S, fill=tint(accent, 0.20), outline=ac, width=3 * S)
        draw_centered_text(draw, txt, cx * S, 57 * S, font(FONT_BOLD, f_sz), fg)
    elif kind.startswith("fn:"):
        txt = kind[3:]
        f_sz = 25 if len(txt) <= 4 else (21 if len(txt) <= 6 else 18)
        draw.rounded_rectangle([28 * S, 36 * S, 116 * S, 78 * S], radius=10 * S, fill=tint(accent, 0.20), outline=ac, width=3 * S)
        draw_centered_text(draw, txt, cx * S, 57 * S, font(FONT_MONO, f_sz), fg)
    else:
        raise ValueError(f"Unknown icon glyph: {kind!r}")


def render_icon(label: str, glyph: str, cat: str) -> Image.Image:
    accent = COLORS[cat]
    img, draw = make_base_tile(accent)
    draw_glyph(draw, glyph, accent)
    draw_label(draw, label)
    return img.resize((144, 144), Image.Resampling.LANCZOS)
