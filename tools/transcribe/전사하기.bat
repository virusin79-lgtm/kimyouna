@echo off
chcp 65001 >nul
title 자막 전사 (WhisperX)
set "IN=%~1"
if "%IN%"=="" set /p IN=영상 파일을 이 창에 끌어다 놓거나 유튜브 링크를 붙여넣고 Enter: 
set IN=%IN:"=%
if "%IN%"=="" goto :eof
python "%~dp0transcribe.py" "%IN%" --max-chars 18
echo.
pause
