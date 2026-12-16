@echo off
chcp 65001 >nul
title Monitor de Processos (SERVIDOR) - nao feche esta janela
cd /d "%~dp0"
set MONITOR_REDE=1
set MONITOR_NAO_ABRIR=1
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo Python 3.9 ou mais novo nao foi encontrado neste computador.
  echo Instale em https://www.python.org/downloads/ marcando "Add python.exe to PATH" e execute este arquivo de novo.
  pause
  exit /b 1
)

:laco
%PY% app.py
echo.
echo O Monitor parou em %date% %time%. Ele sera reiniciado em 15 segundos.
echo Para encerrar de vez, feche esta janela agora.
timeout /t 15 >nul
goto laco
