import test from "node:test";
import assert from "node:assert/strict";

import { CALL_APPS, classifyWindow, getShortcutFor, selectActiveMeeting } from "../plugin/bin/detector.mjs";
import {
  renderCameraKey,
  renderDialMicIcon,
  renderDialSpeakerIcon,
  renderHandKey,
  renderLeaveKey,
  renderMicKey,
  renderOnAirKey,
  renderPttKey,
} from "../plugin/bin/icons.mjs";

test("classifyWindow detects active calls vs idle views across all 6 meeting platforms", () => {
  // Microsoft Teams: Chat view mentioning "Meeting" MUST NOT false-positive as inCall
  const idleTeams = classifyWindow({
    hwnd: 101,
    process: "ms-teams",
    title: "Chat | Meeting with Alex | Acme Corp | Microsoft Teams",
  });
  assert.equal(idleTeams.app, "teams");
  assert.equal(idleTeams.inCall, false);

  // Microsoft Teams: dedicated call window IS inCall
  const liveTeams = classifyWindow({
    hwnd: 102,
    process: "ms-teams",
    title: "Weekly Product Sync Meeting | Microsoft Teams",
  });
  assert.equal(liveTeams.app, "teams");
  assert.equal(liveTeams.inCall, true);

  // Zoom active meeting vs launcher
  const liveZoom = classifyWindow({ hwnd: 201, process: "Zoom", title: "Zoom Meeting" });
  assert.equal(liveZoom.app, "zoom");
  assert.equal(liveZoom.inCall, true);

  // Google Meet live call code vs lobby
  const liveMeet = classifyWindow({ hwnd: 301, process: "chrome", title: "Meet - abc-defg-hij - Google Chrome" });
  assert.equal(liveMeet.app, "meet");
  assert.equal(liveMeet.inCall, true);

  const lobbyMeet = classifyWindow({ hwnd: 302, process: "msedge", title: "Google Meet - Microsoft Edge" });
  assert.equal(lobbyMeet.app, "meet");
  assert.equal(lobbyMeet.inCall, false);

  // Slack Huddle
  const huddle = classifyWindow({ hwnd: 401, process: "slack", title: "Huddle: #engineering - Slack" });
  assert.equal(huddle.app, "slack");
  assert.equal(huddle.inCall, true);

  // Discord voice
  const discord = classifyWindow({ hwnd: 501, process: "Discord", title: "Voice Connected - General - Discord" });
  assert.equal(discord.app, "discord");
  assert.equal(discord.inCall, true);

  // Webex desktop, classic atmgr, multi-window, and browser tab
  const webex = classifyWindow({ hwnd: 601, process: "CiscoCollabHost", title: "Q4 Planning - Webex Meeting" });
  assert.equal(webex.app, "webex");
  assert.equal(webex.inCall, true);

  const webexClassic = classifyWindow({ hwnd: 602, process: "atmgr", title: "Daily Standup" });
  assert.equal(webexClassic.app, "webex");
  assert.equal(webexClassic.inCall, true);

  const webexBrowser = classifyWindow({ hwnd: 603, process: "chrome", title: "Webex Meeting - web.webex.com - Google Chrome" });
  assert.equal(webexBrowser.app, "webex");
  assert.equal(webexBrowser.inCall, true);

  // Separate Webex meeting window without literal word "meeting" beats plain "Webex" home window
  const bestWebex = selectActiveMeeting([
    { hwnd: 610, process: "CiscoCollabHost", title: "Webex", foreground: false },
    { hwnd: 611, process: "CiscoCollabHost", title: "Daily Standup", foreground: false },
  ]);
  assert.equal(bestWebex.app, "webex");
  assert.equal(bestWebex.hwnd, 611);
});

test("selectActiveMeeting prioritizes active live call over background idle chat", () => {
  const best = selectActiveMeeting([
    { hwnd: 1, process: "ms-teams", title: "Chat | General | Microsoft Teams", foreground: true },
    { hwnd: 2, process: "Zoom", title: "Zoom Meeting", foreground: false },
  ]);
  assert.equal(best.app, "zoom");
  assert.equal(best.inCall, true);
  assert.equal(best.hwnd, 2);
});

test("getShortcutFor returns platform-accurate Windows and macOS combos", () => {
  assert.equal(getShortcutFor("teams", "camera", false), "Ctrl+Shift+O");
  assert.equal(getShortcutFor("teams", "camera", true), "Cmd+Shift+O");
  assert.equal(getShortcutFor("zoom", "mute", false), "Alt+A");
  assert.equal(getShortcutFor("zoom", "mute", true), "Cmd+Shift+A");
  assert.equal(getShortcutFor("meet", "hand", false), "Ctrl+Alt+H");
  assert.equal(getShortcutFor("meet", "hand", true), "Ctrl+Cmd+H");
  assert.equal(Object.keys(CALL_APPS).length, 6);
});

test("SVG renderers generate valid crisp dark-glass icons for every action state", () => {
  const checks = [
    [renderMicKey({ muted: true, activeApp: "teams", available: true }), ["MUTED", "TEAMS"]],
    [renderMicKey({ muted: false, activeApp: "zoom", available: true }), ["LIVE", "ZOOM"]],
    [renderMicKey({ muted: false, activeApp: "webex", available: true, partial: true, liveCount: 1, totalCount: 2 }), ["1/2 LIVE", "WEBEX", "#f59e0b"]],
    [renderMicKey({ muted: false, activeApp: null, available: false }), ["NO MIC", "Check Audio", "OS MIC"]],
    [renderMicKey({ muted: false, activeApp: "webex", available: false, missingTarget: true }), ["NO MIC", "Mic Offline", "WEBEX"]],
    [renderPttKey({ speaking: true, activeApp: "discord" }), ["SPEAKING", "DISCORD"]],
    [renderPttKey({ speaking: false, activeApp: null }), ["HOLD PTT", "OS MIC"]],
    [renderCameraKey({ activeApp: "meet", flash: true }), ["CAMERA", "MEET"]],
    [renderHandKey({ activeApp: "teams", raised: true }), ["HAND UP", "TEAMS"]],
    [renderLeaveKey({ activeApp: "zoom", armed: true }), ["TAP AGAIN", "ZOOM"]],
    [renderLeaveKey({ activeApp: "zoom", armed: false }), ["LEAVE CALL", "ZOOM"]],
    [renderOnAirKey({ inCall: true, activeApp: "teams", elapsedLabel: "14:22", muted: true }), ["ON AIR", "14:22", "TEAMS"]],
    [renderOnAirKey({ inCall: false, activeApp: null, elapsedLabel: "", muted: false }), ["STANDBY", "NO CALL"]],
    [renderDialMicIcon({ muted: true }), ["#ff5c5c"]],
    [renderDialMicIcon({ muted: false }), ["#22c55e"]],
    [renderDialSpeakerIcon({ muted: true, volume: 60 }), ["#fbbf24"]],
    [renderDialSpeakerIcon({ muted: false, volume: 80 }), ["#38bdf8"]],
  ];

  for (const [uri, needles] of checks) {
    assert.ok(uri.startsWith("data:image/svg+xml;base64,"));
    const svg = Buffer.from(uri.split(",")[1], "base64").toString("utf8");
    assert.ok(svg.includes("<svg"));
    for (const needle of needles) {
      assert.ok(svg.includes(needle), `Missing '${needle}' in SVG`);
    }
  }
});
