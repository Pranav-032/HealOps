@echo off
cd /d "%~dp0"
if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" "%~dp0stop_all.py"
) else (
    python "%~dp0stop_all.py"
)
