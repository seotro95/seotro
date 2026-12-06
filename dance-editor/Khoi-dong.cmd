@echo off
where pyw.exe >nul 2>&1
if not errorlevel 1 (
    start "" pyw.exe -3 "%~dp0Mo-Dance-Editor.pyw"
    exit /b
)
where pythonw.exe >nul 2>&1
if not errorlevel 1 (
    start "" pythonw.exe "%~dp0Mo-Dance-Editor.pyw"
    exit /b
)
start "" "%~dp0Mo-Dance-Editor.pyw"
