#!/usr/bin/env python3
"""Build script & packager for CallDeck (io.github.prgrow.calldeck.sdPlugin).

Generates:
  1. Plugin, category, sidebar action, and default key PNG icons (1x & @2x) in plugin/imgs/
  2. 10 Stream Deck v2.0 profiles (XL, MK2, Plus, Neo, Mini x Windows & macOS) in plugin/profiles/
  3. plugin/bin/call-bridge.exe (compiled from src/CallBridge.cs via csc.exe on Windows)
  4. dist/CallDeck.streamDeckPlugin (ready-to-install Stream Deck plugin archive)
  5. assets/calldeck-banner.png (README hero graphic)
"""

from dataclasses import dataclass
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Dict, List, Optional, Tuple
import uuid
import zipfile
from PIL import Image, ImageDraw

from builder.icons import COLORS, FONT_BOLD, draw_centered_text, font, render_icon, tint
from builder.keycodes import EMPTY_HOTKEY, parse_combo

ROOT = Path(__file__).resolve().parent
PLUGIN_DIR = ROOT / "plugin"
DIST_DIR = ROOT / "dist"
ASSETS_DIR = ROOT / "assets"

PLUGIN_UUID = "io.github.prgrow.calldeck"
PLUGIN_VERSION = "1.2.1.0"

DEVICES = {
    "xl":   {"name": "XL",   "full_name": "Stream Deck XL",   "model": "20GAT9901", "type": 2, "cols": 8, "rows": 4},
    "mk2":  {"name": "MK2",  "full_name": "Stream Deck MK.2", "model": "20GBA9901", "type": 0, "cols": 5, "rows": 3},
    "plus": {"name": "Plus", "full_name": "Stream Deck +",    "model": "20GBD9901", "type": 7, "cols": 4, "rows": 2},
    "neo":  {"name": "Neo",  "full_name": "Stream Deck Neo",  "model": "20GBJ9901", "type": 9, "cols": 4, "rows": 2},
    "mini": {"name": "Mini", "full_name": "Stream Deck Mini", "model": "20GAI9901", "type": 1, "cols": 3, "rows": 2},
}

OS_TARGETS = {
    "windows": "Windows",
    "macos": "macOS",
}

NAMESPACE_UUID = uuid.UUID("a2d57c14-9b30-4f7c-8e61-42a9d1035f88")
SD_V2_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTVW"


def det_uuid(seed: str) -> str:
    return str(uuid.uuid5(NAMESPACE_UUID, seed)).lower()


def sd_v2_folder_id(uuid_str: str) -> str:
    """Encode a UUID into Stream Deck v2.0 Base32 subfolder ID (26 chars + 'Z')."""
    raw = uuid.UUID(uuid_str).bytes
    val = int.from_bytes(raw, "big") << 2
    return "".join(SD_V2_ALPHABET[(val >> (5 * (25 - i))) & 31] for i in range(26)) + "Z"


# ---------------------------------------------------------------------------
# Key Specifications for Bundled CallDeck Profiles
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class KeySpec:
    key_id: str
    label: str
    glyph: str
    cat: str
    action: dict


def live_action(action_suffix: str, display_name: str) -> dict:
    return {"type": "calldeck", "uuid": f"{PLUGIN_UUID}.{action_suffix}", "name": display_name}


def web(url: str) -> dict:
    return {"type": "website", "url": url}


def txt(snippet: str) -> dict:
    return {"type": "text", "text": snippet}


def hk(combo: str, *, mac: Optional[str] = None) -> dict:
    return {"type": "hotkey", "win": combo, "mac": mac if mac is not None else combo}


def page_nav(direction: str, label: str) -> KeySpec:
    glyph = "page_next" if direction == "next" else "page_prev"
    return KeySpec(f"page_{direction}", label, glyph, "nav", {"type": "page", "dir": direction})


