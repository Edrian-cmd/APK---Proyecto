@echo off
rem Qué sabe tu APK, modo exposición: arranca sin preguntas y abre la app en una ventana propia.
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar.ps1" -Exposicion %*
if errorlevel 1 pause
