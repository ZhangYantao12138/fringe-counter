@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv || goto fail
)
if not exist .venv\ready (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
  echo installed>.venv\ready
)
.venv\Scripts\python.exe app.py || goto fail
exit /b 0
:fail
echo Check Python 3.11 and your internet connection.
pause
