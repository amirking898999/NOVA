@echo off
setlocal
cd /d "%~dp0"
echo === NOVA setup ===

where py >nul 2>nul
if %errorlevel%==0 (set "PY=py -3") else (set "PY=python")
%PY% --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer was not found. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  %PY% -m venv .venv || goto :fail
)
call ".venv\Scripts\activate.bat" || goto :fail

python -m pip install --upgrade pip >nul
echo Installing dependencies...
pip install -r requirements-dev.txt || goto :fail

if not exist ".env" (
  echo Creating .env with a new random SECRET_KEY...
  copy ".env.example" ".env" >nul
  python scripts\make_env.py || goto :fail
)

set "FLASK_APP=wsgi.py"
echo Creating the database...
flask db upgrade || goto :fail

echo.
echo Setup complete. Next steps:
echo   1. create-admin.bat   (creates your admin login)
echo   2. seed-demo.bat      (optional: adds clearly labelled demo content)
echo   3. run.bat            (starts the site at http://127.0.0.1:5000)
exit /b 0

:fail
echo.
echo Setup failed. Read the message above, fix the problem and run setup.bat again.
exit /b 1
