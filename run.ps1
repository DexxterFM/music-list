# Music List — sobe o servidor local
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".\tools\ffmpeg\ffmpeg.exe")) {
    Write-Host "ffmpeg nao encontrado, baixando..." -ForegroundColor Yellow
    $zip = "$env:TEMP\ffmpeg.zip"
    curl.exe -L -o $zip "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    Expand-Archive -Path $zip -DestinationPath ".\tools" -Force
    Remove-Item $zip -Force
    $bin = (Get-ChildItem ".\tools" -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1).DirectoryName
    New-Item -ItemType Directory -Force -Path ".\tools\ffmpeg" | Out-Null
    Copy-Item "$bin\ffmpeg.exe", "$bin\ffprobe.exe" -Destination ".\tools\ffmpeg\" -Force
}

Write-Host "Music List rodando em http://127.0.0.1:8890" -ForegroundColor Green
python -m uvicorn app.main:app --host 127.0.0.1 --port 8890
