@echo off
REM worklane entry point (Windows cmd / PowerShell)
REM Uses the Python launcher (py) when present, else python.exe from PATH.
setlocal
set "HERE=%~dp0"
where py >nul 2>&1
if %ERRORLEVEL%==0 (
    py -3 "%HERE%wl.py" %*
    exit /b %ERRORLEVEL%
)
python "%HERE%wl.py" %*
exit /b %ERRORLEVEL%
