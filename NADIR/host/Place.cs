using System.Net.Http;
using System.Text.Json;

namespace Nadir;

/// Which place the wallpaper shows. The public IP address is looked up only after the user agrees.
static class Place
{
    static readonly string Where = Path.Combine(Program.Data, "place.json");
    const string Service = "ipwho.is";
    const string Disclaimer = "Disclaimer: the pictures, weather, air quality and satellite positions are for viewing only. They may be late, missing or wrong, and come without any warranty. Do not rely on them for navigation, aviation, emergencies, health or other safety decisions.";
    public static bool Known => File.Exists(Where);

    static void Save(string name, double lat, double lon) =>
        File.WriteAllText(Where, JsonSerializer.Serialize(new { name = name.ToUpperInvariant(), lat = Math.Round(lat, 2), lon = Math.Round(lon, 2) }));

    /// Explain, ask, and look the city up on agreement. True when the place was written.
    public static async Task<bool> Ask(bool zh)
    {
        var first = !Known;
        string T(string en, string cn) => zh ? cn : en;
        var agreed = Notice.Ask(
            T("SHOW THE CLOUDS OVER YOUR CITY?", "显示你所在城市上空的云图？"),
            T(
                $"If you agree, your public IP address is sent once to {Service}, an outside service, to estimate your city. NADIR does not store the address.\n\nThe city and its coordinates are saved only on this computer. The coordinates are sent to Open-Meteo to fetch the weather.\n\nThe result may be wrong, for example with a VPN. You can change it in data\\place.json.",
                $"如果同意，你的公网 IP 会发送一次给外部服务 {Service}，用来估算你所在的城市。NADIR 不保存 IP。\n\n城市名和坐标只存在这台电脑上，其中坐标会发给 Open-Meteo 用来获取天气。\n\n结果可能不准，例如使用 VPN 时。你可以在 data\\place.json 里修改。"),
            T(Disclaimer, "免责声明：云图、天气、空气质量和卫星位置仅供观赏参考，可能延迟、缺失或有误，不提供任何保证。请勿用于航行、航空、防灾、健康等安全决策。"),
            T("AGREE AND FIND MY CITY", "同意并定位"),
            first ? T("USE TOKYO", "先用东京") : T("CANCEL", "取消"));
        if (agreed)
        {
            try
            {
                using var web = new HttpClient { Timeout = TimeSpan.FromSeconds(10) };
                var r = JsonDocument.Parse(await web.GetStringAsync($"https://{Service}/?fields=success,city,latitude,longitude")).RootElement;
                string city = r.GetProperty("city").GetString() ?? "";
                double lat = r.GetProperty("latitude").GetDouble(), lon = r.GetProperty("longitude").GetDouble();
                if (city == "") throw new FormatException("no city");
                if (InView(lat, lon))
                {
                    Save(city, lat, lon);
                    Program.Log("place set from IP address");
                    return true;
                }
                Tell(T($"{city} is outside the area Himawari-9 can see.", $"{city} 不在向日葵 9 号能看到的范围内。"));
            }
            catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException or FormatException)
            {
                Program.Log("place not found: " + e.Message);
                Tell(T("Your city could not be found.", "没能查到你所在的城市。"));
            }
        }
        if (!first) return false;
        Save("Tokyo", 35.68, 139.69);
        return true;

        void Tell(string what) => Notice.Ask(first ? T("SHOWING TOKYO", "先显示东京") : T("PLACE NOT CHANGED", "位置没有改变"), what, "", "OK");
    }

    /// Within 60 degrees of the point below Himawari-9, at 140.7 E on the equator.
    static bool InView(double lat, double lon) => Math.Cos(lat * Math.PI / 180) * Math.Cos((lon - 140.7) * Math.PI / 180) > .5;
}
