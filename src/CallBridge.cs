using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace CallDeckBridge
{
    /// <summary>
    /// Native Windows Core Audio microphone & meeting-window bridge for CallDeck.
    /// Communicates over UTF-8 stdin/stdout JSON lines with Node.js (zero external deps).
    /// </summary>
    internal static class Program
    {
        private static readonly object OutputLock = new object();
        private static readonly object AudioLock = new object();

        // Standard Windows Core Audio COM identifiers
        private static readonly Guid ClsidDeviceEnumerator = new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E");
        private static readonly Guid IidEndpointVolume = new Guid("5CDF2C82-841E-4546-9722-0CF74078229A");

        private const int FlowRender = 0;
        private const int FlowCapture = 1;
        private const int RoleConsole = 0;
        private const int RoleMultimedia = 1;
        private const int RoleCommunications = 2;
        private const uint ClsCtxAll = 23;

        [ComImport]
        [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IAudioDeviceLocator
        {
            int EnumEndpointsUnused();
            [PreserveSig]
            int GetDefaultEndpoint(int flow, int role, out IAudioDevice device);
        }

        [ComImport]
        [Guid("D666063F-1587-4E43-81F1-B948E807363F")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IAudioDevice
        {
            [PreserveSig]
            int Activate(ref Guid iid, uint clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
        }

        [ComImport]
        [Guid("5CDF2C82-841E-4546-9722-0CF74078229A")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IMicVolumeControl
        {
            int Slot0();
            int Slot1();
            int Slot2();
            int Slot3();
            [PreserveSig]
            int SetMasterScalar(float level, ref Guid ctx);
            int Slot5();
            [PreserveSig]
            int GetMasterScalar(out float level);
            int Slot7();
            int Slot8();
            int Slot9();
            int Slot10();
            [PreserveSig]
            int SetMute([MarshalAs(UnmanagedType.Bool)] bool isMuted, ref Guid ctx);
            [PreserveSig]
            int GetMute([MarshalAs(UnmanagedType.Bool)] out bool isMuted);
        }

        private delegate bool WindowEnumCallback(IntPtr hwnd, IntPtr lParam);

        [DllImport("user32.dll")]
        private static extern bool EnumWindows(WindowEnumCallback cb, IntPtr lParam);

        [DllImport("user32.dll")]
        private static extern bool IsWindowVisible(IntPtr hwnd);

        [DllImport("user32.dll")]
        private static extern bool IsWindow(IntPtr hwnd);

        [DllImport("user32.dll")]
        private static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hwnd);

        [DllImport("user32.dll")]
        private static extern bool ShowWindow(IntPtr hwnd, int nCmdShow);

        [DllImport("user32.dll")]
        private static extern bool IsIconic(IntPtr hwnd);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        private static extern int GetWindowTextLength(IntPtr hwnd);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        private static extern int GetWindowText(IntPtr hwnd, StringBuilder sb, int maxCount);

        [DllImport("user32.dll")]
        private static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);

        [DllImport("user32.dll")]
        private static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo);

        private const uint KeyEventKeyUp = 0x0002;
        private const int SwRestore = 9;

        private static readonly HashSet<string> WatchedProcs = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "ms-teams", "teams", "msteams",
            "zoom", "cpthost",
            "discord", "discordptb", "discordcanary",
            "slack",
            "ciscocollabhost", "webex", "atmgr", "webexmta",
            "chrome", "msedge", "brave", "firefox", "vivaldi", "opera", "arc", "zen", "chromium",
            "chrome_proxy", "msedge_proxy"
        };

        private static volatile bool _running = true;
        private static string _lastPayload = "";

        [MTAThread]
        private static void Main()
        {
            Console.OutputEncoding = new UTF8Encoding(false);
            Console.InputEncoding = new UTF8Encoding(false);

            var reader = new Thread(ReadCommandsLoop) { IsBackground = true };
            reader.Start();

            EmitSnapshot(force: true);

            while (_running)
            {
                Thread.Sleep(350);
                EmitSnapshot(force: false);
            }
        }

        private static void ReadCommandsLoop()
        {
            try
            {
                string line;
                while ((line = Console.ReadLine()) != null)
                {
                    HandleCommand(line.Trim());
                }
            }
            catch
            {
                // Stdin closed by parent process
            }
            _running = false;
        }

        private static void HandleCommand(string cmd)
        {
            if (string.IsNullOrEmpty(cmd)) return;

            if (cmd == "MIC_TOGGLE")
            {
                ToggleEndpointMute(FlowCapture);
                EmitSnapshot(force: true);
            }
            else if (cmd == "MIC_MUTE")
            {
                SetEndpointMute(FlowCapture, true);
                EmitSnapshot(force: true);
            }
            else if (cmd == "MIC_UNMUTE")
            {
                SetEndpointMute(FlowCapture, false);
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("MIC_VOL_DELTA "))
            {
                int delta;
                if (int.TryParse(cmd.Substring(14).Trim(), out delta))
                {
                    AdjustEndpointVolume(FlowCapture, delta);
                    EmitSnapshot(force: true);
                }
            }
            else if (cmd == "SPK_TOGGLE")
            {
                ToggleEndpointMute(FlowRender);
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("SPK_VOL_DELTA "))
            {
                int delta;
                if (int.TryParse(cmd.Substring(14).Trim(), out delta))
                {
                    AdjustEndpointVolume(FlowRender, delta);
                    EmitSnapshot(force: true);
                }
            }
            else if (cmd == "PING")
            {
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("SEND_KEY "))
            {
                // Format: SEND_KEY <hwnd_decimal> <ComboLikeCtrl+Shift+O>
                var parts = cmd.Split(new[] { ' ' }, 3, StringSplitOptions.RemoveEmptyEntries);
                if (parts.Length == 3)
                {
                    long hwndVal;
                    IntPtr target = long.TryParse(parts[1], out hwndVal) ? new IntPtr(hwndVal) : IntPtr.Zero;
                    DispatchShortcut(target, parts[2]);
                }
            }
        }

        private static IMicVolumeControl OpenEndpointVolume(int flow)
        {
            Type comType = Type.GetTypeFromCLSID(ClsidDeviceEnumerator);
            if (comType == null) return null;
            var enumerator = (IAudioDeviceLocator)Activator.CreateInstance(comType);
            try
            {
                IAudioDevice dev = null;
                int primaryRole = (flow == FlowCapture) ? RoleCommunications : RoleMultimedia;
                int hr = enumerator.GetDefaultEndpoint(flow, primaryRole, out dev);
                if (hr != 0 || dev == null)
                {
                    hr = enumerator.GetDefaultEndpoint(flow, RoleConsole, out dev);
                }
                if (hr != 0 || dev == null) return null;
                try
                {
                    Guid iid = IidEndpointVolume;
                    object obj;
                    hr = dev.Activate(ref iid, ClsCtxAll, IntPtr.Zero, out obj);
                    if (hr != 0 || obj == null) return null;
                    return (IMicVolumeControl)obj;
                }
                finally
                {
                    Marshal.ReleaseComObject(dev);
                }
            }
            finally
            {
                Marshal.ReleaseComObject(enumerator);
            }
        }

        private static void ReadEndpointState(int flow, out bool available, out bool muted, out int volumePct)
        {
            available = false;
            muted = false;
            volumePct = 0;
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenEndpointVolume(flow);
                    if (vol == null) return;
                    bool m;
                    float lvl;
                    if (vol.GetMute(out m) == 0)
                    {
                        available = true;
                        muted = m;
                    }
                    if (vol.GetMasterScalar(out lvl) == 0)
                    {
                        volumePct = (int)Math.Round(Math.Max(0f, Math.Min(1f, lvl)) * 100f);
                    }
                }
                catch
                {
                    available = false;
                }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        private static void SetEndpointMute(int flow, bool mute)
        {
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenEndpointVolume(flow);
                    if (vol == null) return;
                    Guid ctx = Guid.Empty;
                    vol.SetMute(mute, ref ctx);
                }
                catch
                {
                    // Ignore transient audio endpoint errors
                }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        private static void ToggleEndpointMute(int flow)
        {
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenEndpointVolume(flow);
                    if (vol == null) return;
                    bool current;
                    if (vol.GetMute(out current) == 0)
                    {
                        Guid ctx = Guid.Empty;
                        vol.SetMute(!current, ref ctx);
                    }
                }
                catch
                {
                    // Ignore transient audio endpoint errors
                }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        private static void AdjustEndpointVolume(int flow, int deltaPct)
        {
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenEndpointVolume(flow);
                    if (vol == null) return;
                    float current;
                    if (vol.GetMasterScalar(out current) == 0)
                    {
                        float next = Math.Max(0f, Math.Min(1f, current + (deltaPct / 100f)));
                        Guid ctx = Guid.Empty;
                        vol.SetMasterScalar(next, ref ctx);
                    }
                }
                catch
                {
                    // Ignore transient audio endpoint errors
                }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        private static void DispatchShortcut(IntPtr targetHwnd, string combo)
        {
            if (string.IsNullOrWhiteSpace(combo)) return;

            if (targetHwnd != IntPtr.Zero && IsWindow(targetHwnd))
            {
                if (IsIconic(targetHwnd)) ShowWindow(targetHwnd, SwRestore);
                SetForegroundWindow(targetHwnd);
                Thread.Sleep(70);
            }

            var tokens = combo.Split(new[] { '+' }, StringSplitOptions.RemoveEmptyEntries);
            var mods = new List<byte>();
            byte mainKey = 0;

            foreach (var raw in tokens)
            {
                string t = raw.Trim().ToUpperInvariant();
                if (t == "CTRL" || t == "CONTROL") mods.Add(0x11);
                else if (t == "SHIFT") mods.Add(0x10);
                else if (t == "ALT") mods.Add(0x12);
                else mainKey = ResolveVirtualKey(t);
            }

            if (mainKey == 0) return;

            foreach (byte m in mods) keybd_event(m, 0, 0, UIntPtr.Zero);
            keybd_event(mainKey, 0, 0, UIntPtr.Zero);
            Thread.Sleep(25);
            keybd_event(mainKey, 0, KeyEventKeyUp, UIntPtr.Zero);
            for (int i = mods.Count - 1; i >= 0; i--)
            {
                keybd_event(mods[i], 0, KeyEventKeyUp, UIntPtr.Zero);
            }
        }

        private static byte ResolveVirtualKey(string token)
        {
            if (token.Length == 1)
            {
                char c = token[0];
                if (c >= 'A' && c <= 'Z') return (byte)c;
                if (c >= '0' && c <= '9') return (byte)c;
            }
            switch (token)
            {
                case "SPACE": return 0x20;
                case "ENTER": return 0x0D;
                case "ESC": return 0x1B;
                case "TAB": return 0x09;
                case "F1": return 0x70;
                case "F2": return 0x71;
                case "F3": return 0x72;
                case "F4": return 0x73;
                case "F5": return 0x74;
                case "F6": return 0x75;
                case "F7": return 0x76;
                case "F8": return 0x77;
                case "F9": return 0x78;
                case "F10": return 0x79;
                case "F11": return 0x7A;
                case "F12": return 0x7B;
                default: return 0;
            }
        }

        private static string BuildWindowsJson()
        {
            IntPtr fg = GetForegroundWindow();
            var procCache = new Dictionary<uint, string>();
            var items = new List<string>();

            EnumWindows((hwnd, lParam) =>
            {
                if (!IsWindowVisible(hwnd)) return true;
                int len = GetWindowTextLength(hwnd);
                if (len <= 0) return true;

                uint pid;
                GetWindowThreadProcessId(hwnd, out pid);
                if (pid == 0) return true;

                string procName;
                if (!procCache.TryGetValue(pid, out procName))
                {
                    procName = "";
                    try
                    {
                        using (var p = Process.GetProcessById((int)pid))
                        {
                            procName = p.ProcessName ?? "";
                        }
                    }
                    catch { }
                    procCache[pid] = procName;
                }

                bool isFg = (hwnd == fg);
                if (!isFg && !WatchedProcs.Contains(procName)) return true;

                var sb = new StringBuilder(len + 1);
                GetWindowText(hwnd, sb, sb.Capacity);
                string title = sb.ToString();
                if (string.IsNullOrWhiteSpace(title)) return true;

                items.Add(
                    "{\"hwnd\":" + hwnd.ToInt64() +
                    ",\"process\":\"" + EscapeJson(procName) +
                    "\",\"title\":\"" + EscapeJson(title) +
                    "\",\"foreground\":" + (isFg ? "true" : "false") + "}"
                );
                return true;
            }, IntPtr.Zero);

            return "[" + string.Join(",", items.ToArray()) + "]";
        }

        private static void EmitSnapshot(bool force)
        {
            bool micAvail, micMuted, spkAvail, spkMuted;
            int micVol, spkVol;
            ReadEndpointState(FlowCapture, out micAvail, out micMuted, out micVol);
            ReadEndpointState(FlowRender, out spkAvail, out spkMuted, out spkVol);
            string winJson = BuildWindowsJson();

            string payload =
                "{\"micAvailable\":" + (micAvail ? "true" : "false") +
                ",\"micMuted\":" + (micMuted ? "true" : "false") +
                ",\"micVolume\":" + micVol +
                ",\"spkAvailable\":" + (spkAvail ? "true" : "false") +
                ",\"spkMuted\":" + (spkMuted ? "true" : "false") +
                ",\"spkVolume\":" + spkVol +
                ",\"windows\":" + winJson + "}";

            lock (OutputLock)
            {
                if (!force && payload == _lastPayload) return;
                _lastPayload = payload;
                Console.WriteLine(payload);
                Console.Out.Flush();
            }
        }

        private static string EscapeJson(string s)
        {
            if (string.IsNullOrEmpty(s)) return "";
            var sb = new StringBuilder(s.Length + 8);
            foreach (char c in s)
            {
                switch (c)
                {
                    case '\\': sb.Append("\\\\"); break;
                    case '"': sb.Append("\\\""); break;
                    case '\b': sb.Append("\\b"); break;
                    case '\f': sb.Append("\\f"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.AppendFormat("\\u{0:x4}", (int)c);
                        else sb.Append(c);
                        break;
                }
            }
            return sb.ToString();
        }
    }
}
