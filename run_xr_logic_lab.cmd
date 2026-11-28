@echo off
setlocal
cd /d "%~dp0"
set "GD=%~1"
if "%GD%"=="" (
  python -m xr_logic_lab serve --port 8765
) else (
  python -m xr_logic_lab --gamedata "%GD%" serve --port 8765
)
endlocal
