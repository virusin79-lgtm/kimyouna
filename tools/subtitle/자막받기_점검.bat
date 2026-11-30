@echo off
chcp 65001 >nul
title 자막받기 점검
cd /d "%USERPROFILE%\yt-sub"
echo [1/3] 멈춘 작업 정리
taskkill /f /im yt-dlp.exe >nul 2>&1
taskkill /f /im ffmpeg.exe >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='powershell.exe'\" | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'watch\.ps1' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo.
echo [2/3] 상태
findstr /c:"full9mb" watch.ps1 >nul && echo 버전: 새 버전(full) || echo 버전: 옛 버전
powershell -NoProfile -Command "$i = Get-ScheduledTaskInfo -TaskName ytsub-watcher; $t = Get-ScheduledTask -TaskName ytsub-watcher; 'task: ' + $t.State + ' / last ' + $i.LastRunTime + ' / result ' + $i.LastTaskResult + ' / next ' + $i.NextRunTime"
if exist error.txt (echo --- error.txt 마지막 5줄 --- & powershell -NoProfile -Command "Get-Content error.txt -Tail 5")
echo.
echo [3/3] 지금 바로 실행 (이 창은 작업이 끝날 때까지 열려 있어요. 1분 뒤 화면을 찍어 보내 주세요)
powershell -NoProfile -ExecutionPolicy Bypass -File "%USERPROFILE%\yt-sub\watch.ps1"
echo.
echo ==== 끝 ====
pause
