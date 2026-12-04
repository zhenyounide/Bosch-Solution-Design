@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail
python -m PyInstaller --noconfirm --onedir --windowed --name CWRU main.py
if errorlevel 1 goto fail
echo Build complete: dist\CWRU\CWRU.exe
pause
exit /b 0
:fail
echo Build failed.
pause
exit /b 1
