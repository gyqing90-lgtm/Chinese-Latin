@echo off
chcp 65001 >nul
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python not found. Install Python 3 from https://www.python.org/ first.
    pause
    exit /b 1
)

echo Installing PyInstaller...
python -m pip install --upgrade pyinstaller
if errorlevel 1 (
    echo Failed to install PyInstaller.
    pause
    exit /b 1
)

echo Building Windows installer exe...
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "RimeSpeciesDictInstaller" ^
  --add-data "resources\rime\species.dict.yaml;resources\rime" ^
  --add-data "resources\rime\species.schema.yaml;resources\rime" ^
  --add-data "resources\rime\rime.lua;resources\rime" ^
  --add-data "resources\rime\luna_pinyin.dict.yaml;resources\rime" ^
  --add-data "resources\rime\essay.txt;resources\rime" ^
  --add-data "resources\rime\default.custom.yaml;resources\rime" ^
  --add-data "rime_installers\weasel-0.17.4.0-installer.exe;rime_installers" ^
  --add-data "manifest.json;." ^
  installer.py
if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo.
echo Done. EXE location:
echo   %~dp0dist\RimeSpeciesDictInstaller.exe
echo.
pause
