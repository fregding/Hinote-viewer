@echo off
rem 把 .hinote 文件或文件夹拖到本文件上即可转成矢量 PDF；双击则弹出文件选择与选项窗口。
setlocal
set "PYTHONPATH=%~dp0pdf;%PYTHONPATH%"
python -m hinote2pdf --ask %*
rem 拖放运行时保留窗口，方便查看结果
if not "%~1"=="" pause
