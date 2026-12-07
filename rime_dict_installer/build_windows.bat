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
  --add-data "resources\species_latin.dict.yaml;resources" ^
  --add-data "resources\build\species_latin.table.bin;resources\build" ^
  --add-data "resources\build\species_latin.prism.bin;resources\build" ^
  --add-data "resources\build\species_latin.reverse.bin;resources\build" ^
  --add-data "rime_installers\weasel-0.17.4.0-installer.exe;rime_installers" ^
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
