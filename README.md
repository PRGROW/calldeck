# CallDeck — Free Open-Source Universal Meeting Controller for Stream Deck

![CallDeck Banner](assets/calldeck-banner.png)

[![Release Build](https://github.com/PRGROW/calldeck/actions/workflows/release.yml/badge.svg)](https://github.com/PRGROW/calldeck/actions/workflows/release.yml)
[![Latest Release](https://img.shields.io/github/v/release/PRGROW/calldeck?label=download&color=22c55e)](https://github.com/PRGROW/calldeck/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Microsoft Teams broke its official Stream Deck plugin API. Zoom, Google Meet, Discord, Slack Huddles, and Webex all use different shortcuts. And paid universal mute utilities cost \$29–\$49.**

**CallDeck** is a **100% free, MIT open-source, zero-cloud `.streamDeckPlugin`** that gives you bulletproof universal meeting controls across **all 6 platforms** with real OS-level microphone mute LED sync, Push-to-Talk, Camera, Raise Hand, Double-Tap Guarded Leave Call, and a live **ON AIR** call duration timer.

![CallDeck Live Key States Demo](assets/calldeck-demo.gif)

---

## Why CallDeck Never Breaks

- **Real Multi-Mic OS Hardware Mute Sync (Zero API Breakage, Zero Hot-Mic Leaks):** Instead of relying on fragile app APIs that break on every Microsoft Teams update — or muting only a single Windows default device while Webex/Zoom uses a different USB or headset mic — CallDeck enumerates **every active Windows Core Audio capture endpoint** (`IMMDeviceEnumerator.EnumAudioEndpoints` + `IAudioEndpointVolume`) or macOS CoreAudio input.
  - **All Active Mics (Default) or Specific Mic Picker:** Mute **all active microphones at once** (so Webex, Teams, Zoom, or Discord can never transmit on a secondary mic), or pick a **specific microphone by name** in the Property Inspector.
  - **Strict Truth LED:** Key glows **BRIGHT RED (`MUTED`)** *only* when every targeted microphone confirms muted, **AMBER (`1/2 LIVE`)** if any mic is still hot, and **EMERALD GREEN (`LIVE`)** when open — working completely in the background with zero window focus needed!
  - **Important note on OS mute vs. in-app mute buttons:** In default **OS Hardware Mic** mode, CallDeck tracks and toggles your **Windows/macOS system microphone mute**, *not* the software mute button inside Teams, Webex, or Zoom — so the in-app mic icon inside Teams/Webex stays unchanged even though Windows/macOS is cutting your microphone audio completely. If you want the in-app mute icon to flip too, switch **Mic Mute Mode** to **Hybrid (OS Mic + App Shortcut)** in the Property Inspector.
- **Focus-Safe Background Shortcuts (Camera / Raise Hand / Leave):** Uses Win32 `AttachThreadInput` + `SendInput` to reliably target background meeting windows (with a same-process focus guard so shortcuts never accidentally fire into an unrelated app), then automatically **restores focus to your previous window** so you stay in your workflow.
- **Works Automatically Across 6 Platforms (Zero Browser Extensions):**
  - **Microsoft Teams** *(distinguishes active meeting windows from idle `Chat | ...` views!)*
  - **Zoom**
  - **Google Meet** *(Chrome, Edge, Brave, Firefox, Safari, Arc, Vivaldi)*
  - **Discord**
  - **Slack Huddles**
  - **Cisco Webex**
- **Hold-to-Speak Push-to-Talk Everywhere:** Hold the `PTT` key to unmute your mic live (`SPEAKING`); release to instantly mute again — works across Teams, Zoom, Meet, Discord, Slack, and Webex.
- **Safe Double-Tap Leave Call:** First tap arms the key (`TAP AGAIN` crimson alert for 3 seconds); second tap leaves the meeting — no more accidental mid-call hang-ups!
- **Live ON AIR Status & Call Timer:** Automatically lights up **ON AIR** with a ticking `MM:SS` duration counter whenever a live meeting is detected.
- **Optional Auto-Switch on Live Call:** Enable one checkbox in settings to automatically flip your Stream Deck to **CallDeck** when you join a call and return to your previous profile when the call ends.
- **Zero npm Dependencies & 100% Local:** Runs on Stream Deck's built-in **Node.js 24** runtime + a tiny ~24 KB native Windows Core Audio helper (`call-bridge.exe`). Zero telemetry, zero accounts, zero API keys.

---

## Quick Install (30 Seconds)

1. Download **`CallDeck.streamDeckPlugin`** from the [**Latest Release**](https://github.com/PRGROW/calldeck/releases/latest).
2. Double-click **`CallDeck.streamDeckPlugin`** to install into Elgato Stream Deck (v6.5+ / v7 / v8 on **Windows** or **macOS**).
3. On first startup, CallDeck automatically installs the pre-built dark-glass profile for your connected Stream Deck model (`XL`, `MK.2`, `+`, `Neo`, or `Mini`) and OS (`Windows` or `macOS`).
4. Or drag any of the 6 live actions from the **CallDeck** sidebar category onto your existing profiles!

> **macOS note:** On first run, macOS may prompt for **System Events** / Accessibility permission so CallDeck can read active meeting window titles and dispatch `⌘` shortcuts.

---

## Included Live Actions

| Action | Description |
| --- | --- |
| **Universal Mic Mute (Live LED)** | Real OS microphone mute state (`MUTED` red / `LIVE` green) + active platform pill (`TEAMS`, `ZOOM`, `MEET`, `DISCORD`, `SLACK`, `WEBEX`, `OS MIC`). |
| **Push-to-Talk (Hold to Speak)** | Hold to unmute your hardware mic (`SPEAKING` cyan); release to instantly re-mute (`HOLD PTT`). |
| **Universal Camera Toggle** | Dispatches the exact camera toggle shortcut to whichever meeting window is active. |
| **Universal Raise Hand** | Dispatches Raise Hand to the active meeting (`Teams`, `Zoom`, `Google Meet`, `Webex`) with visual toggle feedback. |
| **Safe Leave Call (Double-Tap)** | Leaves the active call with a built-in 3-second double-tap confirmation guard (configurable in settings). |
| **ON AIR Call Status & Timer** | Live **ON AIR** badge + ticking `MM:SS` elapsed duration counter when a live call is detected. |
| **Mic Gain & Mute Dial *(Stream Deck +)*** | Twist to adjust real OS microphone gain (`0–100%`) with a live green/red touchstrip bar; press dial or tap touchstrip to mute/unmute. |
| **Call Audio Volume Dial *(Stream Deck +)*** | Twist to adjust real OS speaker/headset call volume (`0–100%`) with a live blue/amber touchstrip bar; press or tap to mute/unmute. |

---

## Keyboard Shortcuts & App Conflicts

- **Mic Mute (default OS Hardware mode), Push-to-Talk, and Stream Deck + Volume Dials do NOT use keyboard shortcuts** — they talk directly to Windows Core Audio / macOS CoreAudio.
- **Camera Toggle, Raise Hand, Leave Call, and optional Hybrid Mic Mute mode** dispatch each meeting platform's native keyboard shortcut to the detected call window:

| Platform | Camera Toggle (Win / macOS) | Raise Hand (Win / macOS) | Leave Call (Win / macOS) | Hybrid Mute Only (Win / macOS) |
| --- | --- | --- | --- | --- |
| **Microsoft Teams** | `Ctrl+Shift+O` / `Cmd+Shift+O` | `Ctrl+Shift+K` / `Cmd+Shift+K` | `Ctrl+Shift+H` / `Cmd+Shift+H` | `Ctrl+Shift+M` / `Cmd+Shift+M` |
| **Zoom** | `Alt+V` / `Cmd+Shift+V` | `Alt+Y` / `Option+Y` | `Alt+Q` / `Cmd+W` | `Alt+A` / `Cmd+Shift+A` |
| **Google Meet** | `Ctrl+E` / `Cmd+E` | `Ctrl+Alt+H` / `Ctrl+Cmd+H` | `Ctrl+W` / `Cmd+W` | `Ctrl+D` / `Cmd+D` |
| **Discord** | `Ctrl+Shift+V` / `Cmd+Shift+V` | — | `Ctrl+Shift+D` / `Cmd+Shift+D` | `Ctrl+Shift+M` / `Cmd+Shift+M` |
| **Slack Huddle** | `Ctrl+Shift+V` / `Cmd+Shift+V` | — | `Ctrl+Shift+H` / `Cmd+Shift+H` | `Ctrl+Shift+Space` / `Cmd+Shift+Space` |
| **Cisco Webex** | `Ctrl+Shift+V` / `Cmd+Shift+V` | `Ctrl+Shift+R` / `Cmd+Shift+R` | `Ctrl+L` / `Cmd+L` | `Ctrl+M` / `Cmd+Shift+M` |

> **Tip — Global Hotkey Clashes:** Because Windows/macOS global hotkeys intercept key combos before they reach your meeting window, background utilities can occasionally clash with these shortcuts (for example, **Evernote's default global search uses `Ctrl+Shift+K`**, which conflicts with **Teams Raise Hand**; GPU overlays or clipboard managers can claim `Ctrl+Shift+V` or `Alt+...`). If a CallDeck shortcut triggers another app, simply remap or disable that global shortcut in the other app's settings.

---

## Bundled Dark-Glass Profiles (All 5 Stream Deck Models)

Every bundled profile includes all 6 live CallDeck actions plus quick meeting launchers (`Teams`, `Zoom`, `Google Meet`, `Discord`, `Slack`, `Webex`) and 1-tap live chat snippets (`"Heads up, I think you're muted!"`, `"One second — right with you!"`, `"BRB in 2 minutes!"`):

| Device | Grid | Pages | Included |
| --- | :---: | :---: | --- |
| **Stream Deck XL** | 8×4 (32 keys) | 1 | All 6 live actions + 6 platform launchers + 8 chat snippets + 8 notes helpers |
| **Stream Deck MK.2 / Classic** | 5×3 (15 keys) | 2 | Live Call Controls + Quick Chat & Notes |
| **Stream Deck +** | 4×2 (8 LCD keys) + 2 Rotary Dials | 2 | Live Call + Chat & Launch + **Mic Gain & Call Volume Dials** |
| **Stream Deck Neo** | 4×2 (8 LCD keys) | 2 | Live Call + Chat & Launch |
| **Stream Deck Mini** | 3×2 (6 keys) | 2 | Live Call + Extras |

---

## Building from Source & Running Tests

Requirements: Python 3.10+, `Pillow`, Node.js 20+ (or Stream Deck's built-in Node.js 24), and on Windows the built-in .NET `csc.exe` compiler (included in Windows 10/11).

```powershell
pip install -r requirements.txt
python build_plugin.py
```

Run both automated test suites:

```powershell
python -m unittest discover -s tests -v
node --test tests/detector.test.mjs
```

---

## Companion Open-Source Stream Deck Projects

- [**WorkspaceDeck**](https://github.com/PRGROW/workspacedeck) — Zero-extension auto-switching Google Workspace Stream Deck plugin (Sheets, Docs, Slides, Gmail, Calendar, Drive, Meet).
- [**streamdeck-google-workspace**](https://github.com/PRGROW/streamdeck-google-workspace) — Standalone 70-profile Google Workspace pack & 1-tap Workspace Hub installer.

---

## More Local-First Tools from PRGROW

Love CallDeck's zero-cloud, dark-glass approach? Explore the rest of the [PRGROW Software Suite](https://prgrow.github.io/prgrow-marketplace-docs/) on [github.com/PRGROW](https://github.com/PRGROW):

- **No Stream Deck on your laptop?** Check out **[CallGuard for Windows 11](https://prgrow.github.io/prgrow-marketplace-docs/callguard/)** — standalone OS hardware mic mute, Push-to-Talk & floating ON AIR pill (7-day free trial on Microsoft Store).
- **Windows 11 Desktop Utilities (100% Offline):** **[ClipVault](https://prgrow.github.io/prgrow-marketplace-docs/clipvault/)** (persistent searchable clipboard & snippets) · **[SnapDesk](https://prgrow.github.io/prgrow-marketplace-docs/snapdesk/)** (multi-monitor window layouts) · **[MixTray](https://prgrow.github.io/prgrow-marketplace-docs/mixtray/)** (tray per-app audio mixer) · **[VitalsBar](https://prgrow.github.io/prgrow-marketplace-docs/vitalsbar/)** · **[DeskSwitch](https://prgrow.github.io/prgrow-marketplace-docs/deskswitch/)**.
- **More Stream Deck Plugins:** **[WorkspaceDeck](https://github.com/PRGROW/workspacedeck)** (Free, auto-switching Google Workspace) · **[OfficeDeck Pro](https://prgrow.github.io/prgrow-marketplace-docs/officedeck-pro/)** · **[MixDeck Pro](https://prgrow.github.io/prgrow-marketplace-docs/mixdeck-pro/)** · **[DeskSwitch Pro](https://prgrow.github.io/prgrow-marketplace-docs/deskswitch-pro/)** · **[VitalsDeck Pro](https://prgrow.github.io/prgrow-marketplace-docs/vitalsdeck-pro/)**.

---

## License

MIT License — free for personal and commercial use. See [LICENSE](LICENSE).
