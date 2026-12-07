@echo off
chcp 65001 >nul
echo ============================================================
echo   mpv.net Tam Paket Kurulumu (trsub + uosc + eklentiler)
echo ============================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install-windows.ps1"
echo.
pause
