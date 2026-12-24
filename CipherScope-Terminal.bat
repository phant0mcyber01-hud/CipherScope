@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\cipherscope-tui.exe" (
    "%~dp0.venv\Scripts\cipherscope-tui.exe"
) else if exist "%~dp0.venv\Scripts\python.exe" (
    set "PYTHONPATH=%~dp0backend"
    "%~dp0.venv\Scripts\python.exe" -m cipherscope tui
) else (
    set "PYTHONPATH=%~dp0backend"
    python -m cipherscope tui
)
