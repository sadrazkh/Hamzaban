@echo off
rem Start Hamzaban (desktop window). Add --browser to open it in the default browser instead.
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  echo [Hamzaban] First run: creating the Python environment...
  py -3.12 -m venv .venv || goto :err
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :err
)
if not exist models\mt (
  echo [Hamzaban] Downloading the required models, about 3 GB. This happens only once...
  echo            Optional models can be added later from the app: Models and settings.
  .venv\Scripts\python.exe scripts\download_models.py --required || goto :err
)
start "" .venv\Scripts\pythonw.exe app.py %*
exit /b 0
:err
echo [Hamzaban] Setup failed. See the messages above.
pause
