@echo off
setlocal
for %%I in ("%~dp0..\..") do set "VERDANTROCK_ROOT=%%~fI"
set "VERDANTROCK_PYTHON=%VERDANTROCK_ROOT%\.venv\Scripts\python.exe"
if not exist "%VERDANTROCK_PYTHON%" (
    echo Project Python environment is missing. See the Windows development policy.
    pause
    exit /b 2
)
if "%~1"=="d2652-inflight" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance inflight
) else if "%~1"=="d2651-controls" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance controls
) else if "%~1"=="d2651-evidence" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance evidence
) else (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py"
)
set "VERDANTROCK_RESULT=%ERRORLEVEL%"
if not "%VERDANTROCK_RESULT%"=="0" pause
exit /b %VERDANTROCK_RESULT%
