using System.Runtime.InteropServices;
using System.Text.Json;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Nadir;

/// The page, shown in a window between the desktop picture and the desktop icons.
sealed class Wallpaper : Form
{
    readonly WebView2 view = new() { Dock = DockStyle.Fill, DefaultBackgroundColor = Color.Black };
    readonly System.Windows.Forms.Timer pointer = new() { Interval = 15 }, icons = new() { Interval = 3000 }, sight = new() { Interval = 400 };
    readonly DesktopIcons desktop = new();
    Point last = new(int.MinValue, 0);
    bool over, ready, wheel, seen = true, lit = true;
    nint power;
    long moved, looked;
    string sent = "";
    public Func<string>? Greeting; // sent whenever the page has just loaded

    public Wallpaper()
    {
        FormBorderStyle = FormBorderStyle.None;
        ShowInTaskbar = false;
        StartPosition = FormStartPosition.Manual;
        BackColor = Color.Black;
        Bounds = Screen.PrimaryScreen!.Bounds;
        Controls.Add(view);
        pointer.Tick += (_, _) => Pointer();
        icons.Tick += (_, _) => { if (over) Icons(); };
        sight.Tick += (_, _) => Sight();
        Attach();
        var display = new Guid("6fe69556-704a-47a0-8f24-c28d936fda47"); // the display turning off and on
        power = Native.RegisterPowerSettingNotification(Handle, ref display, 0);
        Start();
    }

    protected override bool ShowWithoutActivation => true;
    protected override CreateParams CreateParams
    {
        get { var p = base.CreateParams; p.ExStyle |= 0x08000000 | 0x80; return p; } // no activation, not in Alt+Tab
    }

    void Attach()
    {
        var progman = Native.FindWindow("Progman", null);
        Native.SendMessageTimeout(progman, 0x052C, 0xD, 1, 0, 1000, out _); // makes Explorer split the desktop into layers
        var icons = Native.FindWindowEx(progman, 0, "SHELLDLL_DefView", null);
        var raised = icons != 0 && (Native.GetWindowLongPtr(progman, -20) & 0x00200000) != 0; // Windows 11 24H2 and later
        nint parent = 0;
        if (raised) parent = progman;
        else
        {
            for (nint w = 0; (w = Native.FindWindowEx(0, w, "WorkerW", null)) != 0;)
                if (Native.FindWindowEx(w, 0, "SHELLDLL_DefView", null) != 0) parent = Native.FindWindowEx(0, w, "WorkerW", null);
            if (parent == 0) parent = Native.FindWindowEx(progman, 0, "WorkerW", null);
            if (parent == 0) parent = progman;
        }
        var h = Handle;
        Native.SetWindowLongPtr(h, -16, (Native.GetWindowLongPtr(h, -16) & ~unchecked((nint)0x80000000)) | 0x40000000); // popup becomes child
        if (raised)
        {
            Native.SetWindowLongPtr(h, -20, Native.GetWindowLongPtr(h, -20) | 0x80000);
            Native.SetLayeredWindowAttributes(h, 0, 255, 2);
        }
        Native.SetParent(h, parent);
        Fit(raised ? icons : 0);
        Native.ShowWindow(h, 8);
        Program.Log($"attached to {parent:X}, raised {raised}, error {Marshal.GetLastWin32Error()}");
    }

    public void Fit() => Fit(null);

    void Fit(nint? above)
    {
        var b = Screen.PrimaryScreen!.Bounds;
        var p = new Point(b.X, b.Y);
        Native.MapWindowPoints(0, Native.GetParent(Handle), ref p, 1);
        Native.SetWindowPos(Handle, above ?? 0, p.X, p.Y, b.Width, b.Height, above is null or 0 ? 0x14u : 0x10u); // no activation
        sent = "";
        if (ready) Icons();
    }

