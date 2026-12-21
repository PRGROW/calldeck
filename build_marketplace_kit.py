#!/usr/bin/env python3
"""Generate Elgato Marketplace Maker Console assets for CallDeck.

Outputs exact Maker Console required sizes in marketplace/:
  - app-icon-288x288.png (288x288 PNG)
  - thumbnail-1920x960.png (1920x960 PNG)
  - gallery-1-live-controls-1920x960.png (1920x960 PNG)
  - gallery-2-dials-touchstrip-1920x960.png (1920x960 PNG)
  - gallery-3-six-platforms-1920x960.png (1920x960 PNG)
"""

from pathlib import Path
from PIL import Image, ImageDraw

from build_plugin import LAYOUTS, _make_plugin_icon
from builder.icons import FONT_BOLD, FONT_MONO, draw_centered_text, font, render_icon, tint
from render_demo import (
    render_live_camera,
    render_live_hand,
    render_live_leave,
    render_live_mic,
    render_live_onair,
    render_live_ptt,
)

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "marketplace"
OUT.mkdir(parents=True, exist_ok=True)


def _bg_canvas(w=1920, h=960):
    img = Image.new("RGBA", (w, h), (9, 13, 19, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([34, 34, w - 34, h - 34], radius=32, fill=(14, 20, 29, 255), outline=(36, 50, 68, 255), width=3)
    return img, d


def _paste_rounded(canvas: Image.Image, tile: Image.Image, x: int, y: int, sz: int, rad: int = 18):
    t = tile.resize((sz, sz), Image.Resampling.LANCZOS)
    mask = Image.new("L", (sz, sz), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sz, sz], radius=rad, fill=255)
    canvas.paste(t, (x, y), mask)


def make_thumbnail():
    img, d = _bg_canvas()
    emblem = _make_plugin_icon(230)
    img.paste(emblem, (110, 120), emblem)

    d.text((385, 132), "CallDeck", font=font(FONT_BOLD, 24), fill=(248, 250, 252, 255))
    d.text((388, 256), "Universal Meeting Controller for Stream Deck", font=font(FONT_BOLD, 9.5), fill=(148, 163, 184, 255))
    d.text((388, 314), "Real OS Mic Mute LED  ·  Push-to-Talk  ·  Rotary Dials  ·  ON AIR Timer", font=font(FONT_BOLD, 6.2), fill=(134, 239, 172, 255))

    # Row of 6 giant live CallDeck keys across bottom
    tiles = [
        render_live_mic(False, "TEAMS", "#6366f1"),
        render_live_mic(True, "TEAMS", "#6366f1"),
        render_live_ptt(True, "ZOOM", "#3b82f6"),
        render_live_camera("MEET", "#14b8a6"),
        render_live_onair("14:22", False, "TEAMS"),
        render_live_leave(True, "TEAMS", "#6366f1"),
    ]
    sz, gap = 220, 36
    total = len(tiles) * sz + (len(tiles) - 1) * gap
    sx = (1920 - total) // 2
    sy = 470
    for i, t in enumerate(tiles):
        x = sx + i * (sz + gap)
        d.rounded_rectangle([x - 6, sy - 6, x + sz + 6, sy + sz + 6], radius=26, fill=(7, 10, 14, 255))
        _paste_rounded(img, t, x, sy, sz, 22)

    # Bottom pills
    pills = [
        ("Microsoft Teams", (99, 102, 241)),
        ("Zoom", (59, 130, 246)),
        ("Google Meet", (20, 184, 166)),
        ("Discord", (139, 92, 246)),
        ("Slack Huddles", (236, 72, 153)),
        ("Webex", (16, 185, 129)),
    ]
    pf = font(FONT_BOLD, 5.2)
    widths = [(d.textbbox((0, 0), txt, font=pf)[2] - d.textbbox((0, 0), txt, font=pf)[0]) + 46 for txt, _ in pills]
    tot_w = sum(widths) + 18 * (len(pills) - 1)
    px = (1920 - tot_w) // 2
    py = 785
    for (txt, col), pw in zip(pills, widths):
        d.rounded_rectangle([px, py, px + pw, py + 54], radius=27, fill=tint(col, 0.20, (14, 20, 29)), outline=col + (255,), width=2)
        draw_centered_text(d, txt, px + pw / 2, py + 27, pf, (241, 245, 249, 255))
        px += pw + 18

    img.convert("RGB").save(OUT / "thumbnail-1920x960.png", optimize=True)


def make_gallery_1_xl():
    img, d = _bg_canvas()
    draw_centered_text(d, "Live Red / Green Hardware Mic LED & 32-Key XL Deck", 960, 100, font(FONT_BOLD, 10.5), (244, 248, 252, 255))
    draw_centered_text(d, "Synced directly to Windows Core Audio & macOS Audio — works even when Teams API breaks", 960, 160, font(FONT_BOLD, 5.5), (148, 163, 184, 255))

    preview = Image.open(ROOT / "assets" / "calldeck-xl-preview.png").convert("RGBA")
    scale = min(1680 / preview.width, 690 / preview.height)
    nw, nh = int(preview.width * scale), int(preview.height * scale)
    preview = preview.resize((nw, nh), Image.Resampling.LANCZOS)
    px = (1920 - nw) // 2
    py = 210
    d.rounded_rectangle([px - 4, py - 4, px + nw + 4, py + nh + 4], radius=22, outline=(46, 62, 82, 255), width=3)
    img.paste(preview, (px, py))
    img.convert("RGB").save(OUT / "gallery-1-live-controls-1920x960.png", optimize=True)


def make_gallery_2_plus_dials():
    img, d = _bg_canvas()
    draw_centered_text(d, "Native Stream Deck + Rotary Dials & Touchstrip Meters", 960, 102, font(FONT_BOLD, 10.5), (244, 248, 252, 255))
    draw_centered_text(d, "Twist to adjust live OS Mic Gain & Call Volume (0–100%)  ·  Press dial or tap touchstrip to Mute", 960, 162, font(FONT_BOLD, 5.4), (148, 163, 184, 255))

    # Stream Deck + hardware chassis mockup
    bx0, by0, bx1, by1 = 290, 220, 1630, 885
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=34, fill=(17, 20, 26, 255), outline=(52, 66, 84, 255), width=4)

    # 4x2 LCD Keys
    plus_tiles = [
        render_live_mic(False, "TEAMS", "#6366f1"),
        render_live_ptt(True, "TEAMS", "#6366f1"),
        render_live_camera("TEAMS", "#6366f1"),
        render_live_hand(True, "TEAMS", "#6366f1"),
        render_live_onair("08:45", False, "TEAMS"),
        render_live_leave(False, "TEAMS", "#6366f1"),
        render_icon("You're Muted", "fn:Mute?", "formula"),
        render_icon("More →", "page_next", "nav"),
    ]
    ksz, kgap = 148, 24
    kx0 = (1920 - (4 * ksz + 3 * kgap)) // 2
    ky0 = 258
    for idx, tile in enumerate(plus_tiles):
        c, r = idx % 4, idx // 4
        x = kx0 + c * (ksz + kgap)
        y = ky0 + r * (ksz + kgap)
        d.rounded_rectangle([x - 4, y - 4, x + ksz + 4, y + ksz + 4], radius=18, fill=(6, 8, 11, 255))
        _paste_rounded(img, tile, x, y, ksz, 16)

    # LCD Touchstrip bar (4 segments)
    tx0, ty0, tx1, ty1 = 360, 610, 1560, 745
    d.rounded_rectangle([tx0, ty0, tx1, ty1], radius=16, fill=(10, 14, 20, 255), outline=(44, 58, 76, 255), width=3)
    seg_w = (tx1 - tx0) // 4
    dials = [
        ("MIC · TEAMS", "84%", 0.84, (34, 197, 94)),
        ("CALL AUDIO", "72%", 0.72, (56, 189, 248)),
        ("MUTED · ZOOM", "MUTED", 0.0, (239, 68, 68)),
        ("AUDIO MUTED", "MUTED", 0.0, (245, 158, 11)),
    ]
    for i, (title, val, frac, col) in enumerate(dials):
        sx = tx0 + i * seg_w
        if i > 0:
            d.line([(sx, ty0 + 12), (sx, ty1 - 12)], fill=(30, 41, 59, 255), width=2)
        d.text((sx + 20, ty0 + 16), title, font=font(FONT_BOLD, 4.3), fill=(226, 232, 240, 255))
        d.text((sx + 20, ty0 + 52), val, font=font(FONT_MONO, 6.8), fill=col + (255,))
        # Bar track & fill
        bar_x0, bar_y0, bar_x1, bar_y1 = sx + 20, ty0 + 104, sx + seg_w - 20, ty0 + 120
        d.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y1], radius=8, fill=(30, 41, 59, 255))
        if frac > 0:
            fw = int((bar_x1 - bar_x0) * frac)
            d.rounded_rectangle([bar_x0, bar_y0, bar_x0 + fw, bar_y1], radius=8, fill=col + (255,))

        # Rotary knob circle below touchstrip
        cx = sx + seg_w // 2
        cy = 815
        d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], fill=(24, 30, 39, 255), outline=(71, 85, 105, 255), width=4)
        d.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=(15, 19, 26, 255), outline=col + (180,), width=2)

    img.convert("RGB").save(OUT / "gallery-2-dials-touchstrip-1920x960.png", optimize=True)


