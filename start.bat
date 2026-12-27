@echo off
cd /d "%~dp0"
echo Starting PolyText Annotator at http://127.0.0.1:8000/
echo Close this window when you are done.
start "" /b cmd /c "timeout /t 1 /nobreak >nul && start http://127.0.0.1:8000/"
where python >nul 2>nul
if %errorlevel%==0 (
  python -m http.server 8000 --bind 127.0.0.1
) else (
  py -m http.server 8000 --bind 127.0.0.1
)
