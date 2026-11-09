@echo off
cd /d "%~dp0"
python "death_manager_lab\main.py" %*
if errorlevel 1 pause
