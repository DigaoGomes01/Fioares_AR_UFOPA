@echo off
chcp 65001 >nul
title Monitor 24h FioAres Brasil - Qualidade do Ar
powershell -ExecutionPolicy Bypass -File "%~dp0sincronizador_24h_fioares.ps1"
pause
