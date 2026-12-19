@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0pdf;%PYTHONPATH%"
set "PY="

rem Pick a Python that already has pypdf (the only hard dependency).
call :probe python
if not defined PY call :probe py -3
if not defined PY goto install
goto run

:probe
%1 %2 -c "import pypdf" >nul 2>nul
if errorlevel 1 goto :eof
set "PY=%1 %2"
goto :eof

:install
echo The converter needs pypdf. Installing: pip install -r pdf\requirements.txt
where python >nul 2>nul
if errorlevel 1 goto trypy_install
python -m pip install -r "%~dp0pdf\requirements.txt"
goto recheck
:trypy_install
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 -m pip install -r "%~dp0pdf\requirements.txt"
:recheck
call :probe python
if not defined PY call :probe py -3
if not defined PY goto failed

:run
if "%~1"=="" goto pick
%PY% -m hinote2pdf %*
goto hold
:pick
%PY% -m hinote2pdf --ask
goto hold

:nopy
echo Python 3 not found. Install Python 3 from python.org, then run this again.
goto hold
:failed
echo Could not install pypdf. Run manually:
echo   python -m pip install -r pdf\requirements.txt
:hold
echo.
pause
