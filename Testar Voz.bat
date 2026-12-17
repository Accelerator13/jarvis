@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
echo Testando a voz do Jarvis (primeiro sem efeito, depois com efeito)...
python jarvis_voz.py --testar-voz %1
echo.
echo Para ver outras vozes: python jarvis_voz.py --vozes
pause
