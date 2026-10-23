@echo off
setlocal
cd /d "%~dp0"
python "%~dp0app.py" %*
pause
