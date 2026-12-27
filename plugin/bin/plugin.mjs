/**
 * CallDeck — Free, Open-Source Universal Meeting Controller for Stream Deck (Node.js 24, zero deps).
 *
 * Works across Microsoft Teams, Zoom, Google Meet, Discord, Slack Huddles, and Webex with:
 *   - Real OS hardware microphone mute sync (Windows Core Audio / macOS CoreAudio)
 *   - Hold-to-speak Push-to-Talk across every meeting platform
 *   - Universal Camera, Raise Hand, and Double-Tap Guarded Leave Call keys
 *   - Live "ON AIR" status & call elapsed timer
 *   - Optional auto-switch to CallDeck profile when joining a call
 */

import { execFile, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { CALL_APPS, getShortcutFor, selectActiveMeeting } from "./detector.mjs";
import {
  renderCameraKey,
  renderDialMicIcon,
  renderDialSpeakerIcon,
  renderHandKey,
  renderLeaveKey,
  renderMicKey,
  renderOnAirKey,
  renderPttKey,
} from "./icons.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const IS_MAC = process.platform === "darwin";
const OS_TAG = IS_MAC ? "macOS" : "Windows";

const DEVICE_TYPE_MAP = {
  0: { id: "mk2",  profile: `profiles/CallDeck MK2 (${OS_TAG})` },
  1: { id: "mini", profile: `profiles/CallDeck Mini (${OS_TAG})` },
  2: { id: "xl",   profile: `profiles/CallDeck XL (${OS_TAG})` },
  7: { id: "plus", profile: `profiles/CallDeck Plus (${OS_TAG})` },
  9: { id: "neo",  profile: `profiles/CallDeck Neo (${OS_TAG})` },
};

const DEFAULT_GLOBAL_SETTINGS = {
  mute_mode: "hardware",       // "hardware" | "hybrid" | "app"
  mic_target: "all",           // "all" | "default_comm" | "default_console" | "<windows_device_id>"
  preferred_app: "auto",       // "auto" | "teams" | "zoom" | "meet" | "discord" | "slack" | "webex"
  restore_focus: true,         // Restore previous foreground window after Camera/Hand/Leave shortcut
  double_tap_leave: true,
  auto_switch_on_call: false,
  return_on_end: true,
  dial_step: 4,                // % volume step per Stream Deck + dial tick
  decks_off: [],
  installed_decks: [],
};

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length - 1; i += 2) {
    args[argv[i].replace(/^-+/, "")] = argv[i + 1];
  }
  return args;
}

const cli = parseArgs(process.argv);
const PORT = cli.port;
const PLUGIN_UUID = cli.pluginUUID;
const REGISTER_EVENT = cli.registerEvent;
const INFO = cli.info ? JSON.parse(cli.info) : {};

let ws = null;
let globalSettings = { ...DEFAULT_GLOBAL_SETTINGS };
let globalSettingsLoaded = false;

const devices = new Map();
if (Array.isArray(INFO.devices)) {
  for (const d of INFO.devices) {
    if (d && d.id) devices.set(d.id, d);
  }
}

// Visible keys: context -> { action, device, settings }
const activeKeys = new Map();
let activePiContext = null;

// Live audio & meeting state
let bridgeProc = null;
let micAvailable = true;
let micMuted = false;
let micVolume = 100;
let micCount = 1;
let micMutedCount = 0;
let micTargetMissing = false;
let micActiveName = "";
let micDevices = [];
let lastMacVolume = 75;
let spkAvailable = true;
let spkMuted = false;
let spkVolume = 100;

let activeMeeting = null;      // { app, inCall, hwnd, process, title, foreground } | null
let callStartedAt = null;
let autoSwitchedIntoCall = false;

let pttSpeaking = false;
let handRaised = false;
let cameraFlash = false;
let cameraFlashTimer = null;

// Double-tap Leave Call confirmation state: context -> { timer, armed }
const leaveArmMap = new Map();

function log(msg) {
  console.log(`[CallDeck ${new Date().toISOString()}] ${msg}`);
}

