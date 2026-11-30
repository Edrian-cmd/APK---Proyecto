@echo off
rem Qué sabe tu APK: doble clic para preparar (la primera vez) y abrir la aplicación.
rem Opciones: Iniciar.bat -Red   (para abrirla también desde otros equipos de la misma red)
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\iniciar.ps1" %*
if errorlevel 1 pause
