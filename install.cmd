@echo off
setlocal
cd /d "%~dp0"
if not defined TUNNEL_PYTHON set "TUNNEL_PYTHON=G:\Simulation\Apps\Miniconda3\python.exe"
if not exist "%TUNNEL_PYTHON%" set "TUNNEL_PYTHON=python.exe"
"%TUNNEL_PYTHON%" -I install.py %*
if errorlevel 1 goto failed
echo Installation completed.
if "%~1"=="" pause
exit /b 0
:failed
echo Installation failed. See error above.
if "%~1"=="" pause
exit /b 1
