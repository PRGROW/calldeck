#!/usr/bin/env python3
"""Render a crisp animated GIF + static preview of CallDeck XL live key states.

Faithfully reproduces the real CallDeck dark-glass Stream Deck XL layout:
  - Mic Mute toggling LIVE (green) <-> MUTED (red)
  - Hold-to-Speak Push-to-Talk (cyan SPEAKING waves)
  - Raise Hand toggle (amber HAND UP)
  - Safe Double-Tap Leave Call (crimson TAP AGAIN guard)
  - Ticking ON AIR call duration timer
"""

from pathlib import Path
from PIL import Image, ImageDraw

from build_plugin import LAYOUTS
from builder.icons import FONT_BOLD, FONT_MONO, draw_centered_text, font, render_icon, tint

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)


def hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _live_tile_base(accent_hex: str, bg_top_hex="#161c22", bg_bot_hex="#0b0f14", stroke_w=3.2):
    """4x supersampled 144x144 dark-glass tile matching plugin/bin/icons.mjs."""
    sc = 4
    w = 144 * sc
    img = Image.new("RGBA", (w, w), (0, 0, 0, 255))
    top = hex_rgb(bg_top_hex)
    bot = hex_rgb(bg_bot_hex)
    px = img.load()
    for y in range(w):
        t = y / (w - 1)
        c = (
            int(top[0] * (1 - t) + bot[0] * t),
            int(top[1] * (1 - t) + bot[1] * t),
            int(top[2] * (1 - t) + bot[2] * t),
            255,
        )
        for x in range(w):
            px[x, y] = c

    d = ImageDraw.Draw(img)
    acc = hex_rgb(accent_hex) + (255,)
    d.rounded_rectangle([5 * sc, 5 * sc, 139 * sc, 139 * sc], radius=16 * sc, outline=acc, width=int(stroke_w * sc))
    d.rounded_rectangle([44 * sc, 11 * sc, 100 * sc, 16 * sc], radius=3 * sc, fill=acc)
    return img, d, sc


def _draw_app_badge(d, sc, text="TEAMS", color_hex="#6366f1", y=21):
    col = hex_rgb(color_hex)
    d.rounded_rectangle(
        [34 * sc, y * sc, 110 * sc, (y + 20) * sc],
        radius=10 * sc,
        fill=(17, 24, 33, 255),
        outline=col + (220,),
        width=max(2, int(1.6 * sc)),
    )
    draw_centered_text(d, text, 72 * sc, (y + 10) * sc, font(FONT_BOLD, 10.5), col + (255,))


