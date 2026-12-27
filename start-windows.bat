@echo off
cd /d "%~dp0"
python -c "import PySide6" 2>nul || python -m pip install -r requirements.txt
python -m k95 %*
if errorlevel 1 pause
