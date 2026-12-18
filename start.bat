@echo off
cd /d "%~dp0"

echo Starting Foster.ai Flask API...
start "Foster.ai API" cmd /k "python code\api\api.py"

timeout /t 3 /nobreak > nul

echo Starting Foster.ai Streamlit UI...
start "Foster.ai UI" cmd /k "streamlit run code\app\app.py"

echo Both services are starting!
pause
