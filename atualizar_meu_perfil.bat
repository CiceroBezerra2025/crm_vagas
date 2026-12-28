@echo off
cd /d "%~dp0"
call venv\Scripts\activate.bat
python profile_loader.py
pause
