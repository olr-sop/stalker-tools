@echo off
cd /d "%~dp0"
python "trade_editor\main.py" %*
if errorlevel 1 pause
