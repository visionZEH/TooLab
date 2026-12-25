using System.Runtime.InteropServices;

namespace Nadir;

static class Native
{
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern int RegisterWindowMessage(string name);
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern nint FindWindow(string? cls, string? title);
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern nint FindWindowEx(nint parent, nint after, string? cls, string? title);
    [DllImport("user32")] public static extern nint SendMessageTimeout(nint h, uint msg, nint w, nint l, uint flags, uint ms, out nint result);
    [DllImport("user32")] public static extern nint GetWindowLongPtr(nint h, int index);
    [DllImport("user32")] public static extern nint SetWindowLongPtr(nint h, int index, nint value);
    [DllImport("user32")] public static extern bool SetLayeredWindowAttributes(nint h, uint key, byte alpha, uint flags);
    [DllImport("user32", SetLastError = true)] public static extern nint SetParent(nint h, nint parent);
    [DllImport("user32")] public static extern nint GetParent(nint h);
    [DllImport("user32")] public static extern bool ShowWindow(nint h, int how);
    [DllImport("user32")] public static extern bool IsWindowVisible(nint h);
    [DllImport("user32")] public static extern bool SetWindowPos(nint h, nint after, int x, int y, int w, int hh, uint flags);
    [DllImport("user32")] public static extern int MapWindowPoints(nint from, nint to, ref Point p, uint n);
    [DllImport("user32")] public static extern uint GetDpiForWindow(nint h);
    [DllImport("user32")] public static extern bool GetCursorPos(out Point p);
    [DllImport("user32")] public static extern nint WindowFromPoint(Point p);
    [DllImport("user32")] public static extern nint GetAncestor(nint h, uint flags);
    [DllImport("user32", CharSet = CharSet.Unicode)] public static extern int GetClassName(nint h, [Out] char[] name, int max);
    [DllImport("user32")] public static extern bool RegisterRawInputDevices(ref RawDevice d, uint n, int size);
    [DllImport("user32")] public static extern int GetRawInputData(nint raw, uint command, [Out] byte[] data, ref int size, int head);
    [DllImport("user32")] public static extern nint RegisterPowerSettingNotification(nint h, ref Guid setting, uint flags);
    [DllImport("user32")] public static extern bool UnregisterPowerSettingNotification(nint registration);
    [DllImport("shell32")] public static extern int SHCreateItemFromIDList(nint id, ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object item);
    [DllImport("gdi32", EntryPoint = "GetObjectW")] public static extern int GetObject(nint h, int size, ref Bitmap info);
    [DllImport("gdi32")] public static extern int GetBitmapBits(nint h, int size, [Out] byte[] bits);
    [DllImport("gdi32")] public static extern bool DeleteObject(nint h);

    [StructLayout(LayoutKind.Sequential)] public struct RawDevice { public ushort Page, Usage; public uint Flags; public nint Target; }
    [StructLayout(LayoutKind.Sequential)] public struct Bitmap { public int Type, Width, Height, WidthBytes; public ushort Planes, BitsPixel; public nint Bits; }
}
