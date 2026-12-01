@echo off
rem Runs TidyScope's automated tests (they don't touch your files, log or Recycle Bin).
cd /d "%~dp0"
python -m unittest discover -s tests -t . -v
if "%~1"=="" pause
