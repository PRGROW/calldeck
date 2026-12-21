# Elgato Marketplace Submission Kit — CallDeck

Upload `dist/CallDeck.streamDeckPlugin` and the pre-sized graphics from `marketplace/` inside the **Elgato Maker Console** (https://maker.elgato.com/).

## 1. Product Identity
- **Plugin UUID:** `io.github.prgrow.calldeck`
- **Version:** `1.1.1.0`
- **Name:** `CallDeck`
- **Price:** `Free`
- **Category:** `Audio` / `Productivity` (or `Communication & Calls`)
- **Supported OS:** `Windows 10+` and `macOS 12+`
- **Supported Devices:** `Stream Deck XL`, `Stream Deck MK.2 / Classic`, `Stream Deck +` (including Rotary Dials + Touchstrip), `Stream Deck Neo`, `Stream Deck Mini`, `Stream Deck Mobile`, `Stream Deck Pedal`

## 2. Tagline (Short Description)
> Universal meeting controller with real OS hardware mic mute LED sync, Push-to-Talk, rotary mic/audio dials, and ON AIR timer across Teams, Zoom, Google Meet, Discord, Slack & Webex.

## 3. Full Marketplace Description
```text
CallDeck is a free, open-source, 100% local universal meeting controller for Elgato Stream Deck (Windows & macOS).

Unlike plugins that break whenever Microsoft Teams updates its API, CallDeck reads and toggles your real OS microphone and speaker endpoints directly via Windows Core Audio and macOS CoreAudio — keeping your Stream Deck LEDs 100% truthful even when calls are minimized.

KEY FEATURES
• Universal Mic Mute (Live LED): Bright RED (MUTED) / GREEN (LIVE) status synced directly to your real OS microphone, with optional Hybrid or App-Shortcut modes.
• Stream Deck + Rotary Dials & Touchstrip: Twist to adjust live OS Mic Gain or Call Speaker Volume (0–100%); press dial or tap touchstrip to mute/unmute with live color bars.
• Works Across 6 Platforms Locally (Zero Browser Extensions): Microsoft Teams (smartly ignores idle Chat views), Zoom, Google Meet, Discord, Slack Huddles, and Webex.
• Hold-to-Speak Push-to-Talk: Hold any key (or Stream Deck Pedal) to unmute live; release to instantly re-mute across every meeting app.
• Safe Double-Tap Leave Call: Built-in 3-second confirmation guard ("TAP AGAIN") prevents accidental mid-call hang-ups.
• Live ON AIR Status & Call Timer: Automatically displays ON AIR with a ticking call duration timer whenever a meeting is active.
• Optional Auto-Switch on Call: Automatically flips your deck to CallDeck when joining a call and returns when the call ends.
• Pre-Built Profiles Included: Bundles ready-to-use Windows & macOS profiles for XL, MK.2, +, Neo, and Mini.
```

## 4. Links & Legal
- **Homepage / Live Demo:** `https://prgrow.github.io/calldeck/`
- **Support URL:** `https://github.com/PRGROW/calldeck/issues`
- **Privacy Policy URL:** `https://github.com/PRGROW/calldeck/blob/main/PRIVACY.md`
- **Source Code (MIT):** `https://github.com/PRGROW/calldeck`

## 5. Tags / Keywords
`teams`, `microsoft teams`, `zoom`, `google meet`, `discord`, `slack`, `webex`, `mute`, `microphone`, `push to talk`, `meetings`, `on air`, `audio`

## 6. Pre-Sized Store Graphics Ready in `marketplace/`
- `app-icon-288x288.png` (`288 × 288 px`) — **App Icon**
- `thumbnail-1920x960.png` (`1920 × 960 px`) — **Thumbnail**
- `gallery-1-live-controls-1920x960.png` (`1920 × 960 px`) — **Gallery Image 1**
- `gallery-2-dials-touchstrip-1920x960.png` (`1920 × 960 px`) — **Gallery Image 2**
- `gallery-3-six-platforms-1920x960.png` (`1920 × 960 px`) — **Gallery Image 3**

## 7. Notes for Elgato QA Reviewers
- **Windows:** Uses Stream Deck's built-in Node.js 24 runtime + a signed-ready 14 KB .NET Framework helper (`bin/call-bridge.exe`, compiled from open-source `src/CallBridge.cs`) that queries `IAudioEndpointVolume` and `EnumWindows` locally with zero network calls.
- **macOS:** Uses Node.js 24 + built-in `osascript` for `get/set volume settings` and window detection.
- **Quick QA Test:**
  1. Drag **Universal Mic Mute** onto a key (or open the auto-installed `CallDeck` profile).
  2. Press the key and verify the OS microphone mutes/unmutes immediately while the key toggles between bright RED (`MUTED`) and GREEN (`LIVE`).
  3. On Stream Deck +, verify **Mic Gain & Mute Dial** and **Call Audio Volume Dial** adjust live OS gain/volume on rotate and toggle mute on press/touch.
  4. Press **Safe Leave Call** once to verify the 3-second `TAP AGAIN` safety guard.
