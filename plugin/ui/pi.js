/* CallDeck Property Inspector Controller (zero dependencies) */

let ws = null;
let piUUID = null;
let actionUUID = null;

let globalSettings = {
  mute_mode: "hardware",
  mic_target: "all",
  preferred_app: "auto",
  restore_focus: true,
  double_tap_leave: true,
  auto_switch_on_call: false,
  return_on_end: true,
  dial_step: 4,
  decks_off: [],
  installed_decks: [],
};
let connectedDevices = [];
let knownMics = [];
let lastMicsSig = "";

const DEVICE_LABELS = {
  0: "Stream Deck MK.2 / Classic",
  1: "Stream Deck Mini",
  2: "Stream Deck XL",
  7: "Stream Deck +",
  9: "Stream Deck Neo",
};

function send(obj) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(obj));
  }
}

function saveGlobal() {
  send({
    event: "setGlobalSettings",
    context: piUUID,
    payload: globalSettings,
  });
}

function renderMicTargetOptions() {
  const sel = document.getElementById("micTarget");
  const grp = document.getElementById("specificMicsGroup");
  if (!sel || !grp) return;

  const target = globalSettings.mic_target || "all";
  const sig = knownMics.map((m) => `${m.id}|${m.name}|${m.isDefault ? 1 : 0}|${m.isComm ? 1 : 0}`).join(";;") + "::" + target;
  if (sig !== lastMicsSig) {
    lastMicsSig = sig;
    grp.innerHTML = "";
    const seenIds = new Set();
    for (const m of knownMics) {
      seenIds.add(m.id);
      const opt = document.createElement("option");
      opt.value = m.id;
      const tags = [];
      if (m.isComm) tags.push("Comm");
      else if (m.isDefault) tags.push("Default");
      opt.textContent = tags.length > 0 ? `${m.name} [${tags.join("/")}]` : m.name;
      grp.appendChild(opt);
    }
    const isPreset = target === "all" || target === "default_comm" || target === "default_console";
    if (!isPreset && !seenIds.has(target)) {
      const opt = document.createElement("option");
      opt.value = target;
      opt.textContent = "Saved Microphone (Offline)";
      grp.appendChild(opt);
    }
    grp.style.display = grp.children.length > 0 ? "" : "none";
  }
  sel.value = target;
}

function renderForm() {
  renderMicTargetOptions();
  document.getElementById("muteMode").value = globalSettings.mute_mode || "hardware";
  document.getElementById("preferredApp").value = globalSettings.preferred_app || "auto";
  document.getElementById("restoreFocus").checked = globalSettings.restore_focus !== false;
  document.getElementById("doubleTapLeave").checked = globalSettings.double_tap_leave !== false;
  document.getElementById("dialStep").value = Number(globalSettings.dial_step || 4);
  document.getElementById("autoSwitchOnCall").checked = !!globalSettings.auto_switch_on_call;
  document.getElementById("returnOnEnd").checked = globalSettings.return_on_end !== false;
  renderDecks();
}

function renderDecks() {
  const box = document.getElementById("deckList");
  const supported = connectedDevices.filter((d) => DEVICE_LABELS[d.type] !== undefined);
  if (supported.length === 0) {
    box.innerHTML = '<span class="hint">No supported Stream Deck detected yet.</span>';
    return;
  }
  const offSet = new Set(globalSettings.decks_off || []);
  box.innerHTML = "";
  for (const dev of supported) {
    const label = document.createElement("label");
    label.className = "check";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = !offSet.has(dev.id);
    cb.addEventListener("change", () => {
      const next = new Set(globalSettings.decks_off || []);
      if (cb.checked) next.delete(dev.id);
      else next.add(dev.id);
      globalSettings.decks_off = [...next];
      saveGlobal();
    });
    const span = document.createElement("span");
    span.textContent = `${dev.name || DEVICE_LABELS[dev.type]} (${DEVICE_LABELS[dev.type]})`;
    label.appendChild(cb);
    label.appendChild(span);
    box.appendChild(label);
  }
}

