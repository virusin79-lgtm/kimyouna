@echo off
chcp 65001 >nul
if "%~1"=="" (
  echo 휴대폰으로 녹음한 파일을 이 파일 위로 끌어다 놓으세요.
  pause
  exit /b 1
)
set "PATH=%USERPROFILE%\yt-sub;%PATH%"
python "%~dp0my_voice.py" "%~1"
pause