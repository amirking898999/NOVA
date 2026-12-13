@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\activate.bat" (echo Run setup.bat first. & exit /b 1)
call ".venv\Scripts\activate.bat"
set "FLASK_APP=wsgi.py"
echo Site:  http://127.0.0.1:5000
echo Admin: http://127.0.0.1:5000/admin/login
flask run --debug
