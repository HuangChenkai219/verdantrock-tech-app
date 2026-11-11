@echo off
setlocal
for %%I in ("%~dp0..\..") do set "APP_ROOT=%%~fI"
set "PYTHON_EXE=%APP_ROOT%\.venv\Scripts\python.exe"
set "LAUNCH_SCRIPT=%APP_ROOT%\scripts\d22_windows.py"
if not exist "%PYTHON_EXE%" exit /b 2
if not exist "%LAUNCH_SCRIPT%" exit /b 3
pushd "%APP_ROOT%"
echo Checking the desktop launch environment and isolated API.
"%PYTHON_EXE%" -I -X utf8 "%LAUNCH_SCRIPT%"
set "LAUNCH_RESULT=%ERRORLEVEL%"
popd
if not "%LAUNCH_RESULT%"=="0" (
    echo Startup stopped. The error above identifies the failed check.
    pause
)
exit /b %LAUNCH_RESULT%
