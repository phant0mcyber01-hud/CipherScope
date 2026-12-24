@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\cipherscope-desktop.exe" (
    start "" "%~dp0.venv\Scripts\cipherscope-desktop.exe"
) else if exist "%~dp0.venv\Scripts\pythonw.exe" (
    set "PYTHONPATH=%~dp0backend"
    start "" "%~dp0.venv\Scripts\pythonw.exe" -m cipherscope desktop
) else (
    set "PYTHONPATH=%~dp0backend"
    python -m cipherscope desktop
)
