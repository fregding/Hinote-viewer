@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0serve.py" %*
  exit /b
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%~dp0serve.py" %*
  exit /b
)
echo 未找到 Python：可以直接打开 index.html，再把 .hinote 文件拖进页面。
pause
