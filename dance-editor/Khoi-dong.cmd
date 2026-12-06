@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    set "DANCE_PYTHON=python"
) else (
    set "DANCE_PYTHON=py -3"
)
set "DANCE_DEPS=%LOCALAPPDATA%\DanceEditor\python"
set "PYTHONPATH=%DANCE_DEPS%;%PYTHONPATH%"
%DANCE_PYTHON% -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo Can cai Python 3 co Tkinter de mo Dance Editor.
    pause
    exit /b 1
)
%DANCE_PYTHON% -c "import tkinterdnd2" >nul 2>&1
if errorlevel 1 (
    %DANCE_PYTHON% -m pip install --disable-pip-version-check --retries 1 --timeout 10 --target "%DANCE_DEPS%" -r requirements.txt
)
%DANCE_PYTHON% app.py
if errorlevel 1 pause
