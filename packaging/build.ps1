# Builds the Windows installer: dist\BD-Tech-Job-Alert-Setup-<version>.exe
#   powershell -ExecutionPolicy Bypass -File packaging\build.ps1
# Needs Python with: pip install pyinstaller pypdf anthropic playwright
# and Inno Setup 6 or 7 (https://jrsoftware.org/isinfo.php) for the installer step.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$version = py -c "import jobalert; print(jobalert.__version__)"

# 1. The app: a folder with "BD Tech Job Alert.exe", Python and every package it uses.
py -m PyInstaller --noconfirm --clean --windowed --name "BD Tech Job Alert" `
    --distpath build\app --workpath build\work --specpath build `
    --add-data "$root\jobalert\catalog;jobalert\catalog" `
    --add-data "$root\jobalert\web;jobalert\web" `
    --add-data "$root\config.example.json;." `
    --collect-submodules jobalert `
    --collect-data anthropic `
    packaging\launcher.py
if ($LASTEXITCODE) { throw "PyInstaller failed" }

# 2. The installer.
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $iscc = @(foreach ($v in 7, 6) { foreach ($d in ${env:ProgramFiles(x86)}, $env:ProgramFiles, "$env:LOCALAPPDATA\Programs") {
        "$d\Inno Setup $v\ISCC.exe" } }) | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) { Write-Host "Inno Setup not found: the app is in build\app, but no installer was made."; exit 1 }
& $iscc /Qp "/DAppVersion=$version" "/DSourceDir=$root\build\app\BD Tech Job Alert" "/O$root\dist" packaging\installer.iss
if ($LASTEXITCODE) { throw "Inno Setup failed" }
Get-ChildItem dist\*.exe | Select-Object Name, @{n="MB"; e={[math]::Round($_.Length / 1MB, 1)}}
