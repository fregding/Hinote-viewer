@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 goto trypy
python "%~dp0serve.py" %*
goto end
:trypy
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 "%~dp0serve.py" %*
goto end
:nopy
echo Python 3 not found. Install Python 3, or open index.html and drag the .hinote into the page.
pause
:end
