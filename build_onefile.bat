@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo Tek dosya EXE derleniyor (daha yavas acilir)...
echo.

py -m pip install -r requirements.txt pyinstaller -q
py -m PyInstaller main.py ^
  --onefile ^
  --windowed ^
  --name SoundBooster ^
  --collect-data customtkinter ^
  --hidden-import pycaw.pycaw ^
  --hidden-import pycaw.callbacks ^
  --hidden-import comtypes.client ^
  --hidden-import pyaudiowpatch ^
  --hidden-import audio_controller ^
  --hidden-import app ^
  --hidden-import enhancements ^
  --hidden-import loopback_boost ^
  --exclude-module comtypes.test ^
  --noconfirm --clean

if errorlevel 1 (
    echo Derleme basarisiz.
    pause
    exit /b 1
)

echo.
echo Tamamlandi: dist\SoundBooster.exe
pause