def render_live_mic(muted: bool, app_short="TEAMS", app_color="#6366f1") -> Image.Image:
    accent = "#ef4444" if muted else "#22c55e"
    bg_top = "#2c1115" if muted else "#0f2419"
    bg_bot = "#14080a" if muted else "#09120d"
    img, d, sc = _live_tile_base(accent, bg_top, bg_bot, 3.5)
    acc = hex_rgb(accent)
    _draw_app_badge(d, sc, app_short, app_color, 21)

    fill_col = None if muted else tint(acc, 0.25, (15, 36, 25))
    d.rounded_rectangle([61 * sc, 48 * sc, 83 * sc, 82 * sc], radius=11 * sc, fill=fill_col, outline=acc + (255,), width=int(3.5 * sc))
    d.arc([51 * sc, 56 * sc, 93 * sc, 85 * sc], start=0, end=180, fill=acc + (255,), width=int(3.5 * sc))
    d.line([(72 * sc, 84 * sc), (72 * sc, 96 * sc)], fill=acc + (255,), width=int(3.5 * sc))
    d.line([(60 * sc, 96 * sc), (84 * sc, 96 * sc)], fill=acc + (255,), width=int(3.5 * sc))
    if muted:
        d.line([(46 * sc, 48 * sc), (98 * sc, 96 * sc)], fill=(255, 92, 92, 255), width=int(5.2 * sc))

    txt_col = (252, 165, 165, 255) if muted else (134, 239, 172, 255)
    draw_centered_text(d, "MUTED" if muted else "LIVE", 72 * sc, 118 * sc, font(FONT_BOLD, 16.5), txt_col)
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def render_live_ptt(speaking: bool, app_short="TEAMS", app_color="#6366f1") -> Image.Image:
    accent = "#06b6d4" if speaking else "#64748b"
    bg_top = "#0d2830" if speaking else "#161c22"
    bg_bot = "#071418" if speaking else "#0c1015"
    img, d, sc = _live_tile_base(accent, bg_top, bg_bot, 3.6 if speaking else 2.5)
    acc = hex_rgb(accent)
    _draw_app_badge(d, sc, app_short, app_color, 21)

    if speaking:
        d.arc([31 * sc, 56 * sc, 53 * sc, 90 * sc], start=130, end=230, fill=(34, 211, 238, 255), width=int(3.4 * sc))
        d.arc([91 * sc, 56 * sc, 113 * sc, 90 * sc], start=310, end=410, fill=(34, 211, 238, 255), width=int(3.4 * sc))

    fill_col = tint(acc, 0.28, (13, 40, 48)) if speaking else None
    d.rounded_rectangle([61 * sc, 49 * sc, 83 * sc, 81 * sc], radius=11 * sc, fill=fill_col, outline=acc + (255,), width=int(3.4 * sc))
    d.arc([51 * sc, 56 * sc, 93 * sc, 84 * sc], start=0, end=180, fill=acc + (255,), width=int(3.4 * sc))
    d.line([(72 * sc, 84 * sc), (72 * sc, 95 * sc)], fill=acc + (255,), width=int(3.4 * sc))

    txt_col = (103, 232, 249, 255) if speaking else (203, 213, 225, 255)
    draw_centered_text(d, "SPEAKING" if speaking else "HOLD PTT", 72 * sc, 118 * sc, font(FONT_BOLD, 14.5), txt_col)
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def render_live_camera(app_short="TEAMS", app_color="#6366f1") -> Image.Image:
    img, d, sc = _live_tile_base(app_color, "#161c22", "#0b0f14", 2.6)
    acc = hex_rgb(app_color)
    _draw_app_badge(d, sc, app_short, app_color, 21)
    d.rounded_rectangle([38 * sc, 54 * sc, 84 * sc, 90 * sc], radius=8 * sc, fill=tint(acc, 0.18, (22, 28, 34)), outline=acc + (255,), width=int(3.4 * sc))
    d.polygon([(86 * sc, 65 * sc), (106 * sc, 55 * sc), (106 * sc, 89 * sc), (86 * sc, 79 * sc)], fill=tint(acc, 0.28, (22, 28, 34)), outline=acc + (255,))
    d.ellipse([48 * sc, 62 * sc, 56 * sc, 70 * sc], fill=acc + (255,))
    draw_centered_text(d, "CAMERA", 72 * sc, 118 * sc, font(FONT_BOLD, 14.5), (241, 245, 249, 255))
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def render_live_hand(raised: bool, app_short="TEAMS", app_color="#6366f1") -> Image.Image:
    accent = "#f59e0b" if raised else "#fbbf24"
    bg_top = "#2e220b" if raised else "#161c22"
    img, d, sc = _live_tile_base(accent, bg_top, "#0b0f14", 3.5 if raised else 2.5)
    acc = hex_rgb(accent)
    _draw_app_badge(d, sc, app_short, app_color, 21)
    # Clean raised hand glyph
    palm_fill = tint(acc, 0.32, (46, 34, 11)) if raised else tint(acc, 0.14, (22, 28, 34))
    d.rounded_rectangle([54 * sc, 64 * sc, 88 * sc, 96 * sc], radius=11 * sc, fill=palm_fill, outline=acc + (255,), width=int(3.2 * sc))
    for fx, top_y in ((58, 52), (66, 47), (74, 49), (82, 54)):
        d.line([(fx * sc, top_y * sc), (fx * sc, 68 * sc)], fill=acc + (255,), width=int(4.2 * sc))
    txt_col = (253, 230, 138, 255) if raised else (226, 232, 240, 255)
    draw_centered_text(d, "HAND UP" if raised else "RAISE HAND", 72 * sc, 118 * sc, font(FONT_BOLD, 13.5), txt_col)
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def render_live_leave(armed: bool, app_short="TEAMS", app_color="#6366f1") -> Image.Image:
    accent = "#ff3b3b" if armed else "#f43f5e"
    bg_top = "#3d0d12" if armed else "#221014"
    bg_bot = "#1a0507" if armed else "#0e080a"
    img, d, sc = _live_tile_base(accent, bg_top, bg_bot, 4.0 if armed else 2.6)
    acc = hex_rgb(accent)
    _draw_app_badge(d, sc, app_short, app_color, 21)
    d.arc([38 * sc, 60 * sc, 106 * sc, 106 * sc], start=200, end=340, fill=acc + (255,), width=int(8 * sc))
    d.rounded_rectangle([36 * sc, 72 * sc, 52 * sc, 86 * sc], radius=5 * sc, fill=acc + (255,))
    d.rounded_rectangle([92 * sc, 72 * sc, 108 * sc, 86 * sc], radius=5 * sc, fill=acc + (255,))
    txt_col = (254, 202, 202, 255) if armed else (253, 164, 175, 255)
    draw_centered_text(d, "TAP AGAIN" if armed else "LEAVE CALL", 72 * sc, 118 * sc, font(FONT_BOLD, 13.8), txt_col)
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def render_live_onair(elapsed: str, muted: bool, app_short="TEAMS") -> Image.Image:
    img, d, sc = _live_tile_base("#ef4444", "#2b1014", "#120709", 3.5)
    d.rounded_rectangle([30 * sc, 23 * sc, 114 * sc, 46 * sc], radius=11 * sc, fill=(69, 10, 10, 255), outline=(239, 68, 68, 255), width=int(1.8 * sc))
    d.ellipse([39 * sc, 30 * sc, 48 * sc, 39 * sc], fill=(255, 77, 77, 255))
    draw_centered_text(d, "ON AIR", 79 * sc, 34.5 * sc, font(FONT_BOLD, 11.5), (252, 165, 165, 255))
    draw_centered_text(d, elapsed, 72 * sc, 80 * sc, font(FONT_MONO, 24), (248, 250, 252, 255))
    sub = f"{app_short} · MUTE" if muted else f"{app_short} · LIVE"
    sub_col = (248, 113, 113, 255) if muted else (134, 239, 172, 255)
    draw_centered_text(d, sub, 72 * sc, 118 * sc, font(FONT_BOLD, 12.2), sub_col)
    return img.resize((144, 144), Image.Resampling.LANCZOS)


