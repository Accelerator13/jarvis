@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ===============================================================
echo   JARVIS NO CELULAR, FORA DE CASA - via Tailscale
echo ===============================================================
echo  O Tailscale cria uma rede privada e criptografada so entre os
echo  SEUS aparelhos. O Jarvis continua fechado para a internet.
echo.
set "TS=tailscale"
where tailscale >nul 2>nul || set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
if not exist "%TS%" if "%TS%" NEQ "tailscale" (
    echo Instalando o Tailscale...
    winget install -e --id Tailscale.Tailscale --accept-package-agreements --accept-source-agreements
    set "TS=%ProgramFiles%\Tailscale\tailscale.exe"
)
echo.
echo 1/2  Entrando na sua conta do Tailscale - pode abrir o navegador...
"%TS%" up
echo.
echo 2/2  Ligando o endereco HTTPS do Jarvis...
"%TS%" serve --bg 8765
echo.
echo Se apareceu um link pedindo para habilitar o "Serve" ou o HTTPS,
echo abra o link, confirme e rode este arquivo de novo.
echo.
"%TS%" serve status
echo.
echo ===============================================================
echo  No celular:
echo   1. Instale o app Tailscale e entre com a MESMA conta.
echo   2. Abra o Jarvis no PC, clique no botao do celular no topo
echo      e escolha "Em qualquer lugar". Escaneie o QR code.
echo   3. Instale na tela inicial e toque no sininho para os avisos.
echo ===============================================================
pause
