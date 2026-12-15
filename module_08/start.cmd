@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" app.py
) else if exist "%USERPROFILE%\.codex\course-env-1214\Scripts\python.exe" (
  "%USERPROFILE%\.codex\course-env-1214\Scripts\python.exe" app.py
) else (
  python app.py
)
if errorlevel 1 pause
