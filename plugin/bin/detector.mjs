/**
 * Meeting platform detector & cross-platform shortcut catalog for CallDeck.
 * Detects active calls across Microsoft Teams, Zoom, Google Meet, Discord,
 * Slack Huddles, and Webex locally from window titles & process names.
 */

export const CALL_APPS = {
  teams: {
    id: "teams",
    name: "Microsoft Teams",
    short: "TEAMS",
    color: "#6366f1",
    shortcuts: {
      win: {
        mute: "Ctrl+Shift+M",
        camera: "Ctrl+Shift+O",
        hand: "Ctrl+Shift+K",
        leave: "Ctrl+Shift+H",
      },
      mac: {
        mute: "Cmd+Shift+M",
        camera: "Cmd+Shift+O",
        hand: "Cmd+Shift+K",
        leave: "Cmd+Shift+H",
      },
    },
  },
  zoom: {
    id: "zoom",
    name: "Zoom",
    short: "ZOOM",
    color: "#3b82f6",
    shortcuts: {
      win: {
        mute: "Alt+A",
        camera: "Alt+V",
        hand: "Alt+Y",
        leave: "Alt+Q",
      },
      mac: {
        mute: "Cmd+Shift+A",
        camera: "Cmd+Shift+V",
        hand: "Option+Y",
        leave: "Cmd+W",
      },
    },
  },
  meet: {
    id: "meet",
    name: "Google Meet",
    short: "MEET",
    color: "#14b8a6",
    shortcuts: {
      win: {
        mute: "Ctrl+D",
        camera: "Ctrl+E",
        hand: "Ctrl+Alt+H",
        leave: "Ctrl+W",
      },
      mac: {
        mute: "Cmd+D",
        camera: "Cmd+E",
        hand: "Ctrl+Cmd+H",
        leave: "Cmd+W",
      },
    },
  },
  discord: {
    id: "discord",
    name: "Discord",
    short: "DISCORD",
    color: "#8b5cf6",
    shortcuts: {
      win: {
        mute: "Ctrl+Shift+M",
        camera: "Ctrl+Shift+V",
        hand: "",
        leave: "Ctrl+Shift+D",
      },
      mac: {
        mute: "Cmd+Shift+M",
        camera: "Cmd+Shift+V",
        hand: "",
        leave: "Cmd+Shift+D",
      },
    },
  },
  slack: {
    id: "slack",
    name: "Slack Huddle",
    short: "SLACK",
    color: "#ec4899",
    shortcuts: {
      win: {
        mute: "Ctrl+Shift+Space",
        camera: "Ctrl+Shift+V",
        hand: "",
        leave: "Ctrl+Shift+H",
      },
      mac: {
        mute: "Cmd+Shift+Space",
        camera: "Cmd+Shift+V",
        hand: "",
        leave: "Cmd+Shift+H",
      },
    },
  },
  webex: {
    id: "webex",
    name: "Webex",
    short: "WEBEX",
    color: "#10b981",
    shortcuts: {
      win: {
        mute: "Ctrl+M",
        camera: "Ctrl+Shift+V",
        hand: "Ctrl+Shift+R",
        leave: "Ctrl+L",
      },
      mac: {
        mute: "Cmd+Shift+M",
        camera: "Cmd+Shift+V",
        hand: "Cmd+Shift+R",
        leave: "Cmd+L",
      },
    },
  },
};

const BROWSER_PROCS = new Set([
  "chrome",
  "msedge",
  "brave",
  "firefox",
  "vivaldi",
  "opera",
  "arc",
  "zen",
  "chromium",
  "chrome_proxy",
  "msedge_proxy",
  "google chrome",
  "microsoft edge",
  "brave browser",
  "safari",
  "orion",
]);

function normProc(proc) {
  return String(proc || "").trim().toLowerCase().replace(/\.exe$/i, "");
}

/**
 * Evaluate a single open window { hwnd?, process, title, foreground? } and return
 * { app, inCall, priority, hwnd, process, title } or null.
 *
 * `inCall === true` means strong evidence of an active live meeting/huddle rather
 * than an idle chat or lobby window.
 */
