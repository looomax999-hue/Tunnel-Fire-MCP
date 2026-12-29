@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -u check.py --full || exit /b 1
for %%T in (verify verify_v2 verify_v3 verify_v4) do (
 ".venv\Scripts\python.exe" -u %%T.py || exit /b 1
)
echo ALL TESTS PASSED