def build_deck_frame(
    static_tiles,
    *,
    muted: bool,
    speaking: bool,
    hand_raised: bool,
    leave_armed: bool,
    elapsed: str,
    app_short: str,
    app_color: str,
    caption: str,
    badge_text: str,
    badge_color: tuple,
) -> Image.Image:
    """Compose a sleek hardware-bezel Stream Deck XL frame (1080x660)."""
    tile_sz = 112
    gap = 12
    cols, rows = 8, 4
    grid_w = cols * tile_sz + (cols - 1) * gap
    grid_h = rows * tile_sz + (rows - 1) * gap

    bezel_pad_x = 34
    bezel_pad_y = 26
    header_h = 88
    footer_h = 44

    W = grid_w + bezel_pad_x * 2 + 48
    H = header_h + grid_h + bezel_pad_y * 2 + footer_h
    canvas = Image.new("RGBA", (W, H), (9, 12, 17, 255))
    d = ImageDraw.Draw(canvas)

    # Top title & dynamic state pill
    d.text((34, 22), "CallDeck", font=font(FONT_BOLD, 9.5), fill=(244, 248, 252, 255))
    d.text((222, 31), "Free Open-Source Universal Meeting Controller", font=font(FONT_BOLD, 4.4), fill=(148, 163, 184, 255))

    # Dynamic live status pill top-right
    pf = font(FONT_BOLD, 4.2)
    bb = d.textbbox((0, 0), badge_text, font=pf)
    pw = (bb[2] - bb[0]) + 34
    ph = 36
    px0 = W - 34 - pw
    py0 = 26
    d.rounded_rectangle([px0, py0, px0 + pw, py0 + ph], radius=18, fill=tint(badge_color, 0.24, (14, 19, 26)), outline=badge_color + (255,), width=2)
    draw_centered_text(d, badge_text, px0 + pw / 2, py0 + ph / 2, pf, (244, 248, 252, 255))

    # Matte Stream Deck XL hardware bezel
    bx0, by0 = 24, header_h
    bx1, by1 = W - 24, header_h + grid_h + bezel_pad_y * 2
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=26, fill=(17, 20, 25, 255), outline=(46, 54, 66, 255), width=3)
    d.rounded_rectangle([bx0 + 6, by0 + 6, bx1 - 6, by1 - 6], radius=21, outline=(28, 33, 41, 255), width=2)

    live_row = {
        0: render_live_mic(muted, app_short, app_color),
        1: render_live_ptt(speaking, app_short, app_color),
        2: render_live_camera(app_short, app_color),
        3: render_live_hand(hand_raised, app_short, app_color),
        4: render_live_onair(elapsed, muted, app_short),
        5: render_live_leave(leave_armed, app_short, app_color),
    }

    gx0 = bx0 + bezel_pad_x
    gy0 = by0 + bezel_pad_y
    for idx in range(32):
        c = idx % cols
        r = idx // cols
        x = gx0 + c * (tile_sz + gap)
        y = gy0 + r * (tile_sz + gap)

        # Recessed key well shadow
        d.rounded_rectangle([x - 2, y - 2, x + tile_sz + 2, y + tile_sz + 2], radius=14, fill=(6, 8, 11, 255))
        tile = live_row.get(idx, static_tiles[idx]).resize((tile_sz, tile_sz), Image.Resampling.LANCZOS)

        # Rounded key mask
        mask = Image.new("L", (tile_sz, tile_sz), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tile_sz, tile_sz], radius=13, fill=255)
        canvas.paste(tile, (x, y), mask)

    # Bottom caption strip
    draw_centered_text(d, caption, W / 2, H - 22, font(FONT_BOLD, 4.1), (203, 213, 225, 255))
    return canvas


