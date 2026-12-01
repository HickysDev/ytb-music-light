# Gera o executável (pasta dist\YouTube Music Light) e o zip para distribuição.
# Uso: .\build_exe.ps1   (precisa do .venv com as dependências e do pyinstaller)
$ErrorActionPreference = "Stop"
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install pyinstaller | Out-Null
& $py -m PyInstaller --noconfirm --clean --windowed --name "YouTube Music Light" `
    --icon assets\app.ico --add-data "assets;assets" `
    --collect-all yt_dlp_ejs --collect-data ytmusicapi --collect-submodules winrt --collect-submodules yt_dlp `
    --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtWebEngineQuick --exclude-module tkinter `
    ytmusic_leve_exe.py
$zip = "dist\YouTube-Music-Light-win64.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "dist\YouTube Music Light" -DestinationPath $zip
Write-Host "Pronto: dist\YouTube Music Light\YouTube Music Light.exe e $zip"
