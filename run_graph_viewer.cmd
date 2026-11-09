@echo off
cd /d "%~dp0"
python "graph_viewer\main.py" %*
if errorlevel 1 pause
