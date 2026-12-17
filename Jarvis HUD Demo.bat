@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python -c "import sounddevice, faster_whisper, openwakeword, edge_tts, webview, PIL, ddgs, trafilatura, pystray, keyboard, ytmusicapi, qrcode" 2>nul || (
  echo Instalando o que falta, so na primeira vez. Pode demorar alguns minutos...
  pip install -r requirements.txt
)
python jarvis_hud.py --demo
if errorlevel 1 pause
