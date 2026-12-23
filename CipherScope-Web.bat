@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0backend"
start "" "http://127.0.0.1:8000"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" -m cipherscope serve --host 127.0.0.1 --port 8000
) else (
    python -m cipherscope serve --host 127.0.0.1 --port 8000
)
