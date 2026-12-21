"""Cross-platform Stream Deck hotkey keycodes (Windows Win32 VK_* & macOS Carbon kVK_*)."""

# Modifier bitmask used by Elgato Stream Deck on both Windows and macOS
MOD_SHIFT = 1
MOD_CTRL = 2
MOD_ALT = 4   # Alt (Windows) / Option (macOS)
MOD_CMD = 8   # Win (Windows) / Command (macOS)

EMPTY_HOTKEY = {
    "KeyCmd": False,
    "KeyCtrl": False,
    "KeyModifiers": 0,
    "KeyOption": False,
    "KeyShift": False,
    "NativeCode": 146,
    "QTKeyCode": 33554431,
    "VKeyCode": -1,
}

# Logical key name -> (win_vk, mac_kvk, qt_keycode)
KEY_TABLE = {
    # Letters A-Z
    "A": (65, 0x00, 65),
    "B": (66, 0x0B, 66),
    "C": (67, 0x08, 67),
    "D": (68, 0x02, 68),
    "E": (69, 0x0E, 69),
    "F": (70, 0x03, 70),
    "G": (71, 0x05, 71),
    "H": (72, 0x04, 72),
    "I": (73, 0x22, 73),
    "J": (74, 0x26, 74),
    "K": (75, 0x28, 75),
    "L": (76, 0x25, 76),
    "M": (77, 0x2E, 77),
    "N": (78, 0x2D, 78),
    "O": (79, 0x1F, 79),
    "P": (80, 0x23, 80),
    "Q": (81, 0x0C, 81),
    "R": (82, 0x0F, 82),
    "S": (83, 0x01, 83),
    "T": (84, 0x11, 84),
    "U": (85, 0x20, 85),
    "V": (86, 0x09, 86),
    "W": (87, 0x0D, 87),
    "X": (88, 0x07, 88),
    "Y": (89, 0x10, 89),
    "Z": (90, 0x06, 90),

    # Digits 0-9
    "0": (48, 0x1D, 48),
    "1": (49, 0x12, 49),
    "2": (50, 0x13, 50),
    "3": (51, 0x14, 51),
    "4": (52, 0x15, 52),
    "5": (53, 0x17, 53),
    "6": (54, 0x16, 54),
    "7": (55, 0x1A, 55),
    "8": (56, 0x1C, 56),
    "9": (57, 0x19, 57),

    # Punctuation / OEM keys (US ANSI)
    ";":  (186, 0x29, 59),
    "=":  (187, 0x18, 61),
    ",":  (188, 0x2B, 44),
    "-":  (189, 0x1B, 45),
    ".":  (190, 0x2F, 46),
    "/":  (191, 0x2C, 47),
    "`":  (192, 0x32, 96),
    "[":  (219, 0x21, 91),
    "\\": (220, 0x2A, 92),
    "]":  (221, 0x1E, 93),

    # Navigation & special keys
    "SPACE":     (32,  0x31, 32),
    "ENTER":     (13,  0x24, 16777220),
    "ESC":       (27,  0x35, 16777216),
    "BACKSPACE": (8,   0x33, 16777219),
    "DELETE":    (46,  0x75, 16777223),
    "PGUP":      (33,  0x74, 16777238),
    "PGDN":      (34,  0x79, 16777239),
    "END":       (35,  0x77, 16777233),
    "HOME":      (36,  0x73, 16777232),
    "LEFT":      (37,  0x7B, 16777234),
    "UP":        (38,  0x7E, 16777235),
    "RIGHT":     (39,  0x7C, 16777236),
    "DOWN":      (40,  0x7D, 16777237),
    "F2":        (113, 0x78, 16777265),
    "F5":        (116, 0x60, 16777268),
    "F11":       (122, 0x67, 16777274),
}


def build_hotkey(key_name: str, os_name: str, *, ctrl=False, shift=False, alt=False, cmd=False):
    """Build a Stream Deck hotkey dictionary for 'windows' or 'macos'."""
    if key_name not in KEY_TABLE:
        raise KeyError(f"Unknown key name: {key_name!r}")
    win_vk, mac_kvk, qt_code = KEY_TABLE[key_name]
    native = win_vk if os_name == "windows" else mac_kvk
    mods = (
        (MOD_SHIFT if shift else 0)
        | (MOD_CTRL if ctrl else 0)
        | (MOD_ALT if alt else 0)
        | (MOD_CMD if cmd else 0)
    )
    return {
        "KeyCmd": cmd,
        "KeyCtrl": ctrl,
        "KeyModifiers": mods,
        "KeyOption": alt,
        "KeyShift": shift,
        "NativeCode": native,
        "QTKeyCode": qt_code,
        "VKeyCode": native,
    }


def parse_combo(combo: str, os_name: str):
    """Parse a human-readable shortcut spec like 'Primary+Shift+V' or 'Ctrl+Alt+M'.

    Supported modifier tokens:
      - Primary: Ctrl on Windows, Cmd on macOS
      - Secondary: Alt on Windows, Option on macOS (same bitmask MOD_ALT)
      - Ctrl: literal Control on both OSes
      - Alt / Opt / Option: Alt/Option on both OSes
      - Cmd / Win: Command/Win on both OSes
      - Shift: Shift on both OSes
    """
    parts = [p.strip() for p in combo.split("+") if p.strip() != ""]
    if not parts:
        raise ValueError(f"Empty shortcut combo: {combo!r}")

    # Handle literal '+' key if written as 'PLUS' or trailing
    key_token = parts[-1].upper()
    mod_tokens = [m.lower() for m in parts[:-1]]

    ctrl = shift = alt = cmd = False
    for m in mod_tokens:
        if m == "primary":
            if os_name == "windows":
                ctrl = True
            else:
                cmd = True
        elif m in ("secondary", "alt", "opt", "option"):
            alt = True
        elif m == "ctrl":
            ctrl = True
        elif m in ("cmd", "win"):
            cmd = True
        elif m == "shift":
            shift = True
        else:
            raise ValueError(f"Unknown modifier {m!r} in combo {combo!r}")

    return build_hotkey(key_token, os_name, ctrl=ctrl, shift=shift, alt=alt, cmd=cmd)


def format_combo_display(combo: str, os_name: str) -> str:
    """Return a clean user-facing shortcut string for README tables."""
    parts = [p.strip() for p in combo.split("+") if p.strip() != ""]
    key_token = parts[-1]
    out = []
    for m in parts[:-1]:
        ml = m.lower()
        if ml == "primary":
            out.append("Ctrl" if os_name == "windows" else "⌘")
        elif ml in ("secondary", "alt", "opt", "option"):
            out.append("Alt" if os_name == "windows" else "⌥")
        elif ml == "ctrl":
            out.append("Ctrl" if os_name == "windows" else "⌃")
        elif ml in ("cmd", "win"):
            out.append("Win" if os_name == "windows" else "⌘")
        elif ml == "shift":
            out.append("Shift" if os_name == "windows" else "⇧")
    pretty_key = {
        "SPACE": "Space", "ENTER": "Enter", "ESC": "Esc",
        "BACKSPACE": "Delete", "DELETE": "Del",
        "PGUP": "PgUp", "PGDN": "PgDn", "HOME": "Home", "END": "End",
        "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
    }.get(key_token.upper(), key_token)
    out.append(pretty_key)
    return "+".join(out) if os_name == "windows" else "".join(out)
