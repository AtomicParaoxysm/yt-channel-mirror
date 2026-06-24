# Builds dist/ChannelMirror.exe. Run from the repo root or this folder.
# Requires: pip install -r requirements.txt pyinstaller
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
python -m PyInstaller --noconfirm --clean packaging/ChannelMirror.spec
Write-Output "Built: $root/dist/ChannelMirror.exe"
Write-Output "Next: compile packaging/windows_installer.iss with Inno Setup to produce a proper installer."
