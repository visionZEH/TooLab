using System.Drawing.Drawing2D;

namespace Nadir;

/// One look for everything outside the wallpaper itself: black, white hairlines, small fixed-width type, red marks.
static class Style
{
    public static readonly Color Red = Color.FromArgb(255, 0, 0);
    static readonly string Face = FontFamily.Families.Any(f => f.Name == "Cascadia Mono") ? "Cascadia Mono" : "Consolas";
    public static Font Type(float points, bool chinese = false) => new(chinese ? "Microsoft YaHei UI" : Face, points);
    public static void Cross(Graphics g, int x, int y, int arm, int w, Color c)
    {
        using var b = new SolidBrush(c);
        g.FillRectangle(b, x - arm, y - w / 2, arm * 2 + w, w);
        g.FillRectangle(b, x - w / 2, y - arm, w, arm * 2 + w);
    }
}

/// A flat window without a frame: heading, text, small print below a line, and one or two answers.
sealed class Notice : Form
{
    const TextFormatFlags Wrap = TextFormatFlags.WordBreak | TextFormatFlags.NoPadding;
    readonly string heading, body, small;
    readonly Font big, normal, fine, name = Style.Type(8);
    readonly float s;
    readonly Rectangle headAt, bodyAt, smallAt;
    readonly int line;

    int Px(float v) => (int)Math.Round(v * s);

    Notice(string heading, string body, string small, string yes, string? no)
    {
        (this.heading, this.body, this.small) = (heading, body, small);
        s = DeviceDpi / 96f;
        var cn = heading.Any(c => c > 0x2E80);
        (big, normal, fine) = (Style.Type(13, cn), Style.Type(9, cn), Style.Type(8, cn));
        AutoScaleMode = AutoScaleMode.None;
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.CenterScreen;
        (Text, BackColor, ForeColor, DoubleBuffered, TopMost) = ("NADIR", Color.Black, Color.White, true, true);
        AccessibleDescription = $"{heading} {body} {small}"; // the text is painted, so say it to screen readers here
        Icon = Icon.ExtractAssociatedIcon(Environment.ProcessPath!);
        int left = Px(40), wide = Px(520), y = Px(84);
        Rectangle Place(string t, Font f, int gap)
        {
            var r = new Rectangle(left, y, wide, t == "" ? 0 : TextRenderer.MeasureText(t, f, new Size(wide, 0), Wrap).Height);
            y = r.Bottom + gap;
            return r;
        }
        headAt = Place(heading, big, Px(20));
        bodyAt = Place(body, normal, Px(26));
        line = y;
        if (small != "") y += Px(18);
        smallAt = Place(small, fine, Px(30));
        var right = left + wide;
        foreach (var (text, answer) in new[] { (yes, DialogResult.Yes), (no, DialogResult.No) })
        {
            if (text == null) continue;
            var b = new Answer(text, Px(1)) { DialogResult = answer, Font = normal };
            b.Size = TextRenderer.MeasureText(text, normal, Size.Empty, TextFormatFlags.NoPadding) + new Size(Px(4), Px(14));
            b.Location = new Point(right -= b.Width, y);
            right -= Px(32);
            Controls.Add(b);
            if (answer == DialogResult.No || no == null) { CancelButton = b; ActiveControl = b; } // agreeing takes a deliberate step
        }
        ClientSize = new Size(wide + left * 2, y + Px(62));
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        Style.Cross(g, Px(48), Px(44), Px(8), Px(2), Style.Red);
        TextRenderer.DrawText(g, "N A D I R", name, new Point(Px(68), Px(37)), Color.White, TextFormatFlags.NoPadding);
        TextRenderer.DrawText(g, heading, big, headAt, Color.White, Wrap);
        TextRenderer.DrawText(g, body, normal, bodyAt, Color.White, Wrap);
        if (small == "") return;
        g.FillRectangle(Brushes.White, bodyAt.X, line, bodyAt.Width, Px(1));
        g.FillRectangle(Brushes.Red, bodyAt.X, line, Px(40), Px(1));
        TextRenderer.DrawText(g, small, fine, smallAt, Color.White, Wrap);
    }

    protected override void WndProc(ref Message m)
    {
        base.WndProc(ref m);
        if (m.Msg == 0x84 && m.Result == 1) m.Result = 2; // drag it by any empty part
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) { big.Dispose(); normal.Dispose(); fine.Dispose(); name.Dispose(); }
        base.Dispose(disposing);
    }

    /// True when the first answer was chosen.
    public static bool Ask(string heading, string body, string small, string yes, string? no = null)
    {
        using var n = new Notice(heading, body, small, yes, no);
        return n.ShowDialog() == DialogResult.Yes;
    }

    /// Plain text over a hairline, red while pointed at or focused.
    sealed class Answer : Button
    {
        readonly int hair;
        bool over;
        public Answer(string text, int hair) { (Text, this.hair, Cursor) = (text, hair, Cursors.Hand); SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer, true); }
        protected override void OnMouseEnter(EventArgs e) { over = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { over = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnGotFocus(EventArgs e) { Invalidate(); base.OnGotFocus(e); }
        protected override void OnLostFocus(EventArgs e) { Invalidate(); base.OnLostFocus(e); }
        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.Clear(Color.Black);
            TextRenderer.DrawText(e.Graphics, Text, Font, ClientRectangle, Color.White, TextFormatFlags.NoPadding | TextFormatFlags.HorizontalCenter | TextFormatFlags.Top | TextFormatFlags.NoPrefix);
            var on = over || Focused;
            e.Graphics.FillRectangle(on ? Brushes.Red : Brushes.White, 0, Height - hair * (on ? 3 : 1), Width, hair * (on ? 3 : 1));
        }
    }
}

/// The tray menu in the same look.
sealed class MenuLook : ToolStripRenderer
{
    protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e) => e.Graphics.Clear(Color.Black);
    protected override void OnRenderImageMargin(ToolStripRenderEventArgs e) { }
    protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e) { }

    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e)
    {
        if (!e.Item.Selected) return;
        int h = e.Item.Height, w = Math.Max(2, h / 16);
        e.Graphics.FillRectangle(Brushes.Red, 0, h / 2 - w / 2, h / 2, w); // a short red line leads to the chosen item
    }

    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e) { e.TextColor = Color.White; base.OnRenderItemText(e); }

    protected override void OnRenderItemCheck(ToolStripItemImageRenderEventArgs e)
    {
        var r = e.ImageRectangle;
        var w = Math.Max(2, e.Item.Height / 16);
        Style.Cross(e.Graphics, r.X + r.Width / 2, e.Item.Height / 2, r.Width / 3, w, Style.Red);
    }

    protected override void OnRenderSeparator(ToolStripSeparatorRenderEventArgs e) =>
        e.Graphics.FillRectangle(Brushes.White, e.Item.Height * 2, e.Item.Height / 2, e.Item.Width - e.Item.Height * 4, 1);

    protected override void OnRenderArrow(ToolStripArrowRenderEventArgs e)
    {
        var r = e.ArrowRectangle;
        int a = Math.Max(3, r.Height / 6), x = r.X + r.Width / 2, y = r.Y + r.Height / 2;
        using var p = new Pen(Color.White, Math.Max(1, r.Height / 24));
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        e.Graphics.DrawLines(p, new Point[] { new(x - a / 2, y - a), new(x + a / 2, y), new(x - a / 2, y + a) });
    }
}
