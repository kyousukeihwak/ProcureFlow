@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
 echo Missing virtual environment. See docs\DEPLOY.md
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -B launch.py %*
if errorlevel 1 (
 pause
 exit /b 1
)

