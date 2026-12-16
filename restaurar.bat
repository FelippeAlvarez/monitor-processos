@echo off
chcp 65001 >nul
title Monitor de Processos - restaurar arquivo de migracao
cd /d "%~dp0"
echo ATENCAO: feche o Monitor antes. Isto troca o banco de dados e as configuracoes DESTE computador
echo pelos do arquivo de migracao. O que existe agora e guardado numa pasta "antes-da-restauracao-...".
echo.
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

set /p ARQ=Arraste o arquivo .zip de migracao para esta janela (ou digite o caminho) e tecle Enter: 
%PY% restaurar.py %ARQ%
echo.
pause
