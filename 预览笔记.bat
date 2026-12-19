@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 goto trypy
python "%~dp0serve.py" %*
goto done
:trypy
where py >nul 2>nul
if errorlevel 1 goto nopy
py -3 "%~dp0serve.py" %*
goto done
:nopy
echo 未找到 Python 3，请先安装后重试；也可以直接打开 index.html 再把 .hinote 拖进页面。
pause
:done
