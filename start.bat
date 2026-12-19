@echo off
rem Foster.ai one-click launcher: sets up Python on first run, starts the server
rem and opens the app in your browser.
cd /d "%~dp0"
set "URL=http://127.0.0.1:5000"
set "CURL=%SystemRoot%\System32\curl.exe"
set "PING=%SystemRoot%\System32\PING.EXE"
set "PY=venv\Scripts\python.exe"

rem Make sure Windows' own folders are on PATH (TensorFlow needs System32
rem to find the Visual C++ runtime; some installers drop it from PATH).
set "PATH=%SystemRoot%\System32;%SystemRoot%;%PATH%"

rem Already running? Just open the browser.
"%CURL%" -s -o nul "%URL%/api/status" && goto open

rem ---- First run: create a virtual environment with a TensorFlow-compatible Python
if exist "%PY%" goto start
echo First run: setting up Foster.ai. This downloads about 1 GB and takes a few minutes.
set "BASE="
for %%V in (3.12 3.11 3.10) do (
  if not defined BASE (
    py -%%V -c "import sys" >nul 2>&1 && set "BASE=%%V"
  )
)
if not defined BASE (
  echo.
  echo Foster.ai needs Python 3.10, 3.11 or 3.12 ^(TensorFlow does not support newer versions^).
  echo Install Python 3.12 from https://www.python.org/downloads/ and run start.bat again.
  pause
  exit /b 1
)
echo Using Python %BASE%
py -%BASE% -m venv venv || goto setupfail
"%PY%" -m pip install --upgrade pip || goto setupfail
"%PY%" -m pip install -r requirements.txt || goto setupfail

:start
echo Starting Foster.ai... loading the AI models can take up to a minute.
start "Foster.ai server" "%SystemRoot%\System32\cmd.exe" /k ""%PY%" code\api\api.py"

rem Wait until the server answers (up to about 3 minutes)
set /a tries=0
:wait
rem pause about 2 seconds
"%PING%" -n 3 127.0.0.1 > nul
"%CURL%" -s -o nul "%URL%/api/status" && goto open
set /a tries+=1
if %tries% lss 90 goto wait

echo.
echo Foster.ai did not start. Check the "Foster.ai server" window for the error.
pause
exit /b 1

:setupfail
echo.
echo Setup failed. Delete the "venv" folder and run start.bat again.
pause
exit /b 1

:open
start "" "%URL%"
exit /b 0