def make_gallery_3_platforms():
    img, d = _bg_canvas()
    draw_centered_text(d, "One Plugin Across All 6 Meeting Platforms & 5 Stream Decks", 960, 102, font(FONT_BOLD, 10.0), (244, 248, 252, 255))
    draw_centered_text(d, "100% Local Execution  ·  Zero Browser Extensions  ·  Zero Cloud  ·  Windows 10/11 & macOS 12+", 960, 162, font(FONT_BOLD, 5.2), (148, 163, 184, 255))

    cards = [
        ("Microsoft Teams", (99, 102, 241), ["Real OS mic sync (no API breakage)", "Ignores idle 'Chat |' views", "Camera, Raise Hand & Leave"]),
        ("Zoom",            (59, 130, 246), ["Auto-detects live Zoom Meeting", "Instant Mute, Cam & Hand Raise", "Safe Double-Tap Leave Call"]),
        ("Google Meet",     (20, 184, 166), ["Zero Chrome/Edge extensions", "Detects live call tab codes", "Mute, Cam, Hand & ON AIR"]),
        ("Discord",         (139, 92, 246), ["Hardware Mic & Push-to-Talk", "Works while gaming full-screen", "Instant red/green LED sync"]),
        ("Slack Huddles",   (236, 72, 153), ["Auto-detects active Huddles", "1-tap Mute & Leave Huddle", "Zero workspace OAuth needed"]),
        ("Cisco Webex",     (16, 185, 129), ["Detects Webex meeting windows", "Mute, Camera, Hand & Leave", "Live call duration timer"]),
    ]
    cw, ch, gx, gy = 540, 285, 36, 36
    sx = (1920 - (3 * cw + 2 * gx)) // 2
    sy = 230
    for i, (name, col, bullets) in enumerate(cards):
        c, r = i % 3, i // 3
        x0 = sx + c * (cw + gx)
        y0 = sy + r * (ch + gy)
        d.rounded_rectangle([x0, y0, x0 + cw, y0 + ch], radius=22, fill=(19, 26, 36, 255), outline=col + (255,), width=3)
        d.rounded_rectangle([x0 + 28, y0 + 20, x0 + 130, y0 + 27], radius=4, fill=col + (255,))
        d.text((x0 + 28, y0 + 44), name, font=font(FONT_BOLD, 7.5), fill=(248, 250, 252, 255))
        for j, b in enumerate(bullets):
            d.text((x0 + 32, y0 + 114 + j * 48), f"•  {b}", font=font(FONT_BOLD, 4.7), fill=(203, 213, 225, 255))

    img.convert("RGB").save(OUT / "gallery-3-six-platforms-1920x960.png", optimize=True)


def main():
    _make_plugin_icon(288).save(OUT / "app-icon-288x288.png", optimize=True)
    make_thumbnail()
    make_gallery_1_xl()
    make_gallery_2_plus_dials()
    make_gallery_3_platforms()
    for f in sorted(OUT.glob("*.png")):
        im = Image.open(f)
        print(f"  {f.name}: {im.size[0]}x{im.size[1]} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
