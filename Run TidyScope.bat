@echo off
rem Starts TidyScope from source (no console window). The ready-made program: TidyScope.exe
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw "%~dp0TidyScope.pyw") || (start "" pyw "%~dp0TidyScope.pyw")
