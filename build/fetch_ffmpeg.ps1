$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Dest = Join-Path $Root "assets"
$Url = $env:FFMPEG_URL
if (-not $Url) {
    $Url = "https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-win64-gpl.zip"
}

New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$Tmp = Join-Path $env:TEMP ("ffmpeg-" + [guid]::NewGuid())
New-Item -ItemType Directory -Force -Path $Tmp | Out-Null

try {
    $Zip = Join-Path $Tmp "ffmpeg.zip"
    Write-Host "Downloading FFmpeg from: $Url"
    Invoke-WebRequest -Uri $Url -OutFile $Zip

    Expand-Archive -Path $Zip -DestinationPath $Tmp -Force
    $Bin = Get-ChildItem -Path $Tmp -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
    if (-not $Bin) {
        throw "Could not find ffmpeg.exe in archive"
    }

    $Target = Join-Path $Dest "ffmpeg.exe"
    Copy-Item $Bin.FullName $Target -Force
    Write-Host "Installed: $Target"
    & $Target -version | Select-Object -First 1
}
finally {
    Remove-Item -Recurse -Force $Tmp
}
