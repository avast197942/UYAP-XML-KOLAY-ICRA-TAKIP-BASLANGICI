@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem UYAP e-Icra XML Uretici - PDF oncelikli web arayuzu (tarayicida acilir)
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw uyap_web.py
) else (
  start "" /min python uyap_web.py
)