    async void Start()
    {
        try
        {
            var env = await CoreWebView2Environment.CreateAsync(null, Path.Combine(Program.Data, "webview"));
            await view.EnsureCoreWebView2Async(env);
            var core = view.CoreWebView2;
            core.Settings.AreDefaultContextMenusEnabled = core.Settings.AreDevToolsEnabled = core.Settings.IsStatusBarEnabled = false;
            core.SetVirtualHostNameToFolderMapping("nadir.example", Program.Root, CoreWebView2HostResourceAccessKind.Allow);
            core.WebMessageReceived += (_, e) => Heard(e.WebMessageAsJson);
            core.ProcessFailed += (_, e) => { Program.Log("view failed: " + e.ProcessFailedKind); if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) core.Reload(); };
            core.Navigate("https://nadir.example/web/index.html");
        }
        catch (Exception e) { Program.Log(e.ToString()); }
    }

    void Heard(string json)
    {
        var m = JsonDocument.Parse(json).RootElement;
        if (m.TryGetProperty("ready", out _)) { ready = true; if (Greeting != null) Send(Greeting()); sent = ""; last = new(int.MinValue, 0); Icons(); seen = true; pointer.Start(); icons.Start(); sight.Start(); }
        if (m.TryGetProperty("centre", out var c)) Wheel(c.GetBoolean());
        if (m.TryGetProperty("log", out var l)) Program.Log("page: " + l);
    }

    public void Send(string json) { if (ready && !IsDisposed) view.CoreWebView2.PostWebMessageAsJson(json); }

    /// Tell the page where the pointer is, but only while nothing covers the desktop there.
    void Pointer()
    {
        if (!Native.GetCursorPos(out var p)) return;
        var now = Environment.TickCount64;
        if (p != last) moved = now;
        var pace = over && now - moved < 2000 ? 15 : 60; // look less often while nothing happens on the desktop
        if (pointer.Interval != pace) pointer.Interval = pace;
        if (p == last && now - looked < 500) return;
        last = p;
        looked = now;
        var b = Screen.PrimaryScreen!.Bounds;
        var on = b.Contains(p) && OnDesktop(p);
        if (on) Send($"{{\"type\":\"pointer\",\"at\":[{p.X - b.X},{p.Y - b.Y}]}}");
        else if (over) Send("{\"type\":\"pointer\",\"at\":null}");
        if (on && !over) Icons();
        over = on;
    }

    /// Tell the page when the desktop goes out of sight, behind windows or with the display off, and when it is back.
    void Sight()
    {
        var b = Screen.PrimaryScreen!.Bounds;
        var free = 0;
        if (lit && Native.GetCursorPos(out _)) // fails while the sign-in screen is up
            for (var i = 0; i < 12; i++)
                if (OnDesktop(new(b.X + b.Width * (2 * (i % 4) + 1) / 8, b.Y + b.Height * (2 * (i / 4) + 1) / 6))) free++;
        var now = free >= (seen ? 2 : 4); // a third of the screen counts as back; a last corner still counts as there
        if (now == seen) return;
        seen = now;
        Send($"{{\"type\":\"seen\",\"on\":{(now ? "true" : "false")}}}");
    }

    static bool OnDesktop(Point p)
    {
        var name = new char[64];
        var n = Native.GetClassName(Native.GetAncestor(Native.WindowFromPoint(p), 2), name, name.Length);
        return new string(name, 0, n) is "Progman" or "WorkerW";
    }

    void Icons()
    {
        try
        {
            var json = desktop.Read(Screen.PrimaryScreen!.Bounds);
            if (json == null || json == sent) return;
            if (sent == "") Program.Log("icons sent, " + json.Length / 1024 + " KB");
            sent = json;
            Send(json);
        }
        catch (Exception e) when (e is COMException or InvalidCastException or System.Reflection.TargetInvocationException) { Program.Log("icons: " + e.Message); }
    }

    /// Listen to the wheel and left button only while the centre is open. This observes them; the desktop still gets them.
    void Wheel(bool on)
    {
        if (on == wheel) return;
        wheel = on;
        var d = new Native.RawDevice { Page = 1, Usage = 2, Flags = on ? 0x100u : 1u, Target = on ? Handle : 0 };
        Native.RegisterRawInputDevices(ref d, 1, Marshal.SizeOf<Native.RawDevice>());
    }

    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0xFF && wheel)
        {
            var head = 8 + 2 * IntPtr.Size;
            var buf = new byte[128];
            var size = buf.Length;
            if (Native.GetRawInputData(m.LParam, 0x10000003, buf, ref size, head) > 0 && over)
            {
                var buttons = BitConverter.ToUInt16(buf, head + 4);
                if ((buttons & 0x400) != 0) Send($"{{\"type\":\"wheel\",\"by\":{-BitConverter.ToInt16(buf, head + 6)}}}");
                if ((buttons & 1) != 0) Send("{\"type\":\"press\"}");
            }
        }
        if (m.Msg == 0x218 && m.WParam == 0x8013) lit = Marshal.ReadInt32(m.LParam, 20) != 0; // follows the setting and its length
        base.WndProc(ref m);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) { ready = false; pointer.Dispose(); icons.Dispose(); sight.Dispose(); if (power != 0) Native.UnregisterPowerSettingNotification(power); if (wheel) Wheel(false); view.Dispose(); }
        base.Dispose(disposing);
    }
}
