
@echo off
setlocal

set "BACKEND_DIR=%~dp0"
set "PROJECT_ROOT=%BACKEND_DIR%.."
set "PYTHON_EXE=%PROJECT_ROOT%\env\Scripts\python.exe"

if not exist "%PYTHON_EXE%" (
    echo ERROR: Virtual environment Python not found.
    echo %PYTHON_EXE%
    exit /b 1
)

pushd "%BACKEND_DIR%"

echo Starting Formula 1 weekly data refresh...
echo Working directory: %CD%

"%PYTHON_EXE%" -m updates.weekly_pipeline

set "RESULT=%ERRORLEVEL%"

popd

echo.

if "%RESULT%"=="0" (
    echo Weekly update completed successfully.
) else (
    echo Weekly update failed. Check backend\logs.
)

exit /b %RESULT%
