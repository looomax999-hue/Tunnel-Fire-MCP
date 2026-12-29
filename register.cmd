@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -I register.py --apply
if errorlevel 1 (echo Registration failed. & pause & exit /b 1)
echo Registration complete. Restart the client.
pause
