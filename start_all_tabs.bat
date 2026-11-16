@echo off
cd /d "%~dp0"
if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" "%~dp0start_all_tabs.py"
) else (
    python "%~dp0start_all_tabs.py"
)
