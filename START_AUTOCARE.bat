@echo off
cd /d "%~dp0"
echo =====================================
echo       AUTOCARE - STARTING SERVER
echo =====================================
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo Could not install requirements. Check Python installation and internet.
  pause
  exit /b 1
)
start "AutoCare Browser" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:5050"
py app.py
pause
