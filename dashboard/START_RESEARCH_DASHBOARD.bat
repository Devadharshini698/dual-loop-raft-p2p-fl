@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not defined RAFT_DASHBOARD_PYTHON set "RAFT_DASHBOARD_PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%RAFT_DASHBOARD_PYTHON%" (
  echo Qualified Python environment not found.
  echo Set RAFT_DASHBOARD_PYTHON to the full python.exe path in this session.
  pause
  exit /b 2
)
"%RAFT_DASHBOARD_PYTHON%" -B "%~dp0run_observatory.py" --host 127.0.0.1 --port 8512 %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" (
  echo The dashboard could not start. See dashboard\README.md.
  pause
)
exit /b %RESULT%
