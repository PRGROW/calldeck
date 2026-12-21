# Privacy Policy — CallDeck

**Effective Date:** December 2026  
**Publisher:** PRGROW

CallDeck is a 100% local, open-source Stream Deck plugin licensed under the MIT License.

## Data Collection
CallDeck **does not collect, store, transmit, sell, or share any personal data, audio, window titles, or usage telemetry**.

- **Microphone & Audio Access:** CallDeck reads and adjusts the local OS default microphone and speaker mute/volume state solely on your machine using native Windows Core Audio (`IAudioEndpointVolume`) or macOS CoreAudio (`osascript`). CallDeck never records, captures, or streams audio.
- **Window Title Detection:** CallDeck inspects open meeting window titles locally in memory solely to identify which meeting app (Teams, Zoom, Google Meet, Discord, Slack Huddles, or Webex) should receive your button presses and to update your Stream Deck key icons. Window titles never leave your computer.
- **Network Requests:** CallDeck makes zero outbound network calls during operation (only the standard local WebSocket connection to Elgato Stream Deck on `127.0.0.1`).
- **Settings Storage:** User preferences (such as mute mode, double-tap leave guard, and dial step size) are stored locally via Elgato Stream Deck's built-in `setGlobalSettings` API.

## Contact & Support
Questions or security reports: https://github.com/PRGROW/calldeck/issues
