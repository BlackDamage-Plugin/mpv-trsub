@echo off
chcp 65001 >nul
echo ============================================================
echo   mpv.net Tam Paket Kurulumu (trsub + uosc + eklentiler)
echo ============================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1"
if errorlevel 1 goto :failed
echo.
pause
exit /b 0

:failed
echo.
echo Kurulum basarisiz oldu. Yukaridaki hata mesajini kontrol edin.
pause
exit /b 1
