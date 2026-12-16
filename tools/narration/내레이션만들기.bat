@echo off
chcp 65001 >nul
if "%~1"=="" (
  echo 대본 .txt 파일을 이 파일 위로 끌어다 놓으세요.
  pause
  exit /b 1
)
if "%ELEVENLABS_API_KEY%"=="" (
  echo ELEVENLABS_API_KEY 환경 변수가 없습니다. README 를 보세요.
  pause
  exit /b 1
)
set "PATH=%USERPROFILE%\yt-sub;%PATH%"
python "%~dp0eleven_tts.py" "%~1" -o "%~dpn1.mp3"
pause
