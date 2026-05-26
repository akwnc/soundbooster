@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo Sound Booster - EXE derleniyor...
echo.

py -m pip install -r requirements.txt pyinstaller --quiet
if errorlevel 1 (
    echo Bagimlilik kurulumu basarisiz.
    pause
    exit /b 1
)

py -m PyInstaller soundbooster.spec --noconfirm --clean
if errorlevel 1 (
    echo Derleme basarisiz.
    pause
    exit /b 1
)

echo.
echo Tamamlandi: dist\SoundBooster\SoundBooster.exe
echo (Tum klasoru dist\SoundBooster kopyalayin)
echo.
pause
