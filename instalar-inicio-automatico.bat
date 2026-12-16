@echo off
chcp 65001 >nul
title Monitor de Processos - iniciar sozinho com o Windows
cd /d "%~dp0"
echo Este arquivo faz o Monitor (modo servidor) abrir sozinho 30 segundos depois que VOCE entrar no Windows neste usuario.
echo.
schtasks /Create /TN "Monitor de Processos" /TR "\"%~dp0iniciar-servidor.bat\"" /SC ONLOGON /DELAY 0000:30 /RL LIMITED /F
if errorlevel 1 (
  echo.
  echo NAO FOI POSSIVEL criar a tarefa. Tente clicar com o botao direito neste arquivo e escolher "Executar como administrador".
) else (
  echo.
  echo Pronto. Para o servidor voltar sozinho depois de reiniciar o computador, o Windows precisa entrar neste usuario sozinho
  echo ^(veja o Manual, secao 46, sobre a entrada automatica e sobre desligar a suspensao^).
)
echo.
pause
