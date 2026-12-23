using System.Diagnostics;
using System.Runtime.InteropServices;
using Microsoft.Win32;

namespace Nadir;

/// Tray program: keeps the wallpaper on the desktop and its pictures up to date.
static class Program
{
    public static readonly string Root = FindRoot();
    public static readonly string Data = Path.Combine(Root, "data");

    static string FindRoot()
    {
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d != null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "web", "index.html"))) return d.FullName;
        throw new FileNotFoundException("web\\index.html not found");
    }

    public static void Log(string s)
    {
        try
        {
            var f = new FileInfo(Path.Combine(Data, "host.log"));
            if (f.Exists && f.Length > 200_000) f.Delete();
            File.AppendAllText(f.FullName, $"{DateTime.Now:MM-dd HH:mm:ss} {s}{Environment.NewLine}");
        }
        catch (IOException) { }
    }

    [STAThread]
    static void Main(string[] args)
    {
        using var quit = new EventWaitHandle(false, EventResetMode.AutoReset, "NADIR.Wallpaper.Quit");
        if (args.Contains("--exit")) { quit.Set(); return; }
        using var one = new Mutex(true, "NADIR.Wallpaper", out var first);
        if (!first) return;
        quit.Reset();
        Directory.CreateDirectory(Data);
        ApplicationConfiguration.Initialize();
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException += (_, e) => Log(e.Exception.ToString());
        using var tray = new Tray();
        ThreadPool.RegisterWaitForSingleObject(quit, (_, _) => tray.Quit(), null, -1, true);
        Application.Run();
    }
}

sealed class Tray : NativeWindow, IDisposable
{
    const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
    readonly NotifyIcon icon = new();
    readonly SynchronizationContext ui;
    readonly System.Windows.Forms.Timer clock = new() { Interval = 10 * 60 * 1000 };
    readonly int taskbarCreated = Native.RegisterWindowMessage("TaskbarCreated");
    readonly List<(ToolStripMenuItem item, string en, string zh)> texts = [];
    static readonly string LanguageFile = Path.Combine(Program.Data, "language.txt");
    ToolStripDropDown[] menus = [];
    bool zh, asking;
    Wallpaper? wall;
    Process? update;

