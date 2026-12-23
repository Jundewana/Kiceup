@echo off
chcp 65001 >nul
title Pasang Panggung Dalang
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0pasang.ps1" %*
set KODE=%ERRORLEVEL%
if "%JEDA%"=="gagal" if %KODE%==0 exit /b 0
echo.
if not defined TANPA_JEDA pause
exit /b %KODE%
