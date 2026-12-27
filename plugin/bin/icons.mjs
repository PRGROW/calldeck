/**
 * Dynamic 144x144 dark-glass SVG key renderers for all 6 CallDeck actions.
 * Rendered natively by Elgato Stream Deck with zero external dependencies.
 */

import { CALL_APPS } from "./detector.mjs";

function escXml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function toDataUri(svg) {
  return "data:image/svg+xml;base64," + Buffer.from(svg, "utf8").toString("base64");
}

function frameSvg({ accent, topBarColor, bgTop = "#161c22", bgBot = "#0b0f14", strokeWidth = 2.6, body }) {
  return toDataUri(`<svg xmlns="http://www.w3.org/2000/svg" width="144" height="144" viewBox="0 0 144 144">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${bgTop}"/>
      <stop offset="100%" stop-color="${bgBot}"/>
    </linearGradient>
  </defs>
  <rect width="144" height="144" fill="url(#bg)"/>
  <rect x="5" y="5" width="134" height="134" rx="16" fill="none" stroke="${accent}" stroke-opacity="0.72" stroke-width="${strokeWidth}"/>
  <rect x="44" y="11" width="56" height="5" rx="2.5" fill="${topBarColor || accent}"/>
  ${body}
</svg>`);
}

function appBadgeSvg(appId, y = 22) {
  const meta = appId ? CALL_APPS[appId] : null;
  const label = meta ? meta.short : "OS MIC";
  const color = meta ? meta.color : "#94a3b8";
  return `
  <rect x="34" y="${y}" width="76" height="20" rx="10" fill="#111821" stroke="${color}" stroke-opacity="0.75" stroke-width="1.5"/>
  <text x="72" y="${y + 14}" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="11" font-weight="800" letter-spacing="0.9" fill="${color}">${escXml(label)}</text>`;
}

/** 1. Universal Mic Mute Toggle — bright RED when ALL targeted mics muted, AMBER if partial, GREEN when live */
export function renderMicKey({
  muted,
  activeApp,
  available = true,
  partial = false,
  liveCount = 0,
  totalCount = 0,
  missingTarget = false,
}) {
  if (!available) {
    return frameSvg({
      accent: "#64748b",
      body: `
        ${appBadgeSvg(activeApp, 22)}
        <text x="72" y="84" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="18" font-weight="800" fill="#cbd5e1">NO MIC</text>
        <text x="72" y="122" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" fill="#94a3b8">${missingTarget ? "Mic Offline" : "Check Audio"}</text>`,
    });
  }

  const isPartial = !muted && partial && totalCount > 1 && liveCount > 0 && liveCount < totalCount;
  const accent = muted ? "#ef4444" : (isPartial ? "#f59e0b" : "#22c55e");
  const bgTop = muted ? "#2c1115" : (isPartial ? "#2e2109" : "#0f2419");
  const bgBot = muted ? "#14080a" : (isPartial ? "#161004" : "#09120d");
  const stateLabel = muted ? "MUTED" : (isPartial ? `${liveCount}/${totalCount} LIVE` : "LIVE");
  const labelColor = muted ? "#fca5a5" : (isPartial ? "#fde68a" : "#86efac");
  const labelSize = isPartial ? 15 : 17;

  const micGlyph = `
    <rect x="61" y="48" width="22" height="34" rx="11" fill="${muted ? "none" : accent}" fill-opacity="${muted ? "0" : "0.22"}" stroke="${accent}" stroke-width="3.5"/>
    <path d="M51 70 C51 86, 93 86, 93 70" fill="none" stroke="${accent}" stroke-width="3.5" stroke-linecap="round"/>
    <line x1="72" y1="84" x2="72" y2="96" stroke="${accent}" stroke-width="3.5" stroke-linecap="round"/>
    <line x1="60" y1="96" x2="84" y2="96" stroke="${accent}" stroke-width="3.5" stroke-linecap="round"/>
    ${muted ? `<line x1="46" y1="48" x2="98" y2="96" stroke="#ff5c5c" stroke-width="5" stroke-linecap="round"/>` : ""}`;

  return frameSvg({
    accent,
    bgTop,
    bgBot,
    strokeWidth: 3.4,
    body: `
      ${appBadgeSvg(activeApp, 21)}
      ${micGlyph}
      <text x="72" y="124" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="${labelSize}" font-weight="900" letter-spacing="1.0" fill="${labelColor}">${stateLabel}</text>`,
  });
}