    public Tray()
    {
        CreateHandle(new CreateParams()); // hears when Explorer restarts
        ui = SynchronizationContext.Current ?? new WindowsFormsSynchronizationContext();
        var menu = new ContextMenuStrip { Renderer = new MenuLook(), BackColor = Color.Black };
        ToolStripMenuItem Add(ToolStripItemCollection to, string en, string cn, Action act)
        {
            var item = new ToolStripMenuItem("", null, (_, _) => act());
            to.Add(item);
            texts.Add((item, en, cn));
            return item;
        }
        Add(menu.Items, "Replay opening", "重播开场", () => wall?.Send("{\"type\":\"replay\"}"));
        Add(menu.Items, "Update now", "立即更新云图", Refresh);
        menu.Items.Add(new ToolStripSeparator());
        var language = Add(menu.Items, "Language", "语言", () => { });
        var english = new ToolStripMenuItem("English", null, (_, _) => SetLanguage(false));
        var chinese = new ToolStripMenuItem("中文", null, (_, _) => SetLanguage(true));
        language.DropDownItems.AddRange([english, chinese]);
        (language.DropDown.Renderer, language.DropDown.BackColor) = (menu.Renderer, Color.Black);
        menus = [menu, language.DropDown];
        Add(menu.Items, "Find my city by IP address...", "按 IP 定位城市...", Locate);
        var auto = Add(menu.Items, "Start with Windows", "开机启动", () => SetAutoStart(!AutoStart()));
        Add(menu.Items, "Exit", "退出", Quit);
        menu.Opening += (_, _) => { auto.Checked = AutoStart(); english.Checked = !zh; chinese.Checked = zh; };
        SetLanguage(File.Exists(LanguageFile) && File.ReadAllText(LanguageFile).Trim() == "zh");
        icon.Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath!);
        icon.Text = "NADIR";
        icon.ContextMenuStrip = menu;
        icon.Visible = true;
        clock.Tick += (_, _) => Refresh();
        clock.Start();
        SystemEvents.DisplaySettingsChanged += Moved;
        SystemEvents.PowerModeChanged += Woke;
        Show();
        if (Place.Known) Refresh(); else ui.Post(_ => Locate(), null); // first run: ask before anything is looked up
    }

    async void Locate()
    {
        if (asking) return;
        asking = true;
        try
        {
            if (!await Place.Ask(zh)) return;
            try { if (update is { HasExited: false }) { update.Kill(); update.WaitForExit(3000); } } catch (InvalidOperationException) { }
            Refresh();
        }
        finally { asking = false; }
    }

    void Show()
    {
        wall?.Dispose();
        wall = new Wallpaper { Greeting = LanguageMessage };
    }

    string LanguageMessage() => $"{{\"type\":\"language\",\"zh\":{(zh ? "true" : "false")}}}";

    void SetLanguage(bool chinese)
    {
        zh = chinese;
        foreach (var (item, en, cn) in texts) item.Text = zh ? cn : en;
        foreach (var m in menus) m.Font = Style.Type(9, zh);
        File.WriteAllText(LanguageFile, zh ? "zh" : "en");
        wall?.Send(LanguageMessage());
    }

    void Moved(object? s, EventArgs e) => ui.Post(_ => wall?.Fit(), null);
    void Woke(object? s, PowerModeChangedEventArgs e) { if (e.Mode == PowerModes.Resume) ui.Post(_ => Refresh(), null); }

    /// Run update.py out of sight; it does nothing when there is no newer picture.
    void Refresh()
    {
        if (!Place.Known || update is { HasExited: false }) return;
        try
        {
            var p = new Process
            {
                StartInfo = new("python", "-X utf8 update.py") { WorkingDirectory = Program.Root, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true },
                EnableRaisingEvents = true,
            };
            p.OutputDataReceived += (_, e) => { if (!string.IsNullOrWhiteSpace(e.Data)) Program.Log(e.Data); };
            p.ErrorDataReceived += (_, e) => { if (!string.IsNullOrWhiteSpace(e.Data)) Program.Log(e.Data); };
            p.Exited += (_, _) => ui.Post(_ => wall?.Send("{\"type\":\"refresh\"}"), null);
            p.Start();
            p.PriorityClass = ProcessPriorityClass.BelowNormal;
            p.BeginOutputReadLine();
            p.BeginErrorReadLine();
            update?.Dispose();
            update = p;
        }
        catch (Exception e) when (e is System.ComponentModel.Win32Exception or InvalidOperationException) { Program.Log("update.py: " + e.Message); }
    }

    static bool AutoStart()
    {
        using var k = Registry.CurrentUser.OpenSubKey(RunKey);
        return k?.GetValue("NADIR") is string s && s.Trim('"').Equals(Environment.ProcessPath, StringComparison.OrdinalIgnoreCase);
    }

    static void SetAutoStart(bool on)
    {
        using var k = Registry.CurrentUser.CreateSubKey(RunKey);
        if (on) k.SetValue("NADIR", $"\"{Environment.ProcessPath}\""); else k.DeleteValue("NADIR", false);
    }

    protected override void WndProc(ref Message m)
    {
        base.WndProc(ref m);
        if (m.Msg == taskbarCreated && icon.Visible) { Program.Log("Explorer restarted"); Show(); }
    }

    public void Quit() => ui.Post(_ => { icon.Visible = false; wall?.Dispose(); Application.Exit(); }, null);

    public void Dispose()
    {
        SystemEvents.DisplaySettingsChanged -= Moved;
        SystemEvents.PowerModeChanged -= Woke;
        clock.Dispose(); icon.Dispose(); DestroyHandle();
        try { if (update is { HasExited: false }) update.Kill(); } catch (InvalidOperationException) { }
    }
}
