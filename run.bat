@echo off
setlocal
cd /d "%~dp0"

where pythonw >nul 2>&1
if not errorlevel 1 (
    start "" pythonw "%~dp0app.py"
    exit /b 0
)

where python >nul 2>&1
if not errorlevel 1 (
    start "" python "%~dp0app.py"
    exit /b 0
)

echo No se encontro Python. Instala Python 3.10 o superior y vuelve a intentarlo.
pause
exit /b 1
