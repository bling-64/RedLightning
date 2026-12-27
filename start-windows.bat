@echo off
cd /d "%~dp0"
python -m k95 %*
if errorlevel 1 pause
