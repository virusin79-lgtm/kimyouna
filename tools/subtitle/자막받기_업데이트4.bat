@echo off
chcp 65001 >nul
title 자막받기 업데이트4
cd /d "%USERPROFILE%"
if not exist "%USERPROFILE%\yt-sub" mkdir "%USERPROFILE%\yt-sub"
echo 자막받기 새 버전 받는 중...
curl.exe -sSL -o "%USERPROFILE%\yt-sub\watch_new.ps1" https://raw.githubusercontent.com/virusin79-lgtm/kimyouna/6cb9b5b78cf07ef7ef40b6a453e4a6bafdfede79/tools/subtitle/watch.ps1
findstr /c:"hd1080" "%USERPROFILE%\yt-sub\watch_new.ps1" >nul
if errorlevel 1 goto fail
copy /y "%USERPROFILE%\yt-sub\watch_new.ps1" "%USERPROFILE%\yt-sub\watch.ps1" >nul
findstr /c:"hd1080" "%USERPROFILE%\yt-sub\watch.ps1" >nul
if errorlevel 1 goto fail
echo.
echo ==== NEW VERSION OK  (성공! 창을 닫아도 돼요) ====
pause
exit /b
:fail
echo.
echo ==== 실패: 이 창을 찍어서 보내 주세요 ====
pause
