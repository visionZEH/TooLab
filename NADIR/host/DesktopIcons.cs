using System.Drawing.Imaging;
using System.Runtime.InteropServices;
using System.Text.Json;

namespace Nadir;

/// Where the desktop icons are and their outlines. File names are never read, and nothing is saved.
sealed class DesktopIcons
{
    const int Size = 96;
    readonly Dictionary<string, int> known = new(); // item identifier -> index in art
    readonly List<string?> art = new();

    public string? Read(Rectangle screen)
    {
        var view = View();
        if (view == null) return null;
        view.GetWindow(out var h);
        var list = Native.FindWindowEx(h, 0, "SysListView32", null);
        var at = new List<int[]>();
        var icon = 48;
        if (list != 0 && Native.IsWindowVisible(list)) // empty when the icons are switched off
        {
            var folder = (IFolderView2)view;
            folder.GetViewModeAndIconSize(out _, out icon);
            icon = (int)Math.Round(icon * Native.GetDpiForWindow(list) / 96.0);
            folder.ItemCount(2, out var count);
            for (var i = 0; i < count; i++)
            {
                if (folder.Item(i, out var id) != 0) continue;
                try
                {
                    if (folder.GetItemPosition(id, out var p) != 0) continue;
                    Native.MapWindowPoints(list, 0, ref p, 1);
                    at.Add([p.X - screen.X, p.Y - screen.Y, Outline(id)]);
                }
                finally { Marshal.FreeCoTaskMem(id); }
            }
        }
        return JsonSerializer.Serialize(new { type = "icons", icon, at, art });
    }

    static IShellView? View()
    {
        var type = Type.GetTypeFromCLSID(new("9BA05972-F6A8-11CF-A442-00A0C90A8F39"))!; // ShellWindows
        var windows = Activator.CreateInstance(type)!;
        var found = type.InvokeMember("FindWindowSW", System.Reflection.BindingFlags.InvokeMethod, null, windows, [0, null, 8, 0, 1]);
        if (found is not IServiceProvider services) return null;
        Guid top = new("4C96BE40-915C-11CF-99D3-00AA004AE837"), browser = typeof(IShellBrowser).GUID;
        if (services.QueryService(ref top, ref browser, out var b) != 0) return null;
        return ((IShellBrowser)b).QueryActiveShellView(out var v) == 0 ? v : null;
    }

    /// Index of the item's outline: a small picture holding only its transparency.
    int Outline(nint id)
    {
        int n = 0, c;
        while ((c = (ushort)Marshal.ReadInt16(id, n)) != 0) n += c;
        var raw = new byte[n];
        Marshal.Copy(id, raw, 0, n);
        var key = Convert.ToBase64String(raw);
        if (known.TryGetValue(key, out var k)) return k;
        art.Add(Draw(id));
        return known[key] = art.Count - 1;
    }

    static string? Draw(nint id)
    {
        var iid = typeof(IShellItemImageFactory).GUID;
        if (Native.SHCreateItemFromIDList(id, ref iid, out var f) != 0) return null;
        if (((IShellItemImageFactory)f).GetImage(new(Size, Size), 4, out var bmp) != 0) return null; // 4: icon, not thumbnail
        try
        {
            var info = new Native.Bitmap();
            Native.GetObject(bmp, Marshal.SizeOf<Native.Bitmap>(), ref info);
            if (info.BitsPixel != 32) return null;
            var px = new byte[info.WidthBytes * info.Height];
            Native.GetBitmapBits(bmp, px.Length, px);
            for (var i = 0; i < px.Length; i += 4) px[i] = px[i + 1] = px[i + 2] = 0;
            using var b = new System.Drawing.Bitmap(info.Width, info.Height, PixelFormat.Format32bppArgb);
            var d = b.LockBits(new(0, 0, b.Width, b.Height), ImageLockMode.WriteOnly, b.PixelFormat);
            for (var y = 0; y < b.Height; y++) Marshal.Copy(px, y * info.WidthBytes, d.Scan0 + y * d.Stride, b.Width * 4);
            b.UnlockBits(d);
            using var s = new MemoryStream();
            b.Save(s, ImageFormat.Png);
            return "data:image/png;base64," + Convert.ToBase64String(s.ToArray());
        }
        finally { Native.DeleteObject(bmp); }
    }
}

[ComImport, Guid("6D5140C1-7436-11CE-8034-00AA006009FA"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IServiceProvider { [PreserveSig] int QueryService(ref Guid service, ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object found); }

[ComImport, Guid("000214E2-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IShellBrowser
{
    void GetWindow(); void ContextSensitiveHelp(); void InsertMenusSB(); void SetMenuSB(); void RemoveMenusSB(); void SetStatusTextSB();
    void EnableModelessSB(); void TranslateAcceleratorSB(); void BrowseObject(); void GetViewStateStream(); void GetControlWindow(); void SendControlMsg();
    [PreserveSig] int QueryActiveShellView(out IShellView view);
}

[ComImport, Guid("000214E3-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IShellView { [PreserveSig] int GetWindow(out nint hwnd); }

[ComImport, Guid("1af3a467-214f-4298-908e-06b03e0b39f9"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IFolderView2
{
    void GetCurrentViewMode(); void SetCurrentViewMode(); void GetFolder();
    [PreserveSig] int Item(int index, out nint id);
    [PreserveSig] int ItemCount(uint flags, out int count);
    void Items(); void GetSelectionMarkedItem(); void GetFocusedItem();
    [PreserveSig] int GetItemPosition(nint id, out Point at);
    void GetSpacing(); void GetDefaultSpacing(); void GetAutoArrange(); void SelectItem(); void SelectAndPositionItems();
    void SetGroupBy(); void GetGroupBy(); void SetViewProperty(); void GetViewProperty(); void SetTileViewProperties(); void SetExtendedTileViewProperties();
    void SetText(); void SetCurrentFolderFlags(); void GetCurrentFolderFlags(); void GetSortColumnCount(); void SetSortColumns(); void GetSortColumns();
    void GetItem(); void GetVisibleItem(); void GetSelectedItem(); void GetSelection(); void GetSelectionState(); void InvokeVerbOnSelection();
    void SetViewModeAndIconSize();
    [PreserveSig] int GetViewModeAndIconSize(out int mode, out int size);
}

[ComImport, Guid("bcc18b79-ba16-442f-80c4-8a59c30c463b"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IShellItemImageFactory { [PreserveSig] int GetImage(Size size, int flags, out nint bitmap); }
