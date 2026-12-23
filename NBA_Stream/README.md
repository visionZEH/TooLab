# NBA Stream Desktop

Personal Windows desktop schedule and lineup viewer. Shows Sydney local time, NBA.com game data, ESPN fallback schedules and third-party stream availability. Unaffiliated with the NBA.

## Run

Install Python 3.13 with Tk support and Chrome or Edge. From this folder run:

    python -m pip install -r requirements.txt
    python nba_schedule.py

The app checks external playback pages in separate muted browser contexts on startup and refresh. Watch opens a separate browser with audio enabled. Availability varies.

## Windows build

    python -m PyInstaller NBA赛程.spec

Keep the _internal folder beside the executable. This public build uses Windows system fonts and a Qt playback icon. It does not bundle NBA artwork or custom fonts. Team logos and player photos load from external sites at runtime and remain subject to their owners' terms.

## External services

Schedule refreshes can contact NBA.com, ESPN, 88kanqiu and third-party playback sites. Playback checks may simulate clicks on external pages. Third-party sites may serve ads or change without notice. Use only streams you are authorized to access. No video is included.

## Watch controls

Watch starts a dedicated Chrome or Edge session. It tries direct playback and up to three center clicks during startup. Once video advances with mute off, use the bottom controls or Space (pause), M (mute), Up/Down (volume), F (fullscreen). Open in browser bypasses these controls. An unmuted element cannot guarantee an audible audio track.

Run python test_watch.py for an offline Chrome test with two simulated popup attempts and a third click to start a canvas stream.

## Tray and reminders

Choose + Follow on an upcoming matchup for a Windows notification five minutes before tip-off. Following cancels the reminder when clicked again. Close hides the schedule in the notification area. Click the tray icon to restore it or right-click for Following and Quit. Keep the app running and Windows notifications enabled. No Windows startup entry is installed.

## Dynamic stream discovery

Startup and manual Refresh look up https://www.88kanqiu.tw/match/1/live and match each game by China date and team pair. The rendered source list supplies one main HTTPS embed per game. Localized links and home, away or SD variants are excluded. The player layout, moving frames, decoded audio and minimum 1280 x 720 resolution are checked in a muted browser. English language and broadcast rights cannot be determined from these signals.

Up to two playback checks run together. Scheduled refreshes reuse successful checks for unchanged URLs for up to 15 minutes. Closing to tray suspends scheduled video checks while reminders continue. No audio recognition model is needed.


## Verification scheduling

Each refresh discovers main links. Followed upcoming games go first, then live games, then games within 15 minutes of the advertised start. A delayed game still marked upcoming stays eligible for an hour after tip-off. Final games skip playback checks. Check now prioritizes a deferred matchup. Duplicate links share a playback check within a refresh. Automatic refreshes can reuse successful checks for unchanged URLs for 15 minutes. Hover over the completed status for discovery and total seconds plus probe, cache and deferral counts. Timings exclude the initial schedule fetch.

Design references include Streamlink's separate URL resolution and async-lru's sharing of concurrent work. No new runtime dependency was added.
