@echo off
chcp 65001 >nul
title 자막받기 업데이트6
cd /d "%USERPROFILE%"
if not exist "%USERPROFILE%\yt-sub" mkdir "%USERPROFILE%\yt-sub"
echo 자막받기 새 버전 받는 중...
curl.exe -sSL -o "%USERPROFILE%\yt-sub\watch_new.ps1" https://raw.githubusercontent.com/virusin79-lgtm/kimyouna/502e1c1ff1102716c0b69ef5a42cf9bee7c84ea9/tools/subtitle/watch.ps1
findstr /c:"full9mb" "%USERPROFILE%\yt-sub\watch_new.ps1" >nul
if errorlevel 1 goto fail
copy /y "%USERPROFILE%\yt-sub\watch_new.ps1" "%USERPROFILE%\yt-sub\watch.ps1" >nul
findstr /c:"full9mb" "%USERPROFILE%\yt-sub\watch.ps1" >nul
if errorlevel 1 goto fail
echo 멈춘 작업 정리 후 다시 시작...
taskkill /f /im yt-dlp.exe >nul 2>&1
taskkill /f /im ffmpeg.exe >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'watch\.ps1' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
if exist "%USERPROFILE%\yt-sub\done2.txt" (findstr /v /b /c:"full" "%USERPROFILE%\yt-sub\done2.txt" > "%USERPROFILE%\yt-sub\done2_new.txt" & move /y "%USERPROFILE%\yt-sub\done2_new.txt" "%USERPROFILE%\yt-sub\done2.txt" >nul)
schtasks /run /tn ytsub-watcher >nul 2>&1
echo.
echo 버전: 새 버전(full)
echo ==== NEW VERSION OK  (성공! 창을 닫아도 돼요) ====
pause
exit /b
:fail
echo.
echo ==== 실패: 이 창을 찍어서 보내 주세요 ====
pause