def main():
    _, specs = LAYOUTS["xl"][0]
    static_tiles = [render_icon(s.label, s.glyph, s.cat) for s in specs]

    scenarios = [
        dict(
            muted=False, speaking=False, hand_raised=False, leave_armed=False,
            elapsed="04:12", app_short="TEAMS", app_color="#6366f1",
            badge_text="MIC LIVE · TEAMS", badge_color=(34, 197, 94),
            caption="Real OS Hardware Mic Sync — GREEN = LIVE (even when Teams API breaks!)",
            duration=1800,
        ),
        dict(
            muted=True, speaking=False, hand_raised=False, leave_armed=False,
            elapsed="04:13", app_short="TEAMS", app_color="#6366f1",
            badge_text="MIC MUTED · TEAMS", badge_color=(239, 68, 68),
            caption="1-Tap Hardware Mute — Instant RED LED synced directly to Windows/macOS Audio",
            duration=1800,
        ),
        dict(
            muted=False, speaking=True, hand_raised=False, leave_armed=False,
            elapsed="04:14", app_short="ZOOM", app_color="#3b82f6",
            badge_text="HOLD PUSH-TO-TALK · ZOOM", badge_color=(6, 182, 212),
            caption="Hold Push-to-Talk to speak live — release to auto-mute across Teams, Zoom & Meet",
            duration=1800,
        ),
        dict(
            muted=True, speaking=False, hand_raised=True, leave_armed=False,
            elapsed="04:15", app_short="MEET", app_color="#14b8a6",
            badge_text="HAND RAISED · MEET", badge_color=(245, 158, 11),
            caption="Auto-detects Teams, Zoom, Google Meet, Discord, Slack Huddles & Webex locally",
            duration=1800,
        ),
        dict(
            muted=True, speaking=False, hand_raised=False, leave_armed=True,
            elapsed="04:16", app_short="TEAMS", app_color="#6366f1",
            badge_text="SAFE LEAVE ARMED (3s)", badge_color=(239, 68, 68),
            caption="Safe Double-Tap Leave Call Guard — prevents accidental mid-meeting hang-ups",
            duration=1900,
        ),
    ]

    frames = []
    durations = []
    for sc in scenarios:
        dur = sc.pop("duration")
        frames.append(build_deck_frame(static_tiles, **sc).convert("RGB"))
        durations.append(dur)

    # Save crisp static PNG (split hero showing Muted state) and looping GIF
    frames[1].save(ASSETS / "calldeck-xl-preview.png", optimize=True)
    pal_frames = [f.quantize(colors=256, method=Image.Quantize.MEDIANCUT) for f in frames]
    gif_path = ASSETS / "calldeck-demo.gif"
    pal_frames[0].save(
        gif_path,
        save_all=True,
        append_images=pal_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Rendered {gif_path} ({gif_path.stat().st_size:,} bytes, {len(frames)} frames)")
    print(f"Rendered {ASSETS / 'calldeck-xl-preview.png'}")


if __name__ == "__main__":
    main()