function updateLiveStatus(p) {
  if (!p) return;

  if (p.osTag === "macOS") {
    const row = document.getElementById("micTargetRow");
    if (row) row.style.display = "none";
  }
  if (Array.isArray(p.mics)) {
    knownMics = p.mics;
    renderMicTargetOptions();
  }

  const micEl = document.getElementById("micBadge");
  const total = Number(p.micCount || 0);
  const mutedCount = Number(p.micMutedCount || 0);
  const liveCount = Math.max(0, total - mutedCount);
  const isPartial = !p.micMuted && total > 1 && mutedCount > 0 && liveCount > 0;

  if (!p.micAvailable) {
    micEl.textContent = p.micTargetMissing ? "MIC OFFLINE" : "NO MIC DETECTED";
    micEl.className = "pill idle";
  } else if (p.micMuted) {
    micEl.textContent = total > 1 ? `ALL MICS MUTED (${total}/${total})` : `MIC MUTED (${p.micVolume ?? 0}%)`;
    micEl.className = "pill muted";
  } else if (isPartial) {
    micEl.textContent = `PARTIAL: ${liveCount}/${total} LIVE`;
    micEl.className = "pill partial";
  } else {
    micEl.textContent = total > 1 ? `ALL MICS LIVE (${total})` : `MIC LIVE (${p.micVolume ?? 100}%)`;
    micEl.className = "pill";
  }

  const micTargetEl = document.getElementById("micTargetInfo");
  if (micTargetEl) {
    const controlling = p.osTag === "macOS"
      ? "macOS System Input Volume"
      : (p.micActiveName || "All Active Mics");
    const txt = `Controlling: ${controlling}`;
    micTargetEl.textContent = txt;
    micTargetEl.title = txt;
  }

  const callEl = document.getElementById("callBadge");
  if (p.inCall) {
    callEl.textContent = `ON AIR · ${p.elapsed || "00:00"}`;
    callEl.className = "pill onair";
  } else if (p.activeApp) {
    callEl.textContent = p.activeAppName || p.activeApp;
    callEl.className = "pill";
  } else {
    callEl.textContent = "STANDBY";
    callEl.className = "pill idle";
  }

  const titleEl = document.getElementById("meetingTitle");
  const txt = p.meetingTitle ? `${p.activeAppName}: ${p.meetingTitle}` : "No active meeting detected";
  titleEl.textContent = txt;
  titleEl.title = txt;

  if (Array.isArray(p.devices)) {
    connectedDevices = p.devices;
    renderDecks();
  }
}

function wireEvents() {
  document.getElementById("micTarget").addEventListener("change", (e) => {
    globalSettings.mic_target = e.target.value;
    saveGlobal();
  });
  document.getElementById("muteMode").addEventListener("change", (e) => {
    globalSettings.mute_mode = e.target.value;
    saveGlobal();
  });
  document.getElementById("preferredApp").addEventListener("change", (e) => {
    globalSettings.preferred_app = e.target.value;
    saveGlobal();
  });
  document.getElementById("restoreFocus").addEventListener("change", (e) => {
    globalSettings.restore_focus = e.target.checked;
    saveGlobal();
  });
  document.getElementById("doubleTapLeave").addEventListener("change", (e) => {
    globalSettings.double_tap_leave = e.target.checked;
    saveGlobal();
  });
  document.getElementById("dialStep").addEventListener("change", (e) => {
    const v = Math.max(1, Math.min(20, parseInt(e.target.value, 10) || 4));
    globalSettings.dial_step = v;
    e.target.value = v;
    saveGlobal();
  });
  document.getElementById("autoSwitchOnCall").addEventListener("change", (e) => {
    globalSettings.auto_switch_on_call = e.target.checked;
    saveGlobal();
  });
  document.getElementById("returnOnEnd").addEventListener("change", (e) => {
    globalSettings.return_on_end = e.target.checked;
    saveGlobal();
  });

  document.getElementById("installBtn").addEventListener("click", () => {
    send({
      event: "sendToPlugin",
      action: actionUUID,
      context: piUUID,
      payload: { install_profiles: true },
    });
  });
  document.getElementById("testMicBtn").addEventListener("click", () => {
    send({
      event: "sendToPlugin",
      action: actionUUID,
      context: piUUID,
      payload: { test_mic_toggle: true },
    });
  });
  document.getElementById("refreshBtn").addEventListener("click", () => {
    send({
      event: "sendToPlugin",
      action: actionUUID,
      context: piUUID,
      payload: { refresh_now: true },
    });
  });
}

window.connectElgatoStreamDeckSocket = function (
  inPort,
  inPropertyInspectorUUID,
  inRegisterEvent,
  inInfo,
  inActionInfo
) {
  piUUID = inPropertyInspectorUUID;
  try {
    const info = JSON.parse(inInfo);
    if (Array.isArray(info.devices)) connectedDevices = info.devices;
  } catch {}
  try {
    const act = JSON.parse(inActionInfo);
    actionUUID = act.action;
  } catch {}

  renderForm();

  ws = new WebSocket(`ws://127.0.0.1:${inPort}`);
  ws.addEventListener("open", () => {
    send({ event: inRegisterEvent, uuid: piUUID });
    send({ event: "getGlobalSettings", context: piUUID });
  });
  ws.addEventListener("message", (evt) => {
    let msg;
    try { msg = JSON.parse(evt.data); } catch { return; }
    if (msg.event === "didReceiveGlobalSettings") {
      globalSettings = { ...globalSettings, ...((msg.payload && msg.payload.settings) || {}) };
      renderForm();
    } else if (msg.event === "sendToPropertyInspector") {
      updateLiveStatus(msg.payload);
    }
  });
};

document.addEventListener("DOMContentLoaded", wireEvents);