function send(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(obj));
  }
}

function saveGlobalSettings() {
  send({
    event: "setGlobalSettings",
    context: PLUGIN_UUID,
    payload: globalSettings,
  });
}

function resolvedAppId() {
  if (globalSettings.preferred_app && globalSettings.preferred_app !== "auto") {
    return globalSettings.preferred_app;
  }
  return activeMeeting ? activeMeeting.app : null;
}

function formatElapsed(ms) {
  const totalSec = Math.max(0, Math.floor(ms / 1000));
  const hrs = Math.floor(totalSec / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = totalSec % 60;
  const pad = (n) => String(n).padStart(2, "0");
  return hrs > 0 ? `${hrs}:${pad(mins)}:${pad(secs)}` : `${pad(mins)}:${pad(secs)}`;
}

function pushPiStatus() {
  if (!activePiContext) return;
  const meta = activeKeys.get(activePiContext);
  const appId = resolvedAppId();
  send({
    event: "sendToPropertyInspector",
    action: meta ? meta.action : "io.github.prgrow.calldeck.mic-toggle",
    context: activePiContext,
    payload: {
      micAvailable,
      micMuted,
      micVolume,
      micCount,
      micMutedCount,
      micTargetMissing,
      micActiveName,
      mics: micDevices,
      activeApp: appId,
      activeAppName: appId && CALL_APPS[appId] ? CALL_APPS[appId].name : "No Meeting Detected",
      inCall: !!(activeMeeting && activeMeeting.inCall),
      meetingTitle: activeMeeting ? activeMeeting.title : "",
      elapsed: callStartedAt ? formatElapsed(Date.now() - callStartedAt) : "",
      devices: [...devices.values()],
      osTag: OS_TAG,
    },
  });
}

function refreshAllKeys() {
  const appId = resolvedAppId();
  const inCall = !!(activeMeeting && activeMeeting.inCall);
  const elapsedLabel = callStartedAt ? formatElapsed(Date.now() - callStartedAt) : "00:00";

  for (const [context, meta] of activeKeys.entries()) {
    let img = null;
    switch (meta.action) {
      case "io.github.prgrow.calldeck.mic-toggle": {
        const liveCount = Math.max(0, micCount - micMutedCount);
        const partial = !micMuted && micCount > 1 && micMutedCount > 0 && liveCount > 0;
        img = renderMicKey({
          muted: micMuted,
          activeApp: appId,
          available: micAvailable,
          partial,
          liveCount,
          totalCount: micCount,
          missingTarget: micTargetMissing,
        });
        break;
      }
      case "io.github.prgrow.calldeck.ptt":
        img = renderPttKey({ speaking: pttSpeaking, activeApp: appId });
        break;
      case "io.github.prgrow.calldeck.camera-toggle":
        img = renderCameraKey({ activeApp: appId, flash: cameraFlash });
        break;
      case "io.github.prgrow.calldeck.hand-toggle":
        img = renderHandKey({ activeApp: appId, raised: handRaised });
        break;
      case "io.github.prgrow.calldeck.leave-call":
        img = renderLeaveKey({ activeApp: appId, armed: leaveArmMap.has(context) });
        break;
      case "io.github.prgrow.calldeck.call-status":
        img = renderOnAirKey({ inCall, activeApp: appId, elapsedLabel, muted: micMuted });
        break;
      case "io.github.prgrow.calldeck.mic-dial": {
        const appLabel = appId && CALL_APPS[appId] ? CALL_APPS[appId].short : "OS MIC";
        const liveCount = Math.max(0, micCount - micMutedCount);
        const partial = !micMuted && micCount > 1 && micMutedCount > 0 && liveCount > 0;
        send({
          event: "setFeedback",
          context,
          payload: {
            title: {
              value: micMuted ? `MUTED · ${appLabel}` : (partial ? `PARTIAL · ${appLabel}` : `MIC · ${appLabel}`),
              color: micMuted ? "#fca5a5" : (partial ? "#fde68a" : "#e2e8f0"),
            },
            value: {
              value: !micAvailable ? "N/A" : (micMuted ? "MUTED" : (partial ? `${liveCount}/${micCount} LIVE` : `${micVolume}%`)),
              color: micMuted ? "#f87171" : (partial ? "#fbbf24" : "#86efac"),
            },
            icon: renderDialMicIcon({ muted: micMuted || !micAvailable }),
            indicator: {
              value: micMuted || !micAvailable ? 0 : micVolume,
              bar_fill_c: micMuted ? "#ef4444" : (partial ? "#f59e0b" : "#22c55e"),
            },
          },
        });
        break;
      }
      case "io.github.prgrow.calldeck.speaker-dial": {
        send({
          event: "setFeedback",
          context,
          payload: {
            title: {
              value: spkMuted ? "AUDIO MUTED" : "CALL AUDIO",
              color: spkMuted ? "#fde68a" : "#e2e8f0",
            },
            value: {
              value: !spkAvailable ? "N/A" : (spkMuted ? "MUTED" : `${spkVolume}%`),
              color: spkMuted ? "#fbbf24" : "#7dd3fc",
            },
            icon: renderDialSpeakerIcon({ muted: spkMuted || !spkAvailable, volume: spkVolume }),
            indicator: {
              value: spkMuted || !spkAvailable ? 0 : spkVolume,
              bar_fill_c: spkMuted ? "#f59e0b" : "#38bdf8",
            },
          },
        });
        break;
      }
      default:
        break;
    }
    if (img) {
      send({ event: "setImage", context, payload: { image: img, target: 0 } });
    }
  }
  pushPiStatus();
}

// ---------------------------------------------------------------------------
// Profile Management
// ---------------------------------------------------------------------------
function switchDeviceToCallDeck(deviceId) {
  const dev = devices.get(deviceId);
  if (!dev) return;
  const spec = DEVICE_TYPE_MAP[dev.type];
  if (!spec) return;
  send({
    event: "switchToProfile",
    context: PLUGIN_UUID,
    device: deviceId,
    payload: { profile: spec.profile, page: 0 },
  });
}

function popDeviceProfile(deviceId) {
  send({
    event: "switchToProfile",
    context: PLUGIN_UUID,
    device: deviceId,
    payload: {},
  });
}

function installProfilesForAllDevices() {
  const installed = new Set(globalSettings.installed_decks || []);
  for (const [deviceId, dev] of devices.entries()) {
    const spec = DEVICE_TYPE_MAP[dev.type];
    if (!spec) continue;
    log(`Installing profile '${spec.profile}' for device ${deviceId} (${spec.id})`);
    switchDeviceToCallDeck(deviceId);
    installed.add(deviceId);
  }
  globalSettings.installed_decks = [...installed];
  saveGlobalSettings();
}

// ---------------------------------------------------------------------------
// Native Audio & Shortcut Dispatch (Windows CallBridge / macOS osascript)
// ---------------------------------------------------------------------------
function writeBridge(line) {
  if (bridgeProc && bridgeProc.stdin && !bridgeProc.stdin.destroyed) {
    bridgeProc.stdin.write(line + "\n");
  }
}

function sendMicCommand(mode) {
  if (IS_MAC) {
    if (mode === "toggle") mode = micMuted ? "unmute" : "mute";
    const vol = mode === "mute" ? 0 : Math.max(25, lastMacVolume || 75);
    execFile("osascript", ["-e", `set volume input volume ${vol}`], () => {
      micMuted = vol === 0;
      micVolume = vol;
      refreshAllKeys();
    });
    return;
  }
  if (mode === "toggle") writeBridge("MIC_TOGGLE");
  else if (mode === "mute") writeBridge("MIC_MUTE");
  else if (mode === "unmute") writeBridge("MIC_UNMUTE");
}

function sendMicVolumeDelta(deltaPct) {
  if (!deltaPct) return;
  if (IS_MAC) {
    const next = Math.max(0, Math.min(100, micVolume + deltaPct));
    execFile("osascript", ["-e", `set volume input volume ${next}`], () => {
      micVolume = next;
      micMuted = next === 0;
      if (next > 0) lastMacVolume = next;
      refreshAllKeys();
    });
    return;
  }
  writeBridge(`MIC_VOL_DELTA ${deltaPct}`);
}

function sendSpeakerCommand(mode, deltaPct = 0) {
  if (IS_MAC) {
    if (mode === "toggle") {
      const nextMuted = !spkMuted;
      execFile("osascript", ["-e", `set volume output muted ${nextMuted}`], () => {
        spkMuted = nextMuted;
        refreshAllKeys();
      });
    } else if (mode === "delta" && deltaPct) {
      const next = Math.max(0, Math.min(100, spkVolume + deltaPct));
      execFile("osascript", ["-e", `set volume output volume ${next}`], () => {
        spkVolume = next;
        refreshAllKeys();
      });
    }
    return;
  }
  if (mode === "toggle") writeBridge("SPK_TOGGLE");
  else if (mode === "delta" && deltaPct) writeBridge(`SPK_VOL_DELTA ${deltaPct}`);
}

function syncBridgeMicTarget() {
  if (IS_MAC) return;
  const target = (globalSettings.mic_target || "all").trim() || "all";
  writeBridge(`SET_MIC_TARGET ${target}`);
}

function dispatchAppAction(actionName) {
  const appId = resolvedAppId();
  if (!appId) {
    log(`Skipped '${actionName}': no active meeting app detected.`);
    return;
  }
  const combo = getShortcutFor(appId, actionName, IS_MAC);
  if (!combo) {
    log(`No shortcut defined for ${appId}.${actionName}`);
    return;
  }

  if (IS_MAC) {
    sendMacShortcut(appId, combo);
    return;
  }

  const hwnd = activeMeeting && activeMeeting.app === appId ? (activeMeeting.hwnd || 0) : 0;
  const restore = globalSettings.restore_focus !== false ? 1 : 0;
  writeBridge(`SEND_KEY ${hwnd} ${restore} ${combo}`);
  log(`Dispatched ${appId}.${actionName} (${combo}) to hwnd=${hwnd} (restore=${restore})`);
}

function sendMacShortcut(appId, combo) {
  const macAppNames = {
    teams: "Microsoft Teams",
    zoom: "zoom.us",
    discord: "Discord",
    slack: "Slack",
    webex: "Webex",
  };
  const parts = combo.split("+").map((p) => p.trim());
  const mainKey = parts.pop() || "";
  const modMap = {
    cmd: "command down",
    ctrl: "control down",
    shift: "shift down",
    option: "option down",
    alt: "option down",
  };
  const mods = parts.map((m) => modMap[m.toLowerCase()]).filter(Boolean);
  const usingClause = mods.length > 0 ? ` using {${mods.join(", ")}}` : "";
  const keyExpr = mainKey.toLowerCase() === "space"
    ? `key code 49${usingClause}`
    : `keystroke "${mainKey.toLowerCase()}"${usingClause}`;

  const activateLine = macAppNames[appId]
    ? `tell application "${macAppNames[appId]}" to activate\ndelay 0.08\n`
    : "";
  const script = `${activateLine}tell application "System Events" to ${keyExpr}`;
  execFile("osascript", ["-e", script], () => {});
}

// ---------------------------------------------------------------------------
// Snapshot Handling & Call Lifecycle
// ---------------------------------------------------------------------------
function onBridgeSnapshot(snap) {
  if (typeof snap.micAvailable === "boolean") micAvailable = snap.micAvailable;
  if (typeof snap.micMuted === "boolean") micMuted = snap.micMuted;
  if (typeof snap.micVolume === "number") {
    micVolume = snap.micVolume;
    if (IS_MAC && snap.micVolume > 0) lastMacVolume = snap.micVolume;
  }
  if (typeof snap.micCount === "number") micCount = snap.micCount;
  if (typeof snap.micMutedCount === "number") micMutedCount = snap.micMutedCount;
  if (typeof snap.micTargetMissing === "boolean") micTargetMissing = snap.micTargetMissing;
  if (typeof snap.micActiveName === "string") micActiveName = snap.micActiveName;
  if (Array.isArray(snap.mics)) micDevices = snap.mics;
  if (typeof snap.spkAvailable === "boolean") spkAvailable = snap.spkAvailable;
  if (typeof snap.spkMuted === "boolean") spkMuted = snap.spkMuted;
  if (typeof snap.spkVolume === "number") spkVolume = snap.spkVolume;

  const prevInCall = !!(activeMeeting && activeMeeting.inCall);
  activeMeeting = selectActiveMeeting(snap.windows || []);
  const nextInCall = !!(activeMeeting && activeMeeting.inCall);

  if (nextInCall && !prevInCall) {
    callStartedAt = Date.now();
    handRaised = false;
    log(`Live call detected: ${activeMeeting.app} ("${activeMeeting.title}")`);
    if (globalSettings.auto_switch_on_call) {
      const decksOff = new Set(globalSettings.decks_off || []);
      for (const [deviceId, dev] of devices.entries()) {
        if (decksOff.has(deviceId) || !DEVICE_TYPE_MAP[dev.type]) continue;
        switchDeviceToCallDeck(deviceId);
      }
      autoSwitchedIntoCall = true;
    }
  } else if (!nextInCall && prevInCall) {
    log("Live call ended.");
    callStartedAt = null;
    handRaised = false;
    if (globalSettings.auto_switch_on_call && globalSettings.return_on_end && autoSwitchedIntoCall) {
      const decksOff = new Set(globalSettings.decks_off || []);
      for (const [deviceId, dev] of devices.entries()) {
        if (decksOff.has(deviceId) || !DEVICE_TYPE_MAP[dev.type]) continue;
        popDeviceProfile(deviceId);
      }
      autoSwitchedIntoCall = false;
    }
  }

  refreshAllKeys();
}

function startWindowsBridge() {
  const exePath = path.join(__dirname, "call-bridge.exe");
  if (!fs.existsSync(exePath)) {
    log(`ERROR: Missing ${exePath}`);
    return;
  }
  bridgeProc = spawn(exePath, [], { windowsHide: true, stdio: ["pipe", "pipe", "pipe"] });
  syncBridgeMicTarget();
  let buf = "";
  bridgeProc.stdout.setEncoding("utf8");
  bridgeProc.stdout.on("data", (chunk) => {
    buf += chunk;
    let nl;
    while ((nl = buf.indexOf("\n")) !== -1) {
      const line = buf.slice(0, nl).trim();
      buf = buf.slice(nl + 1);
      if (!line) continue;
      try {
        onBridgeSnapshot(JSON.parse(line));
      } catch {
        // Ignore partial line
      }
    }
  });
  bridgeProc.stderr.on("data", (d) => log(`bridge stderr: ${d.toString().trim()}`));
  bridgeProc.on("exit", (code) => {
    log(`call-bridge exited (code=${code}); restarting in 3s`);
    bridgeProc = null;
    setTimeout(startBridge, 3000);
  });
}

function startMacBridge() {
  const jxa = `
    const app = Application.currentApplication();
    app.includeStandardAdditions = true;
    const vs = app.getVolumeSettings();
    const inVol = Number(vs.inputVolume || 0);
    const outVol = Number(vs.outputVolume || 0);
    const outMuted = !!vs.outputMuted;
    const se = Application("System Events");
    const wins = [];
    const watched = ["Microsoft Teams", "zoom.us", "Discord", "Slack", "Webex", "Google Chrome", "Safari", "Microsoft Edge", "Brave Browser", "Arc"];
    try {
      const procs = se.applicationProcesses.whose({ backgroundOnly: false })();
      for (const p of procs) {
        const name = p.name();
        const fg = !!p.frontmost();
        if (!fg && !watched.includes(name)) continue;
        try {
          const wlist = p.windows();
          for (const w of wlist) {
            const t = w.name() || "";
            if (t) wins.push({ hwnd: 0, process: name, title: t, foreground: fg });
          }
        } catch (e) {}
      }
    } catch (e) {}
    JSON.stringify({ micAvailable: true, micMuted: inVol === 0, micVolume: inVol, spkAvailable: true, spkMuted: outMuted, spkVolume: outVol, windows: wins });
  `;

  const poll = () => {
    execFile("osascript", ["-l", "JavaScript", "-e", jxa], { timeout: 2500 }, (_err, stdout) => {
      const raw = (stdout || "").trim();
      if (raw) {
        try {
          onBridgeSnapshot(JSON.parse(raw));
        } catch {}
      }
      setTimeout(poll, 700);
    });
  };
  poll();
}

function startBridge() {
  if (bridgeProc) return;
  if (IS_MAC) startMacBridge();
  else startWindowsBridge();
}

// 1-second timer to keep ON AIR call duration ticking smoothly
setInterval(() => {
  if (callStartedAt && activeKeys.size > 0) {
    refreshAllKeys();
  }
}, 1000);

// ---------------------------------------------------------------------------
// Stream Deck Event Handling
// ---------------------------------------------------------------------------
function clearLeaveArm(context) {
  const existing = leaveArmMap.get(context);
  if (existing) {
    clearTimeout(existing.timer);
    leaveArmMap.delete(context);
  }
}

function handleMessage(msg) {
  switch (msg.event) {
    case "didReceiveGlobalSettings": {
      const incoming = (msg.payload && msg.payload.settings) || {};
      globalSettings = { ...DEFAULT_GLOBAL_SETTINGS, ...incoming };
      const firstLoad = !globalSettingsLoaded;
      globalSettingsLoaded = true;
      syncBridgeMicTarget();
      refreshAllKeys();
      if (firstLoad) {
        const installed = new Set(globalSettings.installed_decks || []);
        const missing = [...devices.keys()].filter(
          (id) => !installed.has(id) && DEVICE_TYPE_MAP[devices.get(id).type]
        );
        if (missing.length > 0) {
          for (const id of missing) {
            switchDeviceToCallDeck(id);
            installed.add(id);
          }
          globalSettings.installed_decks = [...installed];
          saveGlobalSettings();
        }
      }
      break;
    }

    case "deviceDidConnect": {
      if (msg.device && msg.deviceInfo) {
        devices.set(msg.device, { id: msg.device, ...msg.deviceInfo });
        if (globalSettingsLoaded) {
          const installed = new Set(globalSettings.installed_decks || []);
          if (!installed.has(msg.device) && DEVICE_TYPE_MAP[msg.deviceInfo.type]) {
            switchDeviceToCallDeck(msg.device);
            installed.add(msg.device);
            globalSettings.installed_decks = [...installed];
            saveGlobalSettings();
          }
        }
        pushPiStatus();
      }
      break;
    }

    case "deviceDidDisconnect": {
      if (msg.device) {
        devices.delete(msg.device);
        pushPiStatus();
      }
      break;
    }

    case "willAppear": {
      activeKeys.set(msg.context, {
        action: msg.action,
        device: msg.device,
        settings: (msg.payload && msg.payload.settings) || {},
      });
      refreshAllKeys();
      break;
    }

    case "willDisappear": {
      activeKeys.delete(msg.context);
      clearLeaveArm(msg.context);
      break;
    }

    case "keyDown": {
      if (msg.action === "io.github.prgrow.calldeck.mic-toggle") {
        const mode = globalSettings.mute_mode || "hardware";
        if (mode === "hardware" || mode === "hybrid") sendMicCommand("toggle");
        if (mode === "app" || mode === "hybrid") dispatchAppAction("mute");
      } else if (msg.action === "io.github.prgrow.calldeck.ptt") {
        pttSpeaking = true;
        sendMicCommand("unmute");
        refreshAllKeys();
      } else if (msg.action === "io.github.prgrow.calldeck.camera-toggle") {
        dispatchAppAction("camera");
        cameraFlash = true;
        refreshAllKeys();
        if (cameraFlashTimer) clearTimeout(cameraFlashTimer);
        cameraFlashTimer = setTimeout(() => {
          cameraFlash = false;
          refreshAllKeys();
        }, 450);
      } else if (msg.action === "io.github.prgrow.calldeck.hand-toggle") {
        dispatchAppAction("hand");
        handRaised = !handRaised;
        refreshAllKeys();
      } else if (msg.action === "io.github.prgrow.calldeck.leave-call") {
        const guard = globalSettings.double_tap_leave !== false;
        if (guard && !leaveArmMap.has(msg.context)) {
          const timer = setTimeout(() => {
            leaveArmMap.delete(msg.context);
            refreshAllKeys();
          }, 3000);
          leaveArmMap.set(msg.context, { timer });
          refreshAllKeys();
        } else {
          clearLeaveArm(msg.context);
          dispatchAppAction("leave");
          refreshAllKeys();
        }
      } else if (msg.action === "io.github.prgrow.calldeck.call-status") {
        if (!IS_MAC) writeBridge("PING");
        if (callStartedAt) callStartedAt = Date.now();
        refreshAllKeys();
      }
      break;
    }

    case "keyUp": {
      if (msg.action === "io.github.prgrow.calldeck.ptt") {
        pttSpeaking = false;
        sendMicCommand("mute");
        refreshAllKeys();
      }
      break;
    }

    case "dialRotate": {
      const ticks = Number((msg.payload && msg.payload.ticks) || 0);
      const step = Math.max(1, Math.min(20, Number(globalSettings.dial_step || 4)));
      if (msg.action === "io.github.prgrow.calldeck.mic-dial") {
        sendMicVolumeDelta(ticks * step);
      } else if (msg.action === "io.github.prgrow.calldeck.speaker-dial") {
        sendSpeakerCommand("delta", ticks * step);
      }
      break;
    }

    case "dialDown":
    case "touchTap": {
      if (msg.action === "io.github.prgrow.calldeck.mic-dial") {
        const mode = globalSettings.mute_mode || "hardware";
        if (mode === "hardware" || mode === "hybrid") sendMicCommand("toggle");
        if (mode === "app" || mode === "hybrid") dispatchAppAction("mute");
      } else if (msg.action === "io.github.prgrow.calldeck.speaker-dial") {
        sendSpeakerCommand("toggle");
      }
      break;
    }

    case "propertyInspectorDidAppear": {
      activePiContext = msg.context;
      pushPiStatus();
      break;
    }

    case "propertyInspectorDidDisappear": {
      if (activePiContext === msg.context) activePiContext = null;
      break;
    }

    case "sendToPlugin": {
      const p = msg.payload || {};
      if (p.install_profiles) {
        installProfilesForAllDevices();
      } else if (p.test_mic_toggle) {
        sendMicCommand("toggle");
      } else if (p.refresh_now) {
        if (!IS_MAC) writeBridge("PING");
        refreshAllKeys();
      }
      break;
    }

    default:
      break;
  }
}

function connect() {
  if (!PORT || !PLUGIN_UUID || !REGISTER_EVENT) {
    console.error("CallDeck must be launched by Elgato Stream Deck.");
    process.exit(1);
  }
  ws = new WebSocket(`ws://127.0.0.1:${PORT}`);

  ws.addEventListener("open", () => {
    log(`Connected to Stream Deck on port ${PORT} (${OS_TAG})`);
    send({ event: REGISTER_EVENT, uuid: PLUGIN_UUID });
    send({ event: "getGlobalSettings", context: PLUGIN_UUID });
    startBridge();
  });

  ws.addEventListener("message", (evt) => {
    try {
      handleMessage(JSON.parse(evt.data));
    } catch (err) {
      log(`Message parse error: ${err.message}`);
    }
  });

  ws.addEventListener("close", () => {
    log("Disconnected from Stream Deck; shutting down.");
    if (bridgeProc) {
      try { bridgeProc.kill(); } catch {}
    }
    process.exit(0);
  });

  ws.addEventListener("error", (err) => {
    log(`WebSocket error: ${err.message || err}`);
  });
}

connect();
