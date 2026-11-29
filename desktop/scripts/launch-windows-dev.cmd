@echo off
setlocal
for %%I in ("%~dp0..\..") do set "VERDANTROCK_ROOT=%%~fI"
set "VERDANTROCK_PYTHON=%VERDANTROCK_ROOT%\.venv\Scripts\python.exe"
if not exist "%VERDANTROCK_PYTHON%" (
    echo Project Python environment is missing. See the Windows development policy.
    pause
    exit /b 2
)
if "%~1"=="normal" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --normal
) else if "%~1"=="safe-start" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --safe-start
) else if "%~1"=="worker-enabled" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --worker-enabled
) else if "%~1"=="acra-c-preview" (
    echo This historical preview is a diagnostic tool. Open Settings - Lead Collection for ACRA C rights.
    exit /b 2
) else if "%~1"=="d2652-inflight" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance inflight
) else if "%~1"=="d2651-controls" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance controls
) else if "%~1"=="d2651-evidence" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --acceptance evidence
) else if "%~1"=="" (
    "%VERDANTROCK_PYTHON%" -I -X utf8 "%VERDANTROCK_ROOT%\scripts\windows_dev.py" --normal
) else (
    echo Unknown development launch mode.
    exit /b 2
)
set "VERDANTROCK_RESULT=%ERRORLEVEL%"
if not "%VERDANTROCK_RESULT%"=="0" pause
exit /b %VERDANTROCK_RESULT%
