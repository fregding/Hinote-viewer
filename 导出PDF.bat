@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONPATH=%~dp0pdf;%PYTHONPATH%"
where python >nul 2>nul
if errorlevel 1 goto trypy
python -m hinote2pdf --ask %*
goto done
:trypy
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 -m hinote2pdf --ask %*
goto done
:nopy
echo 未找到 Python 3，请先安装后重试。
pause
:done
if not "%~1"=="" pause