export function classifyWindow(win) {
  if (!win) return null;
  const proc = normProc(win.process);
  const title = String(win.title || "").trim();
  if (!proc && !title) return null;

  const isBrowser = BROWSER_PROCS.has(proc);

  // 1. Zoom
  if (proc === "zoom" || proc === "cpthost" || proc === "zoom.us") {
    const activeCall = /zoom meeting|zoom webinar|meeting controls|screen sharing/i.test(title);
    const ignored = !title || /^zoom workplace$/i.test(title);
    if (activeCall) {
      return { app: "zoom", inCall: true, priority: 100, hwnd: win.hwnd || 0, process: proc, title };
    }
    if (!ignored && /zoom/i.test(title)) {
      return { app: "zoom", inCall: false, priority: 30, hwnd: win.hwnd || 0, process: proc, title };
    }
  }

  // 2. Microsoft Teams (new Teams `ms-teams`, classic `teams`, or Teams web tab)
  if (proc === "ms-teams" || proc === "teams" || proc === "microsoft teams" || proc === "msteams") {
    // Main Teams navigation tabs ("Chat | ...", "Activity | ...", "Calendar | ...") are idle views,
    // even when a chat thread name happens to contain the word "Meeting".
    const isMainNavView =
      /^microsoft teams$/i.test(title) ||
      /^(chat|activity|calendar|teams|calls|files|feed|notifications|planner|approvals|onedrive|apps)\s*\|/i.test(title);
    const explicitCall = /meeting compact view|call with|in a call|screen sharing|presenting\s*\|/i.test(title);
    const activeCall = !isMainNavView && (explicitCall || /\bmeeting\b/i.test(title));
    return {
      app: "teams",
      inCall: activeCall,
      priority: activeCall ? 95 : 28,
      hwnd: win.hwnd || 0,
      process: proc,
      title,
    };
  }
  if (isBrowser && /microsoft teams/i.test(title)) {
    const isMainNavView = /^(chat|activity|calendar|teams|calls|files)\s*\|/i.test(title);
    const activeCall = !isMainNavView && /meeting|call with|in a call/i.test(title);
    return {
      app: "teams",
      inCall: activeCall,
      priority: activeCall ? 88 : 22,
      hwnd: win.hwnd || 0,
      process: proc,
      title,
    };
  }

  // 3. Google Meet (browser tab or Meet PWA)
  if (isBrowser) {
    const liveCode = /^Meet\s*[-–—]\s*[a-z0-9]{3,4}-[a-z0-9]{4}-[a-z0-9]{3,4}/i.test(title);
    const meetTitle = /(?:^|[\s\-–—·|])Google Meet(?:$|[\s\-–—·|])/i.test(title) || /meet\.google\.com/i.test(title);
    if (liveCode || meetTitle) {
      return {
        app: "meet",
        inCall: liveCode,
        priority: liveCode ? 96 : 40,
        hwnd: win.hwnd || 0,
        process: proc,
        title,
      };
    }
  }

  // 4. Webex (desktop app, classic atmgr meeting window, or browser Webex tab)
  if (
    proc === "ciscocollabhost" ||
    proc === "webex" ||
    proc === "atmgr" ||
    proc === "webexmta" ||
    proc === "ptoneclk" ||
    proc === "webexhost"
  ) {
    const isClassicMeeting = proc === "atmgr";
    const explicitCall = /meeting|call|webex meeting|personal room|sharing|in a call/i.test(title);
    const isPlainHome = /^webex(?:\s*[-–—]\s*sign\s*in)?$/i.test(title);
    const activeCall = isClassicMeeting || explicitCall;
    return {
      app: "webex",
      inCall: activeCall,
      priority: isClassicMeeting ? 94 : (activeCall ? 92 : (isPlainHome ? 25 : 45)),
      hwnd: win.hwnd || 0,
      process: proc,
      title,
    };
  }
  if (isBrowser && (/(?:^|[\s\-–—·|])webex(?:$|[\s\-–—·|])/i.test(title) || /web\.webex\.com/i.test(title))) {
    const activeCall = /meeting|in a call|personal room/i.test(title);
    return {
      app: "webex",
      inCall: activeCall,
      priority: activeCall ? 88 : 24,
      hwnd: win.hwnd || 0,
      process: proc,
      title,
    };
  }

  // 5. Slack Huddles
  if (proc === "slack" || (isBrowser && /\bslack\b/i.test(title))) {
    const inHuddle = /huddle|slack call/i.test(title);
    if (inHuddle) {
      return {
        app: "slack",
        inCall: true,
        priority: 90,
        hwnd: win.hwnd || 0,
        process: proc,
        title,
      };
    }
  }

  // 6. Discord
  if (proc === "discord" || proc === "discordptb" || proc === "discordcanary") {
    const inVoice = /voice connected|call|stage|stream/i.test(title);
    return {
      app: "discord",
      inCall: inVoice,
      priority: inVoice ? 85 : 20,
      hwnd: win.hwnd || 0,
      process: proc,
      title,
    };
  }

  return null;
}

/**
 * Given a snapshot of all visible windows, pick the best active meeting target.
 * Priority: live active call (foreground bonus) > foreground meeting app > background meeting app.
 */
export function selectActiveMeeting(windows) {
  if (!Array.isArray(windows) || windows.length === 0) return null;
  let best = null;
  let bestScore = -1;

  for (const w of windows) {
    const match = classifyWindow(w);
    if (!match) continue;
    const score = match.priority + (w.foreground ? 15 : 0);
    if (score > bestScore) {
      bestScore = score;
      best = { ...match, foreground: !!w.foreground };
    }
  }
  return best;
}

export function getShortcutFor(appId, actionName, isMac = false) {
  const app = CALL_APPS[appId];
  if (!app) return "";
  const table = isMac ? app.shortcuts.mac : app.shortcuts.win;
  return (table && table[actionName]) || "";
}
