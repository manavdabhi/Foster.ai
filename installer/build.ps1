# Builds installer\Output\FosterAI-Setup.exe.
# Needs Inno Setup 6 (https://jrsoftware.org/isinfo.php). Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File installer\build.ps1
$ErrorActionPreference = 'Stop'
$Here  = Split-Path -Parent $MyInvocation.MyCommand.Path
$Cache = Join-Path $Here 'cache'
New-Item -ItemType Directory -Force -Path $Cache | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# Official Python 3.12 embeddable build (TensorFlow does not support newer Python)
$PyVersion = '3.12.10'
$PyZip     = Join-Path $Cache 'python-embed.zip'
# SHA-256 of python-3.12.10-embed-amd64.zip from python.org, recorded when this script was written
$PySha256  = '4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3'
if (-not (Test-Path $PyZip)) {
    Write-Host "Downloading Python $PyVersion (embeddable)..."
    Invoke-WebRequest "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-embed-amd64.zip" -OutFile $PyZip -UseBasicParsing
}
if ((Get-FileHash $PyZip -Algorithm SHA256).Hash -ne $PySha256) {
    Remove-Item $PyZip
    throw 'The downloaded Python archive does not match the expected checksum. Run the build again.'
}
$GetPip = Join-Path $Cache 'get-pip.py'
if (-not (Test-Path $GetPip)) {
    Write-Host 'Downloading get-pip.py...'
    Invoke-WebRequest 'https://bootstrap.pypa.io/get-pip.py' -OutFile $GetPip -UseBasicParsing
}

$Iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) { throw 'Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php' }

& $Iscc (Join-Path $Here 'FosterAI.iss')
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed with code $LASTEXITCODE" }
Get-Item (Join-Path $Here 'Output\FosterAI-Setup.exe') | Select-Object FullName, @{n = 'SizeMB'; e = { [math]::Round($_.Length / 1MB, 1) } }
