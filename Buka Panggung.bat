@echo off
chcp 65001 >nul
title Panggung Dalang (jangan ditutup selama dipakai)
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Belum dipasang. Jalankan Pasang.bat dulu.
  pause
  exit /b 1
)
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WinGet\Links;%USERPROFILE%\.local\bin"
echo Panggung terbuka di peramban. Jangan tutup jendela ini: unggahan terjadwal hanya terkirim selama ia menyala.
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 pause
