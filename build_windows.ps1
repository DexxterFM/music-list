$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (python -c "import PyInstaller" 2>$null)) {
    python -m pip install pyinstaller
}

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onedir `
  --noconsole `
  --name MusicList `
  --add-data "static;static" `
  --add-data "app;app" `
  --add-data "data;data" `
  --add-data "tools;tools" `
  --collect-all yt_dlp `
  --collect-all uvicorn `
  --collect-all fastapi `
  --collect-all pydantic `
  --collect-all webview `
  --hidden-import uvicorn `
  --hidden-import app.main `
  --hidden-import webview `
  --hidden-import clr_loader `
  --hidden-import pythonnet `
  desktop.py

Write-Host "Programa criado em: $PSScriptRoot\dist\MusicList\MusicList.exe" -ForegroundColor Green
