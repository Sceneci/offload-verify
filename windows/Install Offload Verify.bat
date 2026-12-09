@echo off
title Offload Verify - Install
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\install.ps1"
if errorlevel 1 (echo. & echo Installation failed. & pause & exit /b 1)
timeout /t 4 >nul
