# Installs what NADIR needs, builds it into app\ and starts it. Run again after changing the source.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
foreach ($need in @(@('python', 'Python 3, https://www.python.org/downloads/'), @('dotnet', 'the .NET 8 SDK, https://dotnet.microsoft.com/download/dotnet/8.0'))) {
    if (-not (Get-Command $need[0] -ErrorAction SilentlyContinue)) { throw "NADIR needs $($need[1])" }
}
$exe = Join-Path $root 'app\NADIR.exe'
if (Test-Path $exe) { & $exe --exit; Start-Sleep 2 } # a running copy would block its own replacement
python -m pip install --quiet --disable-pip-version-check -r (Join-Path $root 'requirements.txt')
if ($LASTEXITCODE) { throw 'The Python packages could not be installed.' }
dotnet publish (Join-Path $root 'windows') -c Release -o (Join-Path $root 'app') -nologo -v quiet
if ($LASTEXITCODE) { throw 'NADIR could not be built.' }
if ($args -notcontains '--build-only') { Start-Process $exe }
"NADIR is ready: $exe"
