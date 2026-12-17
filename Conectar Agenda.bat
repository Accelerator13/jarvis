@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python -c "import googleapiclient, google_auth_oauthlib" 2>nul || pip install -r requirements.txt
python conectar_agenda.py
pause
