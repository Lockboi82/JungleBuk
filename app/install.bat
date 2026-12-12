@echo off
echo JungleBuk installer
echo --------------------
where python >nul 2>nul
if %errorlevel% neq 0 (
  echo Python is required. Install it from python.org and run this again.
  pause
  exit /b 1
)
echo Installing dependencies...
python -m pip install -q -r requirements.txt
echo.
echo Setup complete.
echo Run the app with:
echo   python app.py
echo.
echo Then open http://localhost:5000
pause
