# NADIR

[中文](README.md) | English

![NADIR in motion: the opening scan, moving clouds, the readings in the middle and the infrared view](images/nadir.webp)

Near-real-time satellite clouds over your part of the world, as a desktop wallpaper for Windows and Mac. It sits behind your desktop icons and checks for a new picture every 10 minutes.

NADIR is named after the point on the ground directly below a satellite.

- Move the pointer to the middle of the screen to see the weather, the next 24 hours of temperature, wind, air quality, the next satellite to pass overhead and the point directly below it. Scroll to switch between them; it stays on the one you choose. Click an empty spot to close it. Move the pointer away and back to open it again.
- Move the pointer to a small cross on a cloud to see that cloud's speed, direction and path. The picture changes to the infrared view from the same moment.
- Come back to the desktop after half an hour or more and the clouds flow from the moment you left to now, in 3 to 7 seconds. Click an empty spot to skip. While windows cover the desktop, nothing is drawn.
- On Windows, desktop icons cast a faint shadow. The program reads only their positions and shapes, never file names.
- On-screen text, the location prompt and the menu are available in English and Chinese.

## Screens

<p>
  <img src="images/scan.jpg" width="49%" alt="The opening scan">
  <img src="images/clouds.jpg" width="49%" alt="The resting view; crosses mark clouds you can inspect">
  <img src="images/weather.jpg" width="49%" alt="Weather">
  <img src="images/day.jpg" width="49%" alt="Temperature over the next 24 hours">
  <img src="images/satellite.jpg" width="49%" alt="The next satellite to pass overhead">
  <img src="images/nadir.jpg" width="49%" alt="The point directly below that satellite">
  <img src="images/air.jpg" width="49%" alt="Air quality">
  <img src="images/infrared.jpg" width="49%" alt="The infrared view while pointing at a cloud">
</p>

The place shown is Tokyo.

## Install

Download this repository, open a terminal in the `NADIR` folder and run the installer for your system. It installs the Python packages, builds the program into `app/` and starts it. Run it again after an update.

### Windows

You need Windows 10 or 11, the [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0), [Python 3](https://www.python.org/downloads/) and the Microsoft Edge WebView2 Runtime.

```powershell
powershell -ExecutionPolicy Bypass -File windows\install.ps1
```

### Mac

You need macOS 13 or later and Apple's command line tools (`xcode-select --install`), which include Python 3.

```sh
sh mac/install.sh
```

The Mac version is new. It has been built and started on GitHub's Macs, but not yet used on an everyday one. It covers the main display and has no icon shadows.

### After installing

The first run downloads 14 hours of pictures and takes about two minutes. Use the NADIR icon in the Windows system tray (right-click) or the Mac menu bar to replay the opening, update now, change the language, start NADIR when you log in or exit.

## How it is organised

| Path | What it does | Used by |
| --- | --- | --- |
| `web/` | The picture and everything drawn on it | both |
| `update.py` | Downloads pictures, cloud movement and orbits, and finds your city if you agree | both |
| `text.json` | Wording of the menu and the prompts | both |
| `windows/` | Puts the page behind the desktop icons, tray menu, installer | Windows |
| `mac/` | The same for macOS, in Swift | Mac |

## Location and privacy

<img src="images/prompt.png" width="450" alt="The first-run prompt about location and the disclaimer">

The first time it runs, NADIR asks whether to find your city.

- **If you agree**, your public IP address is sent once to [ipwho.is](https://ipwho.is/), an outside service, to estimate your city. The result may be wrong, for example with a VPN. NADIR does not store the address.
- **If you decline**, no city lookup is made and Tokyo is shown.

The city and its coordinates are saved only on your computer, in `data/place.json`. The coordinates are sent to Open-Meteo to fetch the weather. As with any website, the services that supply the pictures, weather and orbits can see your IP address when NADIR downloads from them.

To look up your city again, choose "Find my city by IP address" in the menu. To set a place yourself, exit, edit the name, latitude and longitude in `data/place.json`, then open NADIR again. The pictures come from Himawari-9, so only places in the Asia-Pacific region work. If the city found is outside that area, the place stays as it was, or Tokyo on the first run.

## Disclaimer

The pictures, weather, air quality and satellite positions are for viewing only. They may be late, missing or wrong, and come without any warranty. Do not rely on them for navigation, aviation, emergencies, health or other safety decisions; use your local official sources instead. NADIR is a personal project and is not affiliated with the data providers below.

## Data sources

- Cloud and infrared pictures: Himawari-9, through [CIRA SLIDER](https://slider.cira.colostate.edu/). They are usually 20 to 50 minutes behind. This is not an official public API and may change.
- Weather and air quality: [Open-Meteo](https://open-meteo.com/), free for non-commercial use.
- Satellite orbits and launch details: [CelesTrak](https://celestrak.org/).
