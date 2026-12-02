@echo off
rem Software simulation: no board needed, every value is labelled as simulated.
setlocal
cd /d "%~dp0host"
python gateway.py --simulate
if errorlevel 1 pause >nul
endlocal
