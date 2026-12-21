@echo off
rem Starts TidyScope from source (no console window). The ready-made program: TidyScope.exe
cd /d "%~dp0"
rem The window needs the pywebview package (Edge WebView2). If it is missing, say how to install it.
set "PY=python"
where python >nul 2>nul || set "PY=py"
%PY% -c "import webview" >nul 2>nul || goto missing
where pythonw >nul 2>nul && (start "" pythonw "%~dp0TidyScope.pyw") || (start "" pyw "%~dp0TidyScope.pyw")
exit /b 0

:missing
echo TidyScope needs the pywebview package to show its window.
echo Install it once with:   %PY% -m pip install pywebview pillow
echo (or use the ready-made TidyScope.exe, which needs nothing).
pause
exit /b 1
