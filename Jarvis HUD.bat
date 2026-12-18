@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python -c "import sounddevice, faster_whisper, openwakeword, edge_tts, webview, PIL, ddgs, trafilatura, pystray, keyboard, ytmusicapi, qrcode, googleapiclient, google_auth_oauthlib, tinytuya, docx, cv2, mediapipe, pywebpush, sherpa_onnx" 2>nul || (
  echo Instalando o que falta, so na primeira vez. Pode demorar alguns minutos...
  pip install -r requirements.txt
)
ollama list 2>nul | findstr /i "qwen3-vl:4b" >nul || (
  echo Baixando o modelo de visao do Jarvis - 3,3 GB, so na primeira vez...
  ollama pull qwen3-vl:4b
)
python jarvis_hud.py %*
if errorlevel 1 pause
