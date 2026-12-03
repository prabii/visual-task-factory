@echo off
rem Windows version of run_pipeline.sh: generate -> tests -> sanity models -> report -> findings -> mutation -> export
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% factory.py generate --config config.yaml || goto :fail
%PY% -m pytest -q || goto :fail
%PY% factory.py evaluate --model oracle --fresh || goto :fail
%PY% factory.py evaluate --model random --no-image-baseline --fresh || goto :fail
%PY% factory.py report || goto :fail
%PY% factory.py findings || goto :fail
%PY% factory.py mutate || goto :fail
%PY% factory.py export || goto :fail
echo PIPELINE OK
exit /b 0
:fail
echo PIPELINE FAILED at the step above
exit /b 1
