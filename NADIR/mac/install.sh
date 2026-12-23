#!/bin/sh
# Installs what NADIR needs, builds it into app/ and starts it. Run again after changing the source.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
app="$root/app/NADIR.app"
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo "NADIR needs Apple's command line tools. Run: xcode-select --install" >&2
  exit 1
fi
[ -x "$root/.venv/bin/python3" ] || python3 -m venv "$root/.venv"
"$root/.venv/bin/python3" -m pip install --quiet --disable-pip-version-check -r "$root/requirements.txt"
osascript -e 'if application id "io.github.visionzeh.nadir" is running then tell application id "io.github.visionzeh.nadir" to quit' >/dev/null 2>&1 || true
rm -rf "$app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp "$root/mac/Info.plist" "$app/Contents/Info.plist"
sips -s format icns "$root/windows/nadir.ico" --out "$app/Contents/Resources/NADIR.icns" >/dev/null 2>&1 || echo "The icon was left out."
xcrun swiftc -O -swift-version 5 -target "$(uname -m)-apple-macos13.0" "$root"/mac/*.swift -o "$app/Contents/MacOS/NADIR"
codesign --force --sign - "$app"
[ "${1:-}" = --build-only ] || open "$app"
echo "NADIR is ready: $app"
