# Foster.ai post-install setup, run by Setup.exe after it copies the app files.
# Creates the bundled Python 3.12, installs the pinned packages, makes sure the
# Visual C++ runtime TensorFlow needs is present, and verifies the result.
# Safe to run again: it repairs what is missing and skips what is already done.
param(
    [Parameter(Mandatory = $true)][string]$AppDir
)

$ErrorActionPreference = 'Continue'
$AppDir   = $AppDir.TrimEnd('\')
$PyDir    = Join-Path $AppDir 'python'
$Py       = Join-Path $PyDir 'python.exe'
$Payload  = Join-Path $AppDir 'installer'
$Reqs     = Join-Path $Payload 'requirements-installer.txt'
$BuildReqs = Join-Path $Payload 'requirements-build.txt'
$Marker   = Join-Path $PyDir '.foster-requirements'
$TmpDir   = Join-Path $AppDir 'tmp'
$LogFile  = Join-Path $AppDir 'install.log'

# Keep pip's temporary files next to the app instead of a possibly full system drive,
# and make sure Windows' own folders are on PATH (TensorFlow needs System32).
New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null
$env:TMP = $TmpDir; $env:TEMP = $TmpDir
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:PATH"
$env:PYTHONNOUSERSITE = '1'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'

Start-Transcript -Path $LogFile -Append | Out-Null
$Host.UI.RawUI.WindowTitle = 'Foster.ai setup'

function Step($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Fail($text) {
    Write-Host ""; Write-Host "SETUP FAILED: $text" -ForegroundColor Red
    Write-Host "Details are saved in: $LogFile"
    Stop-Transcript | Out-Null
    exit 1
}
function Test-Imports {
    & $Py -c "import PIL.Image, flask, bcrypt, cv2, numpy, tensorflow, mediapipe, webview, clr" 2>$null
    return ($LASTEXITCODE -eq 0)
}

Write-Host "Foster.ai setup - this downloads about 1 GB of AI libraries the first time." -ForegroundColor Green
Write-Host "Please keep this window open until it finishes."

# ---------------------------------------------------------------- Visual C++ runtime
Step 'Checking the Microsoft Visual C++ runtime'
if (Test-Path "$env:SystemRoot\System32\msvcp140_1.dll") {
    Write-Host 'Already installed.'
} else {
    Write-Host 'Not found. Downloading it from Microsoft (Windows will ask for permission)...'
    $redist = Join-Path $TmpDir 'vc_redist.x64.exe'
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile $redist -UseBasicParsing
        $p = Start-Process -FilePath $redist -ArgumentList '/install', '/quiet', '/norestart' -Verb RunAs -Wait -PassThru
        Write-Host "Visual C++ runtime installer finished (code $($p.ExitCode))."
    } catch {
        Write-Host "Could not install the Visual C++ runtime automatically: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host 'Install it from https://aka.ms/vs/17/release/vc_redist.x64.exe, then start Foster.ai.' -ForegroundColor Yellow
    }
}

# ---------------------------------------------------------------- WebView2 runtime
Step 'Checking the Microsoft Edge WebView2 runtime (draws the Foster.ai window)'
$wv2 = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
$wv2Keys = @("HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$wv2",
             "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$wv2",
             "HKCU:\Software\Microsoft\EdgeUpdate\Clients\$wv2")
$haveWv2 = $wv2Keys | Where-Object { (Get-ItemProperty $_ -ErrorAction SilentlyContinue).pv -and (Get-ItemProperty $_).pv -ne '0.0.0.0' }
if ($haveWv2) {
    Write-Host 'Already installed.'
} else {
    Write-Host 'Not found. Downloading it from Microsoft...'
    try {
        $boot = Join-Path $TmpDir 'MicrosoftEdgeWebview2Setup.exe'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $boot -UseBasicParsing
        $p = Start-Process -FilePath $boot -ArgumentList '/silent', '/install' -Wait -PassThru
        Write-Host "WebView2 installer finished (code $($p.ExitCode))."
    } catch {
        Write-Host "Could not install WebView2 automatically: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host 'Install it from https://go.microsoft.com/fwlink/p/?LinkId=2124703 before opening Foster.ai.' -ForegroundColor Yellow
    }
}

# ---------------------------------------------------------------- Bundled Python
$reqHash = (Get-FileHash -Algorithm SHA256 -Path $Reqs).Hash + (Get-FileHash -Algorithm SHA256 -Path $BuildReqs).Hash
if ((Test-Path $Py) -and (Test-Path $Marker) -and ((Get-Content $Marker -Raw).Trim() -eq $reqHash)) {
    Step 'Checking the existing installation'
    if (Test-Imports) {
        Write-Host 'Everything is already installed and working.' -ForegroundColor Green
        Remove-Item -Recurse -Force $TmpDir -ErrorAction SilentlyContinue
        Stop-Transcript | Out-Null
        exit 0
    }
    Write-Host 'Some parts are missing; repairing.'
}

if (-not (Test-Path $Py)) {
    Step 'Unpacking Python 3.12'
    $zip = Join-Path $Payload 'python-embed.zip'
    if (-not (Test-Path $zip)) { Fail "The bundled Python archive is missing: $zip" }
    # Avoid loading a PowerShell 7 Archive module into Windows PowerShell 5.1.
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem -ErrorAction Stop
        $archive = [System.IO.Compression.ZipFile]::OpenRead($zip)
        try {
            foreach ($entry in $archive.Entries) {
                if (!$entry.Name) { continue }
                $target = [IO.Path]::GetFullPath((Join-Path $PyDir $entry.FullName))
                if (!$target.StartsWith("$PyDir\", [StringComparison]::OrdinalIgnoreCase)) {
                    throw 'Unexpected Python archive path'
                }
                [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)
            }
        } finally { $archive.Dispose() }
    } catch { Fail "Unable to unpack Python: $_" }
    # The embeddable build ignores site-packages until 'import site' is enabled.
    $pth = Get-ChildItem -Path $PyDir -Filter 'python3*._pth' | Select-Object -First 1
    if (-not $pth) { Fail 'The Python ._pth file was not found.' }
    (Get-Content $pth.FullName) -replace '^#\s*import site', 'import site' | Set-Content -Path $pth.FullName -Encoding ascii
}

if (-not (Test-Path (Join-Path $PyDir 'Lib\site-packages\pip'))) {
    Step 'Installing pip'
    & $Py (Join-Path $Payload 'get-pip.py') --no-warn-script-location
    if ($LASTEXITCODE -ne 0) { Fail 'pip could not be installed. Check your internet connection.' }
}

# ---------------------------------------------------------------- Packages
Step 'Downloading and installing TensorFlow, MediaPipe, OpenCV, Flask and pywebview (about 1 GB)'
$ok = $false
foreach ($attempt in 1..2) {
    & $Py -m pip install --no-cache-dir --no-warn-script-location -r $BuildReqs
    if ($LASTEXITCODE -eq 0) {
        & $Py -m pip install --no-cache-dir --no-warn-script-location --no-build-isolation -r $Reqs
    }
    if ($LASTEXITCODE -eq 0) { $ok = $true; break }
    Write-Host "Attempt $attempt failed; retrying..." -ForegroundColor Yellow
    Start-Sleep -Seconds 3
}
if (-not $ok) { Fail 'Installing the Python packages failed. Check your internet connection and run the installer again.' }

# ---------------------------------------------------------------- Verify
Step 'Checking that everything loads'
if (-not (Test-Imports)) {
    & $Py -c "import tensorflow"
    Fail 'The AI libraries are installed but do not load (see the error above).'
}
Set-Content -Path $Marker -Value $reqHash -Encoding ascii
Remove-Item -Recurse -Force $TmpDir -ErrorAction SilentlyContinue

Write-Host ""
Write-Host 'Foster.ai is installed and ready.' -ForegroundColor Green
Stop-Transcript | Out-Null
exit 0
