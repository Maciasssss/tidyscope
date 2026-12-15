@echo off
rem Runs TidyScope's automated tests (they don't touch your files, log or Recycle Bin).
rem Pass any argument (e.g. run_tests.bat nopause) to skip the pause at the end - for scripts and CI.
cd /d "%~dp0"
python -m unittest discover -s tests -t . -v
if "%~1"=="" pause
