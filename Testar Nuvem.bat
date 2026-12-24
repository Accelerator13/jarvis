@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
echo Testando a IA na nuvem (Gemini e Groq) com as chaves do .env...
echo.
python -m ferramentas.nuvem
echo.
pause
