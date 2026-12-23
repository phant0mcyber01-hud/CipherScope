@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0backend"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m cipherscope desktop
) else (
    python -m cipherscope desktop
)
