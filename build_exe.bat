@echo off
rem Builds TidyScope.exe - a single file that runs without installing Python.
rem Pass any argument (e.g. build_exe.bat nopause) to skip the pause at the end - for scripts and CI.
rem Runs the code check and the tests first: if any of them fails, no .exe is built.
rem Build tools go to a separate .venv-build folder (they don't clutter your Python).
cd /d "%~dp0"
if not exist ".venv-build\Scripts\python.exe" (
    py -3 -m venv .venv-build 2>nul || python -m venv .venv-build
)
rem pywebview = the window (Edge WebView2); pillow = photo preview and similar photos; pyflakes = code check
".venv-build\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check --upgrade pyinstaller pywebview pillow pyflakes
if errorlevel 1 goto failed
echo Checking the code...
".venv-build\Scripts\python.exe" -m pyflakes tidyscope tests
if errorlevel 1 goto failed
echo Running the tests...
".venv-build\Scripts\python.exe" -m unittest discover -s tests -t .
if errorlevel 1 goto failed
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name TidyScope ^
  --icon "%~dp0icon.ico" --add-data "%~dp0icon.ico;." --add-data "%~dp0tidyscope\gui\web;tidyscope\gui\web" ^
  --paths "%~dp0." ^
  --distpath "%~dp0." --workpath "%~dp0.venv-build\work" --specpath "%~dp0.venv-build" "%~dp0TidyScope.pyw"
if errorlevel 1 goto failed
echo.
echo Done: %~dp0TidyScope.exe
if "%~1"=="" pause
exit /b 0

:failed
echo.
echo The build failed - see the messages above.
if "%~1"=="" pause
exit /b 1