/** 2. Push-to-Talk Key (Hold to speak, release to mute) */
export function renderPttKey({ speaking, activeApp }) {
  const accent = speaking ? "#06b6d4" : "#64748b";
  const bgTop = speaking ? "#0d2830" : "#161c22";
  const bgBot = speaking ? "#071418" : "#0c1015";
  const label = speaking ? "SPEAKING" : "HOLD PTT";

  const waves = speaking
    ? `<path d="M40 62 C33 70, 33 80, 40 88" fill="none" stroke="#22d3ee" stroke-width="3.2" stroke-linecap="round"/>
       <path d="M104 62 C111 70, 111 80, 104 88" fill="none" stroke="#22d3ee" stroke-width="3.2" stroke-linecap="round"/>`
    : "";

  return frameSvg({
    accent,
    bgTop,
    bgBot,
    strokeWidth: speaking ? 3.6 : 2.4,
    body: `
      ${appBadgeSvg(activeApp, 21)}
      ${waves}
      <rect x="61" y="49" width="22" height="32" rx="11" fill="${speaking ? "#06b6d4" : "none"}" fill-opacity="0.28" stroke="${accent}" stroke-width="3.4"/>
      <path d="M51 71 C51 86, 93 86, 93 71" fill="none" stroke="${accent}" stroke-width="3.4" stroke-linecap="round"/>
      <line x1="72" y1="84" x2="72" y2="95" stroke="${accent}" stroke-width="3.4" stroke-linecap="round"/>
      <text x="72" y="124" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="800" letter-spacing="0.8" fill="${speaking ? "#67e8f9" : "#cbd5e1"}">${label}</text>`,
  });
}

/** 3. Universal Camera Toggle */
export function renderCameraKey({ activeApp, flash = false }) {
  const meta = activeApp ? CALL_APPS[activeApp] : null;
  const accent = flash ? "#38bdf8" : (meta ? meta.color : "#0ea5e9");
  return frameSvg({
    accent,
    bgTop: flash ? "#102838" : "#161c22",
    body: `
      ${appBadgeSvg(activeApp, 21)}
      <rect x="38" y="54" width="46" height="36" rx="8" fill="${accent}" fill-opacity="0.18" stroke="${accent}" stroke-width="3.4"/>
      <polygon points="86,65 106,55 106,89 86,79" fill="${accent}" fill-opacity="0.28" stroke="${accent}" stroke-width="3.2" stroke-linejoin="round"/>
      <circle cx="52" cy="66" r="4" fill="${accent}"/>
      <text x="72" y="122" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="15" font-weight="800" fill="#f1f5f9">CAMERA</text>`,
  });
}

/** 4. Universal Raise Hand */
export function renderHandKey({ activeApp, raised = false }) {
  const accent = raised ? "#f59e0b" : "#fbbf24";
  const bgTop = raised ? "#2e220b" : "#161c22";
  return frameSvg({
    accent,
    bgTop,
    strokeWidth: raised ? 3.5 : 2.5,
    body: `
      ${appBadgeSvg(activeApp, 21)}
      <path d="M58 92 L58 60 C58 55, 65 55, 65 60 L65 70 L65 52 C65 47, 72 47, 72 52 L72 69 L72 54 C72 49, 79 49, 79 54 L79 71 L79 60 C79 56, 86 56, 86 60 L86 80 C86 92, 78 98, 69 98 C61 98, 56 93, 52 84 L48 74 C46 70, 52 67, 55 71 L58 76"
            fill="${accent}" fill-opacity="${raised ? "0.35" : "0.14"}" stroke="${accent}" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round"/>
      <text x="72" y="123" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="800" fill="${raised ? "#fde68a" : "#e2e8f0"}">${raised ? "HAND UP" : "RAISE HAND"}</text>`,
  });
}

/** 5. Safe Leave Call (Double-Tap Confirmation Guard) */
export function renderLeaveKey({ activeApp, armed = false }) {
  const accent = armed ? "#ff3b3b" : "#f43f5e";
  const bgTop = armed ? "#3d0d12" : "#221014";
  const bgBot = armed ? "#1a0507" : "#0e080a";
  const label = armed ? "TAP AGAIN" : "LEAVE CALL";
  return frameSvg({
    accent,
    bgTop,
    bgBot,
    strokeWidth: armed ? 4.0 : 2.6,
    body: `
      ${appBadgeSvg(activeApp, 21)}
      <path d="M40 76 C56 60, 88 60, 104 76" fill="none" stroke="${accent}" stroke-width="8" stroke-linecap="round"/>
      <rect x="36" y="72" width="16" height="14" rx="5" fill="${accent}"/>
      <rect x="92" y="72" width="16" height="14" rx="5" fill="${accent}"/>
      <text x="72" y="123" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="900" letter-spacing="0.6" fill="${armed ? "#fecaca" : "#fda4af"}">${label}</text>`,
  });
}

