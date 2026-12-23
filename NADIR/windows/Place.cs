using System.Diagnostics;
using System.Text.Json;

namespace Nadir;

/// All wording, shared with the Mac program.
static class Words
{
    static readonly JsonElement All = JsonDocument.Parse(File.ReadAllText(Path.Combine(Program.Root, "text.json"))).RootElement;
    public static string Say(string group, string key, bool zh) => All.GetProperty(group).GetProperty(key)[zh ? 1 : 0].GetString()!;
}

/// Which place the wallpaper shows. The public IP address is looked up only after the user agrees.
static class Place
{
    public static bool Known => File.Exists(Path.Combine(Program.Data, "place.json"));

    /// Explain, ask, and let update.py look the city up on agreement. True when there is something new to show.
    public static async Task<bool> Ask(bool zh)
    {
        var first = !Known; // update.py starts with Tokyo when no place is set
        string P(string key) => Words.Say("prompt", key, zh);
        if (!Notice.Ask(P("heading"), P("body"), P("disclaimer"), P("agree"), P(first ? "tokyo" : "cancel"))) return first;
        var result = "failed";
        try
        {
            using var p = Process.Start(Program.Python("--locate"))!;
            var errors = p.StandardError.ReadToEndAsync();
            result = (await p.StandardOutput.ReadToEndAsync()).Trim();
            if (await errors is { Length: > 0 } e) Program.Log(e.Trim());
        }
        catch (System.ComponentModel.Win32Exception e) { Program.Log("update.py: " + e.Message); }
        Program.Log("place from IP address: " + result);
        if (result == "set") return true;
        Notice.Ask(Words.Say("result", first ? "showingTokyo" : "kept", zh), Words.Say("result", result == "outside" ? "outside" : "failed", zh), "", Words.Say("result", "ok", zh));
        return first;
    }
}