KEYS: Dict[str, KeySpec] = {
    s.key_id: s
    for s in [
        # 6 Live CallDeck Plugin Actions
        KeySpec("mic",         "Mic Mute",     "voice",       "sheets",  live_action("mic-toggle",    "Universal Mic Mute")),
        KeySpec("ptt",         "Push Talk",    "voice",       "text",    live_action("ptt",           "Push-to-Talk")),
        KeySpec("camera",      "Camera",       "camera",      "cal",     live_action("camera-toggle", "Universal Camera")),
        KeySpec("hand",        "Raise Hand",   "hand",        "paste",   live_action("hand-toggle",   "Universal Raise Hand")),
        KeySpec("on_air",      "ON AIR",       "time",        "danger",  live_action("call-status",   "ON AIR Status & Timer")),
        KeySpec("leave",       "Leave Call",   "hangup",      "danger",  live_action("leave-call",    "Safe Leave Call")),

        # Quick Meeting Launchers
        KeySpec("new_meet",    "New Meet",     "meet_new",    "meet",    web("https://meet.new")),
        KeySpec("calendar",    "Calendar",     "date",        "cal",     web("https://calendar.google.com")),
        KeySpec("teams_web",   "Teams",        "people",      "indigo",  web("https://teams.microsoft.com")),
        KeySpec("zoom_web",    "Zoom",         "camera",      "blue",    web("https://zoom.us/join")),
        KeySpec("meet_web",    "Google Meet",  "camera",      "meet",    web("https://meet.google.com")),
        KeySpec("discord_web", "Discord",      "comment",     "hub",     web("https://discord.com/channels/@me")),
        KeySpec("slack_web",   "Slack",        "thread",      "formula", web("https://app.slack.com")),
        KeySpec("webex_web",   "Webex",        "camera",      "drive",   web("https://web.webex.com")),
        KeySpec("new_notes",   "New Notes",    "new_doc",     "docs",    web("https://docs.new")),
        KeySpec("gmail",       "Gmail",        "gmail_home",  "gmail",   web("https://mail.google.com")),

        # Live Call Chat Snippets
        KeySpec("chat_onesec", "One Sec",      "fn:1 sec",    "formula", txt("One second — right with you!")),
        KeySpec("chat_muted",  "You're Muted", "fn:Mute?",    "formula", txt("Heads up, I think you're muted!")),
        KeySpec("chat_audio",  "Can Hear?",    "fn:Audio",    "formula", txt("Can everyone hear me okay?")),
        KeySpec("chat_brb",    "BRB 2m",       "fn:BRB",      "formula", txt("BRB in 2 minutes!")),
        KeySpec("chat_good",   "Sounds Good",  "fn:Good!",    "formula", txt("Sounds good to me!")),
        KeySpec("chat_share",  "Sharing Now",  "fn:Share",    "formula", txt("Sharing my screen now.")),
        KeySpec("chat_great",  "Great Point",  "fn:+1",       "formula", txt("Great point — agreed!")),
        KeySpec("chat_thanks", "Thanks All",   "fn:Ty!",      "formula", txt("Thanks everyone, have a great day!")),

        # Meeting Notes Helpers
        KeySpec("nt_agenda",   "Agenda",       "fn:Agnd",     "border",  txt("Agenda:\n- ")),
        KeySpec("nt_action",   "Action Item",  "fn:Act:",     "border",  txt("Action Item: ")),
        KeySpec("nt_decision", "Decision",     "fn:Dec:",     "border",  txt("Decision: ")),
        KeySpec("nt_followup", "Follow-up",    "fn:F/U:",     "border",  txt("Follow-up: ")),
        KeySpec("nt_next",     "Next Steps",   "fn:Next",     "border",  txt("Next Steps:\n1. ")),
        KeySpec("copy",        "Copy",         "copy",        "paste",   hk("Primary+C")),
        KeySpec("paste",       "Paste",        "paste",       "paste",   hk("Primary+V")),
        KeySpec("paste_plain", "Paste Plain",  "paste_plain", "paste",   hk("Primary+Shift+V")),
    ]
}


def _resolve(items: List) -> List[KeySpec]:
    return [x if isinstance(x, KeySpec) else KEYS[x] for x in items]


