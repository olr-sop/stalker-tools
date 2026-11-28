@echo off
setlocal
cd /d "%~dp0"
set "GD=%~1"
if "%GD%"=="" set "GD=Q:\OLRDev\OLR\gamedata"
if not exist "%GD%\config\system.ltx" (
  echo Usage: check_xr_logic_lab.cmd ^<path to gamedata^>
  exit /b 2
)
python -m compileall -q xr_logic_lab
if errorlevel 1 exit /b 1
python -m unittest discover -s xr_logic_lab\tests -v
if errorlevel 1 exit /b 1
python -m xr_logic_lab --gamedata "%GD%" summary
echo.
echo === GULAG ===
python -m xr_logic_lab --gamedata "%GD%" gulag --limit 10
endlocal
