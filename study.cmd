@echo off
rem The machines of Study Lab from the terminal: .\study.cmd --help
cd /d "%~dp0"
docker info >nul 2>&1
if not errorlevel 1 goto run
if /I "%~1"=="--help" goto help
if /I "%~1"=="-h" goto help
if /I "%~1"=="/?" goto help
goto nodocker
:run
docker compose exec study python core/lab.py %*
exit /b %ERRORLEVEL%
:help
echo The machines of Study Lab from the terminal.
echo Usage: .\study.cmd [--help] [arguments passed to the lab]
echo The server always runs inside Docker. Start Docker, then run a command.
exit /b 0
:nodocker
echo Study Lab runs inside Docker. Start Docker and try again.
echo Study Lab va dentro de Docker. Arranca Docker y vuelve a intentarlo.
exit /b 1