LAYOUTS: Dict[str, List[Tuple[str, List[KeySpec]]]] = {
    "xl": [
        ("Call Control Deck", _resolve([
            "mic", "ptt", "camera", "hand", "on_air", "leave", "new_meet", "calendar",
            "teams_web", "zoom_web", "meet_web", "discord_web", "slack_web", "webex_web", "new_notes", "gmail",
            "chat_onesec", "chat_muted", "chat_audio", "chat_brb", "chat_good", "chat_share", "chat_great", "chat_thanks",
            "nt_agenda", "nt_action", "nt_decision", "nt_followup", "nt_next", "copy", "paste", "paste_plain",
        ])),
    ],
    "mk2": [
        ("Live Call Controls", _resolve([
            "mic", "ptt", "camera", "hand", "on_air",
            "leave", "chat_muted", "chat_onesec", "chat_good", "chat_thanks",
            "new_meet", "teams_web", "zoom_web", "new_notes", page_nav("next", "Chat →"),
        ])),
        ("Quick Chat & Notes", _resolve([
            "chat_audio", "chat_brb", "chat_share", "chat_great", "calendar",
            "nt_agenda", "nt_action", "nt_decision", "nt_followup", "nt_next",
            "discord_web", "slack_web", "webex_web", "copy", page_nav("previous", "← Call"),
        ])),
    ],
    "plus": [
        ("Live Call", _resolve([
            "mic", "ptt", "camera", "hand",
            "on_air", "leave", "chat_muted", page_nav("next", "More →"),
        ])),
        ("Chat & Launch", _resolve([
            "chat_onesec", "chat_brb", "chat_good", "chat_thanks",
            "new_meet", "teams_web", "new_notes", page_nav("previous", "← Call"),
        ])),
    ],
    "mini": [
        ("Live Call", _resolve([
            "mic", "ptt", "camera",
            "on_air", "leave", page_nav("next", "More →"),
        ])),
        ("Extras", _resolve([
            "hand", "chat_muted", "chat_onesec",
            "chat_good", "new_meet", page_nav("previous", "← Call"),
        ])),
    ],
}
LAYOUTS["neo"] = LAYOUTS["plus"]


