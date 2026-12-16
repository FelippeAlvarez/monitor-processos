@echo off
chcp 65001 >nul
title Monitor de Processos - remover inicio automatico
schtasks /Delete /TN "Monitor de Processos" /F
echo.
pause
