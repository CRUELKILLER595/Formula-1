@echo off
setlocal
set "PROJECT_ROOT=%~dp0"
set "BACKEND_DIR=%PROJECT_ROOT%backend"
set "PYTHON=%PROJECT_ROOT%env\Scripts\python.exe"
set "ADC_FILE=%APPDATA%\gcloud\application_default_credentials.json"

if not exist "%PYTHON%" (
  echo ERROR: Backend virtual environment not found: %PYTHON%
  echo Edit run_trackside_weekly.bat if your environment has a different path.
  exit /b 2
)
if not exist "%BACKEND_DIR%\updates\weekly_pipeline.py" (
  echo ERROR: weekly_pipeline.py not found under %BACKEND_DIR%\updates
  exit /b 2
)
if not exist "%BACKEND_DIR%\.env" (
  echo WARNING: backend\.env not found. API keys such as GNEWS_API_KEY may be missing.
)
if not exist "%ADC_FILE%" (
  echo ERROR: Google ADC credentials not found: %ADC_FILE%
  echo Run: gcloud auth application-default login
  exit /b 2
)

set "GOOGLE_APPLICATION_CREDENTIALS=%ADC_FILE%"
set "FIREBASE_CREDENTIALS=%ADC_FILE%"
set "GOOGLE_CLOUD_PROJECT=f1-info-87b20"
if not exist "%BACKEND_DIR%\logs" mkdir "%BACKEND_DIR%\logs"

pushd "%BACKEND_DIR%"
"%PYTHON%" "updates\weekly_pipeline.py" %* >> "%BACKEND_DIR%\logs\weekly_task_runner.log" 2>&1
set "EXIT_CODE=%ERRORLEVEL%"
popd

echo [%DATE% %TIME%] TrackSide weekly pipeline exit code: %EXIT_CODE%>> "%BACKEND_DIR%\logs\weekly_task_runner.log"
exit /b %EXIT_CODE%