# ---------------------------------------------------------------------------
# 1. Plugin & Action Icons
# ---------------------------------------------------------------------------
def _make_plugin_icon(size: int) -> Image.Image:
    """Render dark-glass CallDeck emblem (glowing live mic + ON AIR signal arcs)."""
    sc = 4
    w = size * sc
    img = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    pad = int(w * 0.04)
    rad = int(w * 0.18)
    d.rounded_rectangle([pad, pad, w - pad, w - pad], radius=rad, fill=(16, 22, 30, 255), outline=(44, 64, 82, 255), width=max(2, w // 44))

    # Top glowing status bar (emerald -> crimson split)
    d.rounded_rectangle([int(w * 0.28), int(w * 0.11), int(w * 0.49), int(w * 0.145)], radius=max(2, w // 90), fill=(34, 197, 94, 255))
    d.rounded_rectangle([int(w * 0.51), int(w * 0.11), int(w * 0.72), int(w * 0.145)], radius=max(2, w // 90), fill=(239, 68, 68, 255))

    cx, cy = w // 2, int(w * 0.52)
    sw = max(3, w // 28)

    # Outer live signal arcs
    ar = int(w * 0.32)
    d.arc([cx - ar, cy - ar, cx + ar, cy + ar], start=145, end=215, fill=(34, 197, 94, 255), width=sw)
    d.arc([cx - ar, cy - ar, cx + ar, cy + ar], start=325, end=395, fill=(34, 197, 94, 255), width=sw)

    # Mic capsule
    mw, mh = int(w * 0.19), int(w * 0.30)
    mx0, my0 = cx - mw // 2, int(w * 0.28)
    d.rounded_rectangle([mx0, my0, mx0 + mw, my0 + mh], radius=mw // 2, fill=tint((34, 197, 94), 0.28, (16, 22, 28)), outline=(34, 197, 94, 255), width=sw)

    # Mic cradle arc + stand
    cr = int(w * 0.175)
    d.arc([cx - cr, my0 + int(mh * 0.38), cx + cr, my0 + mh + int(w * 0.08)], start=0, end=180, fill=(244, 248, 252, 255), width=sw)
    stand_top = my0 + mh + int(w * 0.08)
    stand_bot = int(w * 0.79)
    d.line([(cx, stand_top), (cx, stand_bot)], fill=(244, 248, 252, 255), width=sw)
    d.line([(cx - int(w * 0.12), stand_bot), (cx + int(w * 0.12), stand_bot)], fill=(244, 248, 252, 255), width=sw)

    # Live red ON AIR indicator dot top-right
    dr = int(w * 0.065)
    dx, dy = int(w * 0.77), int(w * 0.25)
    d.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=(239, 68, 68, 255))

    return img.resize((size, size), Image.Resampling.LANCZOS)


def _make_mono_icon(size: int, kind: str) -> Image.Image:
    """Render pure white (#FFFFFF) monochrome Stream Deck sidebar icons (Marketplace compliant)."""
    sc = 4
    w = size * sc
    img = Image.new("RGBA", (w, w), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fg = (255, 255, 255, 255)
    sw = max(2, w // 11)
    cx, cy = w // 2, w // 2

    if kind in ("category", "mic"):
        mw, mh = int(w * 0.30), int(w * 0.44)
        d.rounded_rectangle([cx - mw // 2, int(w * 0.14), cx + mw // 2, int(w * 0.14) + mh], radius=mw // 2, outline=fg, width=sw)
        cr = int(w * 0.26)
        d.arc([cx - cr, int(w * 0.34), cx + cr, int(w * 0.74)], start=0, end=180, fill=fg, width=sw)
        d.line([(cx, int(w * 0.74)), (cx, int(w * 0.88))], fill=fg, width=sw)
        d.line([(cx - int(w * 0.16), int(w * 0.88)), (cx + int(w * 0.16), int(w * 0.88))], fill=fg, width=sw)
        if kind == "category":
            dr = max(3, w // 10)
            d.ellipse([int(w * 0.78) - dr, int(w * 0.22) - dr, int(w * 0.78) + dr, int(w * 0.22) + dr], fill=fg)
    elif kind == "ptt":
        r = int(w * 0.34)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fg, width=sw)
        ir = int(w * 0.14)
        d.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=fg)
    elif kind == "camera":
        d.rounded_rectangle([int(w * 0.12), int(w * 0.28), int(w * 0.64), int(w * 0.72)], radius=max(2, w // 12), outline=fg, width=sw)
        d.polygon([(int(w * 0.68), cy), (int(w * 0.88), int(w * 0.32)), (int(w * 0.88), int(w * 0.68))], fill=fg)
    elif kind == "hand":
        d.rounded_rectangle([int(w * 0.28), int(w * 0.44), int(w * 0.72), int(w * 0.82)], radius=max(2, w // 10), outline=fg, width=sw)
        for fx in (0.34, 0.46, 0.58, 0.68):
            d.line([(int(w * fx), int(w * 0.18)), (int(w * fx), int(w * 0.46))], fill=fg, width=sw)
    elif kind == "leave":
        d.arc([int(w * 0.14), int(w * 0.38), int(w * 0.86), int(w * 0.90)], start=200, end=340, fill=fg, width=max(3, w // 8))
    elif kind == "status":
        r = int(w * 0.34)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=fg, width=sw)
        ir = int(w * 0.15)
        d.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=fg)
    elif kind == "dial-mic":
        r = int(w * 0.36)
        d.arc([cx - r, cy - r, cx + r, cy + r], start=135, end=405, fill=fg, width=sw)
        d.line([(cx, cy), (cx + int(r * 0.65), cy - int(r * 0.45))], fill=fg, width=sw)
        ir = max(3, w // 12)
        d.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=fg)
    elif kind == "dial-spk":
        d.polygon([(int(w * 0.14), int(w * 0.38)), (int(w * 0.34), int(w * 0.38)), (int(w * 0.56), int(w * 0.18)), (int(w * 0.56), int(w * 0.82)), (int(w * 0.34), int(w * 0.62)), (int(w * 0.14), int(w * 0.62))], outline=fg, width=sw)
        d.arc([int(w * 0.54), int(w * 0.30), int(w * 0.80), int(w * 0.70)], start=305, end=415, fill=fg, width=sw)
        d.arc([int(w * 0.60), int(w * 0.18), int(w * 0.92), int(w * 0.82)], start=305, end=415, fill=fg, width=sw)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def generate_plugin_icons() -> None:
    imgs_dir = PLUGIN_DIR / "imgs"
    imgs_dir.mkdir(parents=True, exist_ok=True)

    _make_plugin_icon(256).save(imgs_dir / "plugin-icon.png", optimize=True)
    _make_plugin_icon(512).save(imgs_dir / "plugin-icon@2x.png", optimize=True)

    _make_mono_icon(28, "category").save(imgs_dir / "category.png", optimize=True)
    _make_mono_icon(56, "category").save(imgs_dir / "category@2x.png", optimize=True)

    for suffix in ("mic", "ptt", "camera", "hand", "leave", "status", "dial-mic", "dial-spk"):
        _make_mono_icon(20, suffix).save(imgs_dir / f"action-{suffix}.png", optimize=True)
        _make_mono_icon(40, suffix).save(imgs_dir / f"action-{suffix}@2x.png", optimize=True)

    key_defaults = {
        "mic":      ("Mic Mute",   "voice",  "sheets"),
        "ptt":      ("Push Talk",  "voice",  "text"),
        "camera":   ("Camera",     "camera", "cal"),
        "hand":     ("Raise Hand", "hand",   "paste"),
        "leave":    ("Leave Call", "hangup", "danger"),
        "status":   ("ON AIR",     "time",   "danger"),
        "dial-mic": ("Mic Gain",   "voice",  "sheets"),
        "dial-spk": ("Call Audio", "voice",  "blue"),
    }
    for suffix, (lbl, glyph, cat) in key_defaults.items():
        img = render_icon(lbl, glyph, cat)
        img.resize((72, 72), Image.Resampling.LANCZOS).save(imgs_dir / f"key-{suffix}.png", optimize=True)
        img.save(imgs_dir / f"key-{suffix}@2x.png", optimize=True)


# ---------------------------------------------------------------------------
# 2. Stream Deck v2.0 Profile Builder
# ---------------------------------------------------------------------------
def build_action_json(spec: KeySpec, img_name: Optional[str], os_name: str, seed: str) -> dict:
    aid = det_uuid(f"action:{seed}")
    state = {
        "FontFamily": "",
        "FontSize": 10,
        "FontStyle": "",
        "FontUnderline": False,
        "OutlineThickness": 2,
        "ShowTitle": False,
        "Title": spec.label,
        "TitleAlignment": "bottom",
        "TitleColor": "#ffffff",
    }
    if img_name:
        state["Image"] = f"Images/{img_name}"
    act = spec.action
    t = act["type"]

    if t == "calldeck":
        # IMPORTANT: Do NOT set a custom "Image" on live CallDeck actions in bundled
        # profiles — Elgato Stream Deck treats a profile-level "Image" as a user icon
        # override that permanently blocks dynamic setImage() SVG updates!
        live_state = {
            "FontFamily": "",
            "FontSize": 10,
            "FontStyle": "",
            "FontUnderline": False,
            "OutlineThickness": 2,
            "ShowTitle": False,
            "Title": "",
            "TitleAlignment": "bottom",
            "TitleColor": "#ffffff",
        }
        return {
            "ActionID": aid,
            "LinkedTitle": True,
            "Name": act["name"],
            "Plugin": {"Name": "CallDeck", "UUID": PLUGIN_UUID, "Version": PLUGIN_VERSION},
            "Resources": None,
            "Settings": {},
            "State": 0,
            "States": [live_state],
            "UUID": act["uuid"],
        }

    if t == "website":
        return {
            "ActionID": aid,
            "LinkedTitle": True,
            "Name": spec.label,
            "Plugin": {"Name": "Website", "UUID": "com.elgato.streamdeck.system.website", "Version": "1.0"},
            "Resources": None,
            "Settings": {"openInBrowser": True, "path": act["url"]},
            "State": 0,
            "States": [state],
            "UUID": "com.elgato.streamdeck.system.website",
        }

    if t == "text":
        return {
            "ActionID": aid,
            "LinkedTitle": True,
            "Name": spec.label,
            "Plugin": {"Name": "Text", "UUID": "com.elgato.streamdeck.system.text", "Version": "1.0"},
            "Resources": None,
            "Settings": {"isSendingEnter": False, "pastedText": act["text"]},
            "State": 0,
            "States": [state],
            "UUID": "com.elgato.streamdeck.system.text",
        }

    if t == "hotkey":
        combo = act["win"] if os_name == "windows" else act["mac"]
        hk_obj = parse_combo(combo, os_name)
        return {
            "ActionID": aid,
            "LinkedTitle": True,
            "Name": spec.label,
            "Plugin": {"Name": "Activate a Key Command", "UUID": "com.elgato.streamdeck.system.hotkey", "Version": "1.0"},
            "Resources": None,
            "Settings": {"Coalesce": True, "Hotkeys": [hk_obj, EMPTY_HOTKEY, EMPTY_HOTKEY, EMPTY_HOTKEY]},
            "State": 0,
            "States": [state],
            "UUID": "com.elgato.streamdeck.system.hotkey",
        }

    if t == "page":
        is_next = act["dir"] == "next"
        return {
            "ActionID": aid,
            "LinkedTitle": True,
            "Name": "Next Page" if is_next else "Previous Page",
            "Plugin": {"Name": "Pages", "UUID": "com.elgato.streamdeck.page", "Version": "1.0"},
            "Resources": None,
            "Settings": {},
            "State": 0,
            "States": [state],
            "UUID": "com.elgato.streamdeck.page.next" if is_next else "com.elgato.streamdeck.page.previous",
        }

    raise ValueError(f"Unsupported action type: {t}")


def build_device_profile(
    device_id: str,
    os_name: str,
    profiles_dir: Path,
    icon_cache: Dict[Tuple[str, str, str], bytes],
) -> Tuple[Path, int]:
    dev = DEVICES[device_id]
    os_label = OS_TARGETS[os_name]
    cols, rows = dev["cols"], dev["rows"]
    slots = cols * rows
    pages = LAYOUTS[device_id]

    profile_name = f"CallDeck {dev['name']} ({os_label})"
    out_path = profiles_dir / f"{profile_name}.streamDeckProfile"

    seed_prefix = f"calldeck:{device_id}:{os_name}"
    profile_uuid = det_uuid(f"{seed_prefix}:profile")
    default_uuid = det_uuid(f"{seed_prefix}:default")
    page_uuids = [det_uuid(f"{seed_prefix}:page:{i}") for i in range(len(pages))]

    root_manifest = {
        "Device": {"Model": dev["model"], "UUID": ""},
        "InstalledByPluginUUID": PLUGIN_UUID,
        "Name": profile_name,
        "Pages": {
            "Current": page_uuids[0],
            "Default": default_uuid,
            "Pages": page_uuids,
        },
        "PreconfiguredName": profile_name,
        "Version": "2.0",
    }

    base = f"{profile_uuid}.sdProfile"
    profiles_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        def add_dir(p: str):
            if not p.endswith("/"):
                p += "/"
            zi = zipfile.ZipInfo(p)
            zi.external_attr = 0x10
            zf.writestr(zi, b"")

        add_dir(f"{base}/")
        zf.writestr(f"{base}/manifest.json", json.dumps(root_manifest, indent=2))
        add_dir(f"{base}/Profiles/")

        def_folder = sd_v2_folder_id(default_uuid)
        add_dir(f"{base}/Profiles/{def_folder}/")
        zf.writestr(
            f"{base}/Profiles/{def_folder}/manifest.json",
            json.dumps({"Controllers": [{"Actions": None, "Type": "Keypad"}], "Icon": "", "Name": ""}, indent=2),
        )

        for p_idx, ((p_name, specs), p_uuid) in enumerate(zip(pages, page_uuids)):
            if len(specs) != slots:
                raise ValueError(f"{device_id} page {p_idx} ({p_name}) has {len(specs)} keys, expected {slots}")
            p_folder = sd_v2_folder_id(p_uuid)
            add_dir(f"{base}/Profiles/{p_folder}/")
            add_dir(f"{base}/Profiles/{p_folder}/Images/")

            actions = {}
            for slot_idx, spec in enumerate(specs):
                col = slot_idx % cols
                row = slot_idx // cols
                if spec.action["type"] == "calldeck":
                    # Live plugin actions draw dynamically via setImage() and fall back
                    # to manifest.json default icons when offline — never stamp a custom PNG.
                    actions[f"{col},{row}"] = build_action_json(spec, None, os_name, f"{seed_prefix}:p{p_idx}:{col},{row}")
                else:
                    cache_key = (spec.label, spec.glyph, spec.cat)
                    if cache_key not in icon_cache:
                        icon_img = render_icon(spec.label, spec.glyph, spec.cat)
                        buf = BytesIO()
                        icon_img.save(buf, format="PNG", optimize=True)
                        icon_cache[cache_key] = buf.getvalue()

                    img_name = f"p{p_idx}_{col}_{row}.png"
                    zf.writestr(f"{base}/Profiles/{p_folder}/Images/{img_name}", icon_cache[cache_key])
                    actions[f"{col},{row}"] = build_action_json(spec, img_name, os_name, f"{seed_prefix}:p{p_idx}:{col},{row}")

            controllers = [{"Actions": actions, "Type": "Keypad"}]
            if device_id == "plus":
                encoder_actions = {
                    "0,0": {
                        "ActionID": det_uuid(f"encoder:{seed_prefix}:p{p_idx}:0,0"),
                        "LinkedTitle": True,
                        "Name": "Mic Gain & Mute Dial",
                        "Plugin": {"Name": "CallDeck", "UUID": PLUGIN_UUID, "Version": PLUGIN_VERSION},
                        "Resources": None,
                        "Settings": {},
                        "State": 0,
                        "States": [{"Title": "Mic Gain"}],
                        "UUID": f"{PLUGIN_UUID}.mic-dial",
                    },
                    "1,0": {
                        "ActionID": det_uuid(f"encoder:{seed_prefix}:p{p_idx}:1,0"),
                        "LinkedTitle": True,
                        "Name": "Call Audio Volume Dial",
                        "Plugin": {"Name": "CallDeck", "UUID": PLUGIN_UUID, "Version": PLUGIN_VERSION},
                        "Resources": None,
                        "Settings": {},
                        "State": 0,
                        "States": [{"Title": "Call Audio"}],
                        "UUID": f"{PLUGIN_UUID}.speaker-dial",
                    },
                }
                controllers.append({"Actions": encoder_actions, "Type": "Encoder"})

            page_manifest = {
                "Controllers": controllers,
                "Icon": "",
                "Name": p_name,
            }
            zf.writestr(f"{base}/Profiles/{p_folder}/manifest.json", json.dumps(page_manifest, indent=2))

    return out_path, len(pages)


# ---------------------------------------------------------------------------
# 3. Compile Native Windows Audio & Window Bridge (csc.exe)
# ---------------------------------------------------------------------------
def compile_win_bridge() -> None:
    src = ROOT / "src" / "CallBridge.cs"
    out = PLUGIN_DIR / "bin" / "call-bridge.exe"
    if os.name != "nt":
        if not out.exists():
            print("WARNING: Not running on Windows and plugin/bin/call-bridge.exe is missing.")
        return

    csc_candidates = [
        Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"),
        Path(r"C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"),
    ]
    csc = next((p for p in csc_candidates if p.exists()), None)
    if csc is None:
        if out.exists():
            print("INFO: csc.exe not found; reusing existing plugin/bin/call-bridge.exe")
            return
        raise RuntimeError("csc.exe not found; cannot compile src/CallBridge.cs")

    cmd = [
        str(csc),
        "/nologo",
        "/target:exe",
        "/optimize+",
        "/r:System.dll",
        f"/out:{out}",
        str(src),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"csc.exe failed:\n{res.stdout}\n{res.stderr}")
    print(f"Compiled {out.relative_to(ROOT)} ({out.stat().st_size:,} bytes)")


# ---------------------------------------------------------------------------
# 4. Package .streamDeckPlugin Archive
# ---------------------------------------------------------------------------
def package_plugin() -> Path:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    out_zip = DIST_DIR / "CallDeck.streamDeckPlugin"
    root_folder = f"{PLUGIN_UUID}.sdPlugin"

    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        def add_dir(rel: str):
            arc = f"{root_folder}/{rel}".rstrip("/") + "/"
            zi = zipfile.ZipInfo(arc)
            zi.external_attr = 0x10
            zf.writestr(zi, b"")

        zi_root = zipfile.ZipInfo(f"{root_folder}/")
        zi_root.external_attr = 0x10
        zf.writestr(zi_root, b"")

        dirs_added = set()
        for item in sorted(PLUGIN_DIR.rglob("*")):
            if item.name.startswith(".") or "__pycache__" in item.parts:
                continue
            rel = item.relative_to(PLUGIN_DIR).as_posix()
            if item.is_dir():
                if rel not in dirs_added:
                    add_dir(rel)
                    dirs_added.add(rel)
            else:
                parent_rel = item.parent.relative_to(PLUGIN_DIR).as_posix()
                if parent_rel != "." and parent_rel not in dirs_added:
                    add_dir(parent_rel)
                    dirs_added.add(parent_rel)
                zf.write(item, f"{root_folder}/{rel}")

    return out_zip


# ---------------------------------------------------------------------------
# 5. README Hero Banner Graphic
# ---------------------------------------------------------------------------
def render_hero_banner() -> Path:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    w, h = 1280, 440
    img = Image.new("RGBA", (w, h), (10, 14, 19, 255))
    d = ImageDraw.Draw(img)

    d.rounded_rectangle([24, 24, w - 24, h - 24], radius=24, fill=(15, 21, 29, 255), outline=(38, 52, 68, 255), width=2)

    emblem = _make_plugin_icon(142)
    img.paste(emblem, (62, 58), emblem)

    f_title = font(FONT_BOLD, 12.5)
    f_sub = font(FONT_BOLD, 5.1)
    f_pill = font(FONT_BOLD, 4.0)
    f_sm = font(FONT_BOLD, 3.5)

    d.text((232, 66), "CallDeck", font=f_title, fill=(244, 248, 252, 255))
    d.text((234, 130), "Free Open-Source Universal Meeting Controller for Stream Deck", font=f_sub, fill=(148, 163, 184, 255))

    pills = [
        ("Real OS Mic Mute", (34, 197, 94)),
        ("Live ON AIR LED", (239, 68, 68)),
        ("Push-to-Talk", (6, 182, 212)),
        ("Zero Cloud", (59, 130, 246)),
        ("Win & macOS", (168, 85, 247)),
    ]
    px, py = 234, 170
    for text, col in pills:
        bb = d.textbbox((0, 0), text, font=f_pill)
        pw = (bb[2] - bb[0]) + 26
        ph = 32
        d.rounded_rectangle([px, py, px + pw, py + ph], radius=16, fill=tint(col, 0.20, (16, 22, 28)), outline=col, width=2)
        draw_centered_text(d, text, px + pw / 2, py + ph / 2, f_pill, (236, 244, 250, 255))
        px += pw + 11

    platforms = [
        ("Teams",       (99, 102, 241), "No API Breakage"),
        ("Zoom",        (59, 130, 246), "Auto-Detected"),
        ("Google Meet", (20, 184, 166), "Zero Extensions"),
        ("Discord",     (139, 92, 246), "Mic + PTT Sync"),
        ("Slack",       (236, 72, 153), "Huddles Ready"),
        ("Webex",       (16, 185, 129), "Full Controls"),
    ]
    card_w, card_h, gap = 180, 126, 16
    start_x = (w - (6 * card_w + 5 * gap)) // 2
    card_y = 252

    for i, (label, col, sub) in enumerate(platforms):
        x0 = start_x + i * (card_w + gap)
        d.rounded_rectangle([x0, card_y, x0 + card_w, card_y + card_h], radius=16, fill=(19, 26, 35, 255), outline=col, width=2)
        d.rounded_rectangle([x0 + 46, card_y + 10, x0 + card_w - 46, card_y + 15], radius=3, fill=col)
        draw_centered_text(d, label, x0 + card_w / 2, card_y + 54, f_sub, (244, 248, 252, 255))
        d.rounded_rectangle([x0 + 18, card_y + 82, x0 + card_w - 18, card_y + 108], radius=12, fill=tint(col, 0.22, (16, 22, 28)))
        draw_centered_text(d, sub, x0 + card_w / 2, card_y + 95, f_sm, col + (255,))

    out = ASSETS_DIR / "calldeck-banner.png"
    img.save(out, optimize=True)
    return out


def main() -> int:
    print("1/5 Generating CallDeck plugin & action icons...")
    generate_plugin_icons()

    print("2/5 Building 10 Stream Deck v2.0 profiles (5 devices x 2 OSes)...")
    profiles_dir = PLUGIN_DIR / "profiles"
    if profiles_dir.exists():
        shutil.rmtree(profiles_dir)
    profiles_dir.mkdir(parents=True, exist_ok=True)

    icon_cache: Dict[Tuple[str, str, str], bytes] = {}
    for os_name in ("windows", "macos"):
        for dev_id in ("xl", "mk2", "plus", "neo", "mini"):
            out_path, page_count = build_device_profile(dev_id, os_name, profiles_dir, icon_cache)
            print(f"    {out_path.name} ({page_count} page(s), {out_path.stat().st_size:,} bytes)")

    print("3/5 Compiling native Windows Core Audio & window bridge...")
    if "--skip-compile" not in sys.argv:
        compile_win_bridge()

    print("4/5 Packaging dist/CallDeck.streamDeckPlugin...")
    pkg = package_plugin()
    print(f"    Built {pkg.relative_to(ROOT)} ({pkg.stat().st_size:,} bytes)")

    print("5/5 Rendering README hero banner...")
    banner = render_hero_banner()
    print(f"    Rendered {banner.relative_to(ROOT)}")

    print("\nBuild complete!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