/** 6. Live ON AIR Status & Call Timer */
export function renderOnAirKey({ inCall, activeApp, elapsedLabel, muted }) {
  const meta = activeApp ? CALL_APPS[activeApp] : null;
  const accent = inCall ? "#ef4444" : (meta ? meta.color : "#475569");
  const bgTop = inCall ? "#2b1014" : "#151b22";
  const bgBot = inCall ? "#120709" : "#0b0f14";
  const pillText = inCall ? "ON AIR" : (meta ? "READY" : "STANDBY");
  const mainText = inCall ? (elapsedLabel || "00:00") : (meta ? meta.short : "NO CALL");
  const subText = inCall ? (meta ? `${meta.short}${muted ? " · MUTE" : ""}` : "LIVE CALL") : (muted ? "MIC MUTED" : "MIC READY");

  return frameSvg({
    accent,
    bgTop,
    bgBot,
    strokeWidth: inCall ? 3.5 : 2.4,
    body: `
      <rect x="30" y="24" width="84" height="23" rx="11.5" fill="${inCall ? "#450a0a" : "#131c26"}" stroke="${accent}" stroke-width="1.8"/>
      ${inCall ? `<circle cx="44" cy="35.5" r="4.5" fill="#ff4d4d"/>` : ""}
      <text x="${inCall ? 77 : 72}" y="39.5" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="12" font-weight="900" letter-spacing="1.0" fill="${inCall ? "#fca5a5" : accent}">${escXml(pillText)}</text>
      <text x="72" y="86" text-anchor="middle" font-family="Consolas, Menlo, monospace" font-size="${mainText.length > 6 ? 20 : 25}" font-weight="800" fill="#f8fafc">${escXml(mainText)}</text>
      <text x="72" y="121" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="13" font-weight="700" fill="${muted ? "#f87171" : "#94a3b8"}">${escXml(subText)}</text>`,
  });
}

/** 7. Stream Deck + Touchstrip Mic Icon (72x72 transparent SVG) */
export function renderDialMicIcon({ muted }) {
  const accent = muted ? "#ef4444" : "#22c55e";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 72 72">
  <rect x="26" y="10" width="20" height="30" rx="10" fill="${muted ? "none" : accent}" fill-opacity="${muted ? "0" : "0.25"}" stroke="${accent}" stroke-width="4"/>
  <path d="M16 32 C16 48, 56 48, 56 32" fill="none" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>
  <line x1="36" y1="46" x2="36" y2="60" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>
  <line x1="24" y1="60" x2="48" y2="60" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>
  ${muted ? `<line x1="12" y1="12" x2="60" y2="60" stroke="#ff5c5c" stroke-width="5.5" stroke-linecap="round"/>` : ""}
</svg>`;
  return toDataUri(svg);
}

/** 8. Stream Deck + Touchstrip Speaker Icon (72x72 transparent SVG) */
export function renderDialSpeakerIcon({ muted, volume = 50 }) {
  const accent = muted ? "#f59e0b" : "#38bdf8";
  const waves = muted
    ? `<line x1="46" y1="24" x2="62" y2="48" stroke="#fbbf24" stroke-width="4.5" stroke-linecap="round"/>
       <line x1="62" y1="24" x2="46" y2="48" stroke="#fbbf24" stroke-width="4.5" stroke-linecap="round"/>`
    : `${volume > 0 ? `<path d="M46 27 C52 32, 52 40, 46 45" fill="none" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>` : ""}
       ${volume > 45 ? `<path d="M53 19 C63 28, 63 44, 53 53" fill="none" stroke="${accent}" stroke-width="4" stroke-linecap="round"/>` : ""}`;

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 72 72">
  <polygon points="10,27 23,27 38,14 38,58 23,45 10,45" fill="${accent}" fill-opacity="0.22" stroke="${accent}" stroke-width="4" stroke-linejoin="round"/>
  ${waves}
</svg>`;
  return toDataUri(svg);
}
