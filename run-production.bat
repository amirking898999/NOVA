@echo off
REM Windows production-style server (waitress). Put a reverse proxy with HTTPS in front of it.
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (echo Run setup.bat first. & exit /b 1)
call ".venv\Scripts\activate.bat"
pip install -r requirements-prod.txt || exit /b 1
set "NOVA_ENV=production"
set "FLASK_APP=wsgi.py"
flask db upgrade || exit /b 1
waitress-serve --listen=127.0.0.1:8000 wsgi:app
