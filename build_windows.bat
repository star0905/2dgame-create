@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv-build\Scripts\python.exe" (
    py -3.12 -m venv .venv-build
    if errorlevel 1 goto :failed
)
".venv-build\Scripts\python.exe" -m pip install -r requirements-build.txt
if errorlevel 1 goto :failed
".venv-build\Scripts\python.exe" tools\build_distribution.py
if errorlevel 1 goto :failed
echo.
echo Build complete: dist\CrimeGame-Windows-x64.zip
echo Send the ZIP file to players. Extract the whole ZIP before launching.
pause
exit /b 0
:failed
echo.
echo Build failed. Check the error above. Python 3.12 64-bit is required.
pause
exit /b 1
