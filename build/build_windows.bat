@echo off
setlocal
cd /d "%~dp0.."

if not exist assets\ffmpeg.exe (
    echo Fetching FFmpeg...
    powershell -NoProfile -ExecutionPolicy Bypass -File build\fetch_ffmpeg.ps1
    if errorlevel 1 exit /b 1
)

if not exist .venv\Scripts\python.exe (
    echo Python venv not found at .venv\Scripts\python.exe
    echo Create the venv and install requirements.txt first.
    exit /b 1
)

.venv\Scripts\python.exe -m PyInstaller ^
  --noconfirm --clean ^
  --onefile --windowed ^
  --name myytai ^
  --icon "%CD%\assets\icon.ico" ^
  --collect-all yt_dlp ^
  --add-binary "%CD%\assets\ffmpeg.exe;assets" ^
  --add-data "%CD%\assets\icon.ico;assets" ^
  --add-data "%CD%\assets\icon_preview.png;assets" ^
  --add-data "%CD%\assets\icon_128.png;assets" ^
  --distpath dist ^
  --workpath build\pyinstaller ^
  --specpath build\pyinstaller ^
  app.py

if errorlevel 1 exit /b 1
echo Built: %CD%\dist\myytai.exe
