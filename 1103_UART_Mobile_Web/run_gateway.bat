@echo off
rem Start the gateway with the arguments you pass, for example:
rem   run_gateway.bat --list-ports
rem   run_gateway.bat --serial COM7
rem   run_gateway.bat --simulate
setlocal
cd /d "%~dp0host"
python gateway.py %*
if errorlevel 1 (
  echo.
  echo Gateway exited with an error. Press any key to close.
  pause >nul
)
endlocal
