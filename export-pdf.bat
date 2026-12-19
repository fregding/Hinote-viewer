@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0pdf;%PYTHONPATH%"
rem Drag a .hinote (or a folder) onto this file to convert it.
rem Double-click without an argument to pick files and choose options.
if not "%~1"=="" goto convert
where python >nul 2>nul
if errorlevel 1 goto trypy
python -m hinote2pdf --ask
goto hold
:trypy
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 -m hinote2pdf --ask
goto hold
:convert
where python >nul 2>nul
if errorlevel 1 goto trypy_conv
python -m hinote2pdf %*
goto hold
:trypy_conv
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 -m hinote2pdf %*
goto hold
:nopy
echo Python 3 not found. Install Python 3, then run: pip install -r pdf\requirements.txt
:hold
echo.
pause
