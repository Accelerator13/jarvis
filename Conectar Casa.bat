@echo off
chcp 65001 >nul
cd /d "%~dp0"
call .venv\Scripts\activate
python -c "import tinytuya" 2>nul || pip install tinytuya
echo.
echo ===============================================================
echo   CONECTAR A CASA - Tuya / Smart Life
echo ===============================================================
echo  Antes, tenha em maos - passo a passo no docs\GUIA.md:
echo    1. Access ID e Access Secret do projeto em iot.tuya.com
echo    2. O ID de qualquer aparelho seu - aparece no site da Tuya
echo    3. A regiao: para o Brasil use "us"
echo.
echo  O assistente vai perguntar essas coisas. No final, responda
echo  "Y" para buscar os aparelhos e "Y" para procurar na rede.
echo ===============================================================
echo.
pause
python -m tinytuya wizard
echo.
if exist devices.json (
    echo Pronto! Agora feche e abra o Jarvis e diga: "Jarvis, apaga a luz".
) else (
    echo Nao gerou o devices.json. Confira o passo a passo no docs\GUIA.md.
)
pause
