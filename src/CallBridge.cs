using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace CallDeckBridge
{
    /// <summary>
    /// Native Windows Core Audio multi-microphone & meeting-window bridge for CallDeck.
    /// Communicates over UTF-8 stdin/stdout JSON lines with Node.js (zero external deps).
    /// </summary>
    internal static class Program
    {
        private static readonly object OutputLock = new object();
        private static readonly object AudioLock = new object();
        private static readonly Dictionary<string, string> DeviceNameCache = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        // Standard Windows Core Audio COM identifiers
        private static readonly Guid ClsidDeviceEnumerator = new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E");
        private static readonly Guid IidEndpointVolume = new Guid("5CDF2C82-841E-4546-9722-0CF74078229A");
        private static readonly PROPERTYKEY PkeyDeviceFriendlyName = new PROPERTYKEY
        {
            fmtid = new Guid("A45C254E-DF1C-4EFD-8020-67D146A850E0"),
            pid = 14
        };

        private const int FlowRender = 0;
        private const int FlowCapture = 1;
        private const int RoleConsole = 0;
        private const int RoleMultimedia = 1;
        private const int RoleCommunications = 2;
        private const uint DeviceStateActive = 1;
        private const uint ClsCtxAll = 23;
        private const uint StgmRead = 0;
        private const ushort VtLpwstr = 31;

        [StructLayout(LayoutKind.Sequential)]
        private struct PROPERTYKEY
        {
            public Guid fmtid;
            public uint pid;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct PROPVARIANT
        {
            public ushort vt;
            public ushort wReserved1;
            public ushort wReserved2;
            public ushort wReserved3;
            public IntPtr p;
            public IntPtr p2;
        }

        [ComImport]
        [Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IPropertyStore
        {
            [PreserveSig]
            int GetCount(out uint count);
            [PreserveSig]
            int GetAt(uint propIndex, out PROPERTYKEY key);
            [PreserveSig]
            int GetValue(ref PROPERTYKEY key, out PROPVARIANT value);
        }

        [ComImport]
        [Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IAudioDeviceCollection
        {
            [PreserveSig]
            int GetCount(out uint count);
            [PreserveSig]
            int Item(uint index, out IAudioDevice device);
        }

        [ComImport]
        [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IAudioDeviceLocator
        {
            [PreserveSig]
            int EnumAudioEndpoints(int flow, uint stateMask, out IAudioDeviceCollection devices);
            [PreserveSig]
            int GetDefaultEndpoint(int flow, int role, out IAudioDevice device);
            [PreserveSig]
            int GetDevice([MarshalAs(UnmanagedType.LPWStr)] string id, out IAudioDevice device);
        }

        [ComImport]
        [Guid("D666063F-1587-4E43-81F1-B948E807363F")]
        [InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IAudioDevice
        {
            [PreserveSig]
            int Activate(ref Guid iid, uint clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
            [PreserveSig]
            int OpenPropertyStore(uint stgmAccess, out IPropertyStore properties);
            [PreserveSig]
            int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
            [PreserveSig]
            int GetState(out uint state);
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

        private sealed class MicInfo
        {
            public string Id;
            public string Name;
            public bool Muted;
            public int Volume;
            public bool IsDefault;
            public bool IsComm;
        }

        private delegate bool WindowEnumCallback(IntPtr hwnd, IntPtr lParam);

        [StructLayout(LayoutKind.Sequential)]
        private struct INPUT
        {
            public uint type;
            public InputUnion u;
        }

        [StructLayout(LayoutKind.Explicit)]
        private struct InputUnion
        {
            [FieldOffset(0)] public MOUSEINPUT mi;
            [FieldOffset(0)] public KEYBDINPUT ki;
            [FieldOffset(0)] public HARDWAREINPUT hi;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct MOUSEINPUT
        {
            public int dx;
            public int dy;
            public uint mouseData;
            public uint dwFlags;
            public uint time;
            public IntPtr dwExtraInfo;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct KEYBDINPUT
        {
            public ushort wVk;
            public ushort wScan;
            public uint dwFlags;
            public uint time;
            public IntPtr dwExtraInfo;
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct HARDWAREINPUT
        {
            public uint uMsg;
            public ushort wParamL;
            public ushort wParamH;
        }

        private const uint InputKeyboard = 1;
        private const uint KeyEventKeyUp = 0x0002;
        private const int SwRestore = 9;
        private const uint AsfwAny = 0xFFFFFFFF;

        [DllImport("ole32.dll")]
        private static extern int PropVariantClear(ref PROPVARIANT pvar);

        [DllImport("kernel32.dll")]
        private static extern uint GetCurrentThreadId();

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
        private static extern bool BringWindowToTop(IntPtr hwnd);

        [DllImport("user32.dll")]
        private static extern bool AllowSetForegroundWindow(uint dwProcessId);

        [DllImport("user32.dll")]
        private static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool fAttach);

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
        private static extern uint MapVirtualKey(uint uCode, uint uMapType);

        [DllImport("user32.dll", SetLastError = true)]
        private static extern uint SendInput(uint nInputs, INPUT[] pInputs, int cbSize);

        private static readonly HashSet<string> WatchedProcs = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "ms-teams", "teams", "msteams",
            "zoom", "cpthost",
            "discord", "discordptb", "discordcanary",
            "slack",
            "ciscocollabhost", "webex", "atmgr", "webexmta", "ptoneclk", "webexhost",
            "chrome", "msedge", "brave", "firefox", "vivaldi", "opera", "arc", "zen", "chromium",
            "chrome_proxy", "msedge_proxy"
        };

        private static volatile bool _running = true;
        private static volatile string _micTarget = "all"; // "all" | "default_comm" | "default_console" | "<device_id>"
        private static string _lastPayload = "";

        [MTAThread]
        private static void Main(string[] args)
        {
            Console.OutputEncoding = new UTF8Encoding(false);
            Console.InputEncoding = new UTF8Encoding(false);

            // Optional CLI diagnostic mode for automated verification: --once
            if (args != null && args.Length > 0 && args[0] == "--once")
            {
                if (args.Length > 2 && args[1] == "--target")
                {
                    _micTarget = NormalizeMicTarget(args[2]);
                }
                EmitSnapshot(force: true);
                return;
            }

            var reader = new Thread(ReadCommandsLoop) { IsBackground = true };
            reader.Start();

            EmitSnapshot(force: true);

            while (_running)
            {
                Thread.Sleep(350);
                EmitSnapshot(force: false);
            }
        }

        private static string NormalizeMicTarget(string raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return "all";
            string trimmed = raw.Trim();
            if (string.Equals(trimmed, "all", StringComparison.OrdinalIgnoreCase)) return "all";
            if (string.Equals(trimmed, "default_comm", StringComparison.OrdinalIgnoreCase)) return "default_comm";
            if (string.Equals(trimmed, "default_console", StringComparison.OrdinalIgnoreCase)) return "default_console";
            return trimmed;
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
                ToggleCaptureMute();
                EmitSnapshot(force: true);
            }
            else if (cmd == "MIC_MUTE")
            {
                SetCaptureMute(true);
                EmitSnapshot(force: true);
            }
            else if (cmd == "MIC_UNMUTE")
            {
                SetCaptureMute(false);
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("MIC_VOL_DELTA "))
            {
                int delta;
                if (int.TryParse(cmd.Substring(14).Trim(), out delta))
                {
                    AdjustCaptureVolume(delta);
                    EmitSnapshot(force: true);
                }
            }
            else if (cmd.StartsWith("SET_MIC_TARGET "))
            {
                string next = NormalizeMicTarget(cmd.Substring(15));
                _micTarget = next;
                EmitSnapshot(force: true);
            }
            else if (cmd == "SPK_TOGGLE")
            {
                ToggleRenderMute();
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("SPK_VOL_DELTA "))
            {
                int delta;
                if (int.TryParse(cmd.Substring(14).Trim(), out delta))
                {
                    AdjustRenderVolume(delta);
                    EmitSnapshot(force: true);
                }
            }
            else if (cmd == "PING")
            {
                lock (AudioLock)
                {
                    DeviceNameCache.Clear();
                }
                EmitSnapshot(force: true);
            }
            else if (cmd.StartsWith("SEND_KEY "))
            {
                // Formats:
                //   SEND_KEY <hwnd_decimal> <restore:0|1> <ComboLikeCtrl+Shift+O>
                //   SEND_KEY <hwnd_decimal> <ComboLikeCtrl+Shift+O>
                var parts4 = cmd.Split(new[] { ' ' }, 4, StringSplitOptions.RemoveEmptyEntries);
                if (parts4.Length == 4 && (parts4[2] == "0" || parts4[2] == "1"))
                {
                    long hwndVal;
                    IntPtr target = long.TryParse(parts4[1], out hwndVal) ? new IntPtr(hwndVal) : IntPtr.Zero;
                    bool restoreFocus = parts4[2] == "1";
                    DispatchShortcut(target, parts4[3], restoreFocus);
                }
                else
                {
                    var parts3 = cmd.Split(new[] { ' ' }, 3, StringSplitOptions.RemoveEmptyEntries);
                    if (parts3.Length == 3)
                    {
                        long hwndVal;
                        IntPtr target = long.TryParse(parts3[1], out hwndVal) ? new IntPtr(hwndVal) : IntPtr.Zero;
                        DispatchShortcut(target, parts3[2], true);
                    }
                }
            }
        }

        // -------------------------------------------------------------------
        // Windows Core Audio Helpers (Multi-Mic + Render)
        // -------------------------------------------------------------------
        private static IAudioDeviceLocator CreateEnumerator()
        {
            Type comType = Type.GetTypeFromCLSID(ClsidDeviceEnumerator);
            if (comType == null) return null;
            return (IAudioDeviceLocator)Activator.CreateInstance(comType);
        }

        private static string GetDefaultDeviceId(IAudioDeviceLocator enumerator, int flow, int role)
        {
            IAudioDevice dev = null;
            try
            {
                if (enumerator.GetDefaultEndpoint(flow, role, out dev) == 0 && dev != null)
                {
                    string id;
                    if (dev.GetId(out id) == 0 && !string.IsNullOrEmpty(id))
                    {
                        return id;
                    }
                }
            }
            catch { }
            finally
            {
                if (dev != null) Marshal.ReleaseComObject(dev);
            }
            return "";
        }

        private static string GetDeviceFriendlyName(IAudioDevice dev, string deviceId, int fallbackIndex)
        {
            string cached;
            if (!string.IsNullOrEmpty(deviceId) && DeviceNameCache.TryGetValue(deviceId, out cached))
            {
                return cached;
            }

            string name = "";
            IPropertyStore store = null;
            try
            {
                if (dev.OpenPropertyStore(StgmRead, out store) == 0 && store != null)
                {
                    PROPERTYKEY key = PkeyDeviceFriendlyName;
                    PROPVARIANT pv;
                    if (store.GetValue(ref key, out pv) == 0)
                    {
                        try
                        {
                            if (pv.vt == VtLpwstr && pv.p != IntPtr.Zero)
                            {
                                name = Marshal.PtrToStringUni(pv.p) ?? "";
                            }
                        }
                        finally
                        {
                            PropVariantClear(ref pv);
                        }
                    }
                }
            }
            catch { }
            finally
            {
                if (store != null) Marshal.ReleaseComObject(store);
            }

            if (string.IsNullOrWhiteSpace(name))
            {
                name = "Microphone " + (fallbackIndex + 1);
            }
            if (!string.IsNullOrEmpty(deviceId))
            {
                DeviceNameCache[deviceId] = name;
            }
            return name;
        }

        private static IMicVolumeControl ActivateVolume(IAudioDevice dev)
        {
            if (dev == null) return null;
            Guid iid = IidEndpointVolume;
            object obj;
            if (dev.Activate(ref iid, ClsCtxAll, IntPtr.Zero, out obj) == 0 && obj != null)
            {
                return (IMicVolumeControl)obj;
            }
            return null;
        }

        private static List<IAudioDevice> ResolveTargetCaptureDevices(IAudioDeviceLocator enumerator, string target)
        {
            var result = new List<IAudioDevice>();
            if (enumerator == null) return result;

            if (target == "all")
            {
                IAudioDeviceCollection coll = null;
                try
                {
                    if (enumerator.EnumAudioEndpoints(FlowCapture, DeviceStateActive, out coll) == 0 && coll != null)
                    {
                        uint count;
                        if (coll.GetCount(out count) == 0)
                        {
                            for (uint i = 0; i < count; i++)
                            {
                                IAudioDevice dev;
                                if (coll.Item(i, out dev) == 0 && dev != null)
                                {
                                    result.Add(dev);
                                }
                            }
                        }
                    }
                }
                catch { }
                finally
                {
                    if (coll != null) Marshal.ReleaseComObject(coll);
                }
                return result;
            }

            if (target == "default_comm" || target == "default_console")
            {
                int primary = target == "default_comm" ? RoleCommunications : RoleConsole;
                int fallback = target == "default_comm" ? RoleConsole : RoleCommunications;
                IAudioDevice dev = null;
                int hr = enumerator.GetDefaultEndpoint(FlowCapture, primary, out dev);
                if (hr != 0 || dev == null)
                {
                    hr = enumerator.GetDefaultEndpoint(FlowCapture, fallback, out dev);
                }
                if (hr == 0 && dev != null)
                {
                    result.Add(dev);
                }
                return result;
            }

            // Specific device ID — NEVER silently fall back to a different mic if unplugged!
            IAudioDevice specific = null;
            try
            {
                if (enumerator.GetDevice(target, out specific) == 0 && specific != null)
                {
                    uint state;
                    if (specific.GetState(out state) == 0 && state == DeviceStateActive)
                    {
                        result.Add(specific);
                        specific = null;
                    }
                }
            }
            catch { }
            finally
            {
                if (specific != null) Marshal.ReleaseComObject(specific);
            }
            return result;
        }

        private static void ReleaseDevices(List<IAudioDevice> devices)
        {
            if (devices == null) return;
            foreach (var dev in devices)
            {
                if (dev != null)
                {
                    try { Marshal.ReleaseComObject(dev); } catch { }
                }
            }
        }

        private static void SetCaptureMute(bool mute)
        {
            lock (AudioLock)
            {
                IAudioDeviceLocator enumerator = null;
                List<IAudioDevice> targets = null;
                try
                {
                    enumerator = CreateEnumerator();
                    if (enumerator == null) return;
                    targets = ResolveTargetCaptureDevices(enumerator, _micTarget);
                    foreach (var dev in targets)
                    {
                        IMicVolumeControl vol = null;
                        try
                        {
                            vol = ActivateVolume(dev);
                            if (vol != null)
                            {
                                Guid ctx = Guid.Empty;
                                vol.SetMute(mute, ref ctx);
                            }
                        }
                        catch { }
                        finally
                        {
                            if (vol != null) Marshal.ReleaseComObject(vol);
                        }
                    }
                }
                catch { }
                finally
                {
                    ReleaseDevices(targets);
                    if (enumerator != null) Marshal.ReleaseComObject(enumerator);
                }
            }
        }

        private static void ToggleCaptureMute()
        {
            lock (AudioLock)
            {
                IAudioDeviceLocator enumerator = null;
                List<IAudioDevice> targets = null;
                try
                {
                    enumerator = CreateEnumerator();
                    if (enumerator == null) return;
                    targets = ResolveTargetCaptureDevices(enumerator, _micTarget);
                    if (targets.Count == 0) return;

                    // Safe toggle rule: if ANY targeted mic is currently LIVE (unmuted),
                    // mute ALL targeted mics. Only unmute when EVERY targeted mic is muted.
                    var vols = new List<IMicVolumeControl>();
                    bool anyLive = false;
                    try
                    {
                        foreach (var dev in targets)
                        {
                            IMicVolumeControl vol = null;
                            try
                            {
                                vol = ActivateVolume(dev);
                                if (vol != null)
                                {
                                    bool m;
                                    if (vol.GetMute(out m) == 0)
                                    {
                                        if (!m) anyLive = true;
                                        vols.Add(vol);
                                        vol = null;
                                    }
                                }
                            }
                            catch { }
                            finally
                            {
                                if (vol != null) Marshal.ReleaseComObject(vol);
                            }
                        }

                        bool nextMute = anyLive;
                        foreach (var vol in vols)
                        {
                            try
                            {
                                Guid ctx = Guid.Empty;
                                vol.SetMute(nextMute, ref ctx);
                            }
                            catch { }
                        }
                    }
                    finally
                    {
                        foreach (var vol in vols)
                        {
                            try { Marshal.ReleaseComObject(vol); } catch { }
                        }
                    }
                }
                catch { }
                finally
                {
                    ReleaseDevices(targets);
                    if (enumerator != null) Marshal.ReleaseComObject(enumerator);
                }
            }
        }

        private static void AdjustCaptureVolume(int deltaPct)
        {
            lock (AudioLock)
            {
                IAudioDeviceLocator enumerator = null;
                List<IAudioDevice> targets = null;
                try
                {
                    enumerator = CreateEnumerator();
                    if (enumerator == null) return;
                    targets = ResolveTargetCaptureDevices(enumerator, _micTarget);
                    foreach (var dev in targets)
                    {
                        IMicVolumeControl vol = null;
                        try
                        {
                            vol = ActivateVolume(dev);
                            if (vol != null)
                            {
                                float current;
                                if (vol.GetMasterScalar(out current) == 0)
                                {
                                    float next = Math.Max(0f, Math.Min(1f, current + (deltaPct / 100f)));
                                    Guid ctx = Guid.Empty;
                                    vol.SetMasterScalar(next, ref ctx);
                                }
                            }
                        }
                        catch { }
                        finally
                        {
                            if (vol != null) Marshal.ReleaseComObject(vol);
                        }
                    }
                }
                catch { }
                finally
                {
                    ReleaseDevices(targets);
                    if (enumerator != null) Marshal.ReleaseComObject(enumerator);
                }
            }
        }

        private static void ReadCaptureSnapshot(
            out bool micAvailable,
            out bool micMuted,
            out int micVolume,
            out int micCount,
            out int micMutedCount,
            out bool micTargetMissing,
            out string micActiveName,
            out List<MicInfo> allMics)
        {
            micAvailable = false;
            micMuted = false;
            micVolume = 0;
            micCount = 0;
            micMutedCount = 0;
            micTargetMissing = false;
            micActiveName = "";
            allMics = new List<MicInfo>();

            string target = _micTarget;

            lock (AudioLock)
            {
                IAudioDeviceLocator enumerator = null;
                IAudioDeviceCollection coll = null;
                try
                {
                    enumerator = CreateEnumerator();
                    if (enumerator == null) return;

                    string defaultConsoleId = GetDefaultDeviceId(enumerator, FlowCapture, RoleConsole);
                    string defaultCommId = GetDefaultDeviceId(enumerator, FlowCapture, RoleCommunications);

                    if (enumerator.EnumAudioEndpoints(FlowCapture, DeviceStateActive, out coll) == 0 && coll != null)
                    {
                        uint count;
                        if (coll.GetCount(out count) == 0)
                        {
                            for (uint i = 0; i < count; i++)
                            {
                                IAudioDevice dev = null;
                                IMicVolumeControl vol = null;
                                try
                                {
                                    if (coll.Item(i, out dev) != 0 || dev == null) continue;
                                    string id;
                                    if (dev.GetId(out id) != 0 || string.IsNullOrEmpty(id)) continue;

                                    vol = ActivateVolume(dev);
                                    if (vol == null) continue;

                                    bool muted;
                                    if (vol.GetMute(out muted) != 0) continue;

                                    float lvl = 0f;
                                    int volPct = 0;
                                    if (vol.GetMasterScalar(out lvl) == 0)
                                    {
                                        volPct = (int)Math.Round(Math.Max(0f, Math.Min(1f, lvl)) * 100f);
                                    }

                                    allMics.Add(new MicInfo
                                    {
                                        Id = id,
                                        Name = GetDeviceFriendlyName(dev, id, (int)i),
                                        Muted = muted,
                                        Volume = volPct,
                                        IsDefault = string.Equals(id, defaultConsoleId, StringComparison.OrdinalIgnoreCase),
                                        IsComm = string.Equals(id, defaultCommId, StringComparison.OrdinalIgnoreCase),
                                    });
                                }
                                catch { }
                                finally
                                {
                                    if (vol != null) Marshal.ReleaseComObject(vol);
                                    if (dev != null) Marshal.ReleaseComObject(dev);
                                }
                            }
                        }
                    }

                    // Select the targeted subset from the live active microphones
                    var targeted = new List<MicInfo>();
                    if (target == "all")
                    {
                        targeted.AddRange(allMics);
                    }
                    else if (target == "default_comm")
                    {
                        MicInfo pick = allMics.Find(m => m.IsComm) ?? allMics.Find(m => m.IsDefault);
                        if (pick != null) targeted.Add(pick);
                    }
                    else if (target == "default_console")
                    {
                        MicInfo pick = allMics.Find(m => m.IsDefault) ?? allMics.Find(m => m.IsComm);
                        if (pick != null) targeted.Add(pick);
                    }
                    else
                    {
                        MicInfo pick = allMics.Find(m => string.Equals(m.Id, target, StringComparison.OrdinalIgnoreCase));
                        if (pick != null) targeted.Add(pick);
                        else micTargetMissing = true;
                    }

                    micCount = targeted.Count;
                    if (micCount == 0)
                    {
                        micAvailable = false;
                        micMuted = false;
                        micVolume = 0;
                        micActiveName = micTargetMissing ? "Selected Mic Offline" : "No Active Mic";
                        return;
                    }

                    micAvailable = true;
                    int mutedTotal = 0;
                    foreach (var m in targeted)
                    {
                        if (m.Muted) mutedTotal++;
                    }
                    micMutedCount = mutedTotal;

                    // STRICT TRUTH: Only report muted when EVERY targeted microphone confirms muted!
                    micMuted = (mutedTotal == micCount);

                    MicInfo primary = targeted.Find(m => m.IsComm) ?? targeted.Find(m => m.IsDefault) ?? targeted[0];
                    micVolume = primary.Volume;

                    if (target == "all")
                    {
                        micActiveName = micCount == 1
                            ? targeted[0].Name
                            : ("All Active Mics (" + micCount + ")");
                    }
                    else
                    {
                        micActiveName = targeted[0].Name;
                    }
                }
                catch
                {
                    micAvailable = false;
                }
                finally
                {
                    if (coll != null) Marshal.ReleaseComObject(coll);
                    if (enumerator != null) Marshal.ReleaseComObject(enumerator);
                }
            }
        }

        private static IMicVolumeControl OpenRenderVolume()
        {
            IAudioDeviceLocator enumerator = null;
            IAudioDevice dev = null;
            try
            {
                enumerator = CreateEnumerator();
                if (enumerator == null) return null;
                int hr = enumerator.GetDefaultEndpoint(FlowRender, RoleMultimedia, out dev);
                if (hr != 0 || dev == null)
                {
                    hr = enumerator.GetDefaultEndpoint(FlowRender, RoleConsole, out dev);
                }
                if (hr != 0 || dev == null) return null;
                return ActivateVolume(dev);
            }
            finally
            {
                if (dev != null) Marshal.ReleaseComObject(dev);
                if (enumerator != null) Marshal.ReleaseComObject(enumerator);
            }
        }

        private static void ReadRenderState(out bool available, out bool muted, out int volumePct)
        {
            available = false;
            muted = false;
            volumePct = 0;
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenRenderVolume();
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

        private static void ToggleRenderMute()
        {
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenRenderVolume();
                    if (vol == null) return;
                    bool current;
                    if (vol.GetMute(out current) == 0)
                    {
                        Guid ctx = Guid.Empty;
                        vol.SetMute(!current, ref ctx);
                    }
                }
                catch { }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        private static void AdjustRenderVolume(int deltaPct)
        {
            lock (AudioLock)
            {
                IMicVolumeControl vol = null;
                try
                {
                    vol = OpenRenderVolume();
                    if (vol == null) return;
                    float current;
                    if (vol.GetMasterScalar(out current) == 0)
                    {
                        float next = Math.Max(0f, Math.Min(1f, current + (deltaPct / 100f)));
                        Guid ctx = Guid.Empty;
                        vol.SetMasterScalar(next, ref ctx);
                    }
                }
                catch { }
                finally
                {
                    if (vol != null) Marshal.ReleaseComObject(vol);
                }
            }
        }

        // -------------------------------------------------------------------
        // Focus-Safe Background Shortcut Dispatch (AttachThreadInput + SendInput)
        // -------------------------------------------------------------------
        private static bool IsSameProcessForeground(IntPtr targetHwnd)
        {
            IntPtr fg = GetForegroundWindow();
            if (fg == IntPtr.Zero) return false;
            if (fg == targetHwnd) return true;

            uint fgPid, targetPid;
            GetWindowThreadProcessId(fg, out fgPid);
            GetWindowThreadProcessId(targetHwnd, out targetPid);
            return fgPid != 0 && fgPid == targetPid;
        }

        private static bool ForceForeground(IntPtr targetHwnd)
        {
            if (targetHwnd == IntPtr.Zero || !IsWindow(targetHwnd)) return false;

            IntPtr fg = GetForegroundWindow();
            if (fg == targetHwnd) return true;

            uint curThread = GetCurrentThreadId();
            uint fgPid, targetPid;
            uint fgThread = fg != IntPtr.Zero ? GetWindowThreadProcessId(fg, out fgPid) : 0;
            uint targetThread = GetWindowThreadProcessId(targetHwnd, out targetPid);

            bool attachedFg = false;
            bool attachedTarget = false;
            try
            {
                AllowSetForegroundWindow(AsfwAny);
                if (fgThread != 0 && fgThread != curThread)
                {
                    attachedFg = AttachThreadInput(curThread, fgThread, true);
                }
                if (targetThread != 0 && targetThread != curThread && targetThread != fgThread)
                {
                    attachedTarget = AttachThreadInput(curThread, targetThread, true);
                }

                BringWindowToTop(targetHwnd);
                SetForegroundWindow(targetHwnd);
            }
            finally
            {
                if (attachedTarget) AttachThreadInput(curThread, targetThread, false);
                if (attachedFg) AttachThreadInput(curThread, fgThread, false);
            }

            return IsSameProcessForeground(targetHwnd);
        }

        private static INPUT MakeKeyInput(ushort vk, bool keyUp)
        {
            return new INPUT
            {
                type = InputKeyboard,
                u = new InputUnion
                {
                    ki = new KEYBDINPUT
                    {
                        wVk = vk,
                        wScan = (ushort)MapVirtualKey(vk, 0),
                        dwFlags = keyUp ? KeyEventKeyUp : 0,
                        time = 0,
                        dwExtraInfo = IntPtr.Zero
                    }
                }
            };
        }

        private static void DispatchShortcut(IntPtr targetHwnd, string combo, bool restoreFocus)
        {
            if (string.IsNullOrWhiteSpace(combo)) return;

            var tokens = combo.Split(new[] { '+' }, StringSplitOptions.RemoveEmptyEntries);
            var mods = new List<ushort>();
            ushort mainKey = 0;

            foreach (var raw in tokens)
            {
                string t = raw.Trim().ToUpperInvariant();
                if (t == "CTRL" || t == "CONTROL") mods.Add(0x11);
                else if (t == "SHIFT") mods.Add(0x10);
                else if (t == "ALT") mods.Add(0x12);
                else mainKey = ResolveVirtualKey(t);
            }

            if (mainKey == 0) return;

            IntPtr prevFg = GetForegroundWindow();
            bool switchedFocus = false;

            if (targetHwnd != IntPtr.Zero && IsWindow(targetHwnd))
            {
                if (!IsSameProcessForeground(targetHwnd))
                {
                    if (IsIconic(targetHwnd))
                    {
                        ShowWindow(targetHwnd, SwRestore);
                    }

                    ForceForeground(targetHwnd);

                    // Wait up to 180ms for the meeting app to actually take foreground
                    bool focused = IsSameProcessForeground(targetHwnd);
                    for (int attempt = 0; !focused && attempt < 12; attempt++)
                    {
                        Thread.Sleep(15);
                        if (attempt == 4) ForceForeground(targetHwnd);
                        focused = IsSameProcessForeground(targetHwnd);
                    }

                    if (!focused)
                    {
                        // Never fire shortcuts (especially Ctrl+W / Ctrl+L) into an unrelated window!
                        Console.Error.WriteLine("Focus lock prevented targeting hwnd=" + targetHwnd.ToInt64() + " for " + combo);
                        return;
                    }
                    switchedFocus = true;
                    Thread.Sleep(35);
                }
            }

            var downEvents = new List<INPUT>();
            foreach (ushort m in mods) downEvents.Add(MakeKeyInput(m, false));
            downEvents.Add(MakeKeyInput(mainKey, false));

            var upEvents = new List<INPUT>();
            upEvents.Add(MakeKeyInput(mainKey, true));
            for (int i = mods.Count - 1; i >= 0; i--) upEvents.Add(MakeKeyInput(mods[i], true));

            int inputSize = Marshal.SizeOf(typeof(INPUT));
            SendInput((uint)downEvents.Count, downEvents.ToArray(), inputSize);
            Thread.Sleep(30);
            SendInput((uint)upEvents.Count, upEvents.ToArray(), inputSize);

            if (restoreFocus && switchedFocus && prevFg != IntPtr.Zero && prevFg != targetHwnd && IsWindow(prevFg))
            {
                Thread.Sleep(90);
                ForceForeground(prevFg);
            }
        }

        private static ushort ResolveVirtualKey(string token)
        {
            if (token.Length == 1)
            {
                char c = token[0];
                if (c >= 'A' && c <= 'Z') return (ushort)c;
                if (c >= '0' && c <= '9') return (ushort)c;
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

        private static string BuildMicsJson(List<MicInfo> mics)
        {
            if (mics == null || mics.Count == 0) return "[]";
            var items = new List<string>(mics.Count);
            foreach (var m in mics)
            {
                items.Add(
                    "{\"id\":\"" + EscapeJson(m.Id) +
                    "\",\"name\":\"" + EscapeJson(m.Name) +
                    "\",\"muted\":" + (m.Muted ? "true" : "false") +
                    ",\"volume\":" + m.Volume +
                    ",\"isDefault\":" + (m.IsDefault ? "true" : "false") +
                    ",\"isComm\":" + (m.IsComm ? "true" : "false") + "}"
                );
            }
            return "[" + string.Join(",", items.ToArray()) + "]";
        }

        private static void EmitSnapshot(bool force)
        {
            bool micAvail, micMuted, micTargetMissing, spkAvail, spkMuted;
            int micVol, micCount, micMutedCount, spkVol;
            string micActiveName;
            List<MicInfo> allMics;

            ReadCaptureSnapshot(
                out micAvail,
                out micMuted,
                out micVol,
                out micCount,
                out micMutedCount,
                out micTargetMissing,
                out micActiveName,
                out allMics
            );
            ReadRenderState(out spkAvail, out spkMuted, out spkVol);
            string winJson = BuildWindowsJson();
            string micsJson = BuildMicsJson(allMics);

            string payload =
                "{\"micAvailable\":" + (micAvail ? "true" : "false") +
                ",\"micMuted\":" + (micMuted ? "true" : "false") +
                ",\"micVolume\":" + micVol +
                ",\"micTarget\":\"" + EscapeJson(_micTarget) + "\"" +
                ",\"micCount\":" + micCount +
                ",\"micMutedCount\":" + micMutedCount +
                ",\"micTargetMissing\":" + (micTargetMissing ? "true" : "false") +
                ",\"micActiveName\":\"" + EscapeJson(micActiveName) + "\"" +
                ",\"mics\":" + micsJson +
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
