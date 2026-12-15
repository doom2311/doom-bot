@echo off
cd /d "%~dp0"
echo kill switch > KILL
python live_runner.py --kill
pause
