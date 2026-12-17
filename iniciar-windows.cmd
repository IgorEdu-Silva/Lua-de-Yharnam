@echo off
setlocal
pushd "%~dp0" || exit /b 1
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -B editor.py %*
) else (
    py -3.12 -B editor.py %*
)
set "result=%errorlevel%"
popd
if not "%result%"=="0" (
    echo Confira a instalacao do Python e das dependencias no README.md.
    pause
)
exit /b %result%
