@echo off
rem The machines of Study Lab from the terminal: .\study.cmd --help
setlocal
cd /d "%~dp0"
if /I "%~1"=="informe" goto report
if /I "%~1"=="report" goto report
set "ask="
if /I "%~1"=="--help" set "ask=1"
if /I "%~1"=="-h" set "ask=1"
if "%~1"=="/?" set "ask=1"
docker info >nul 2>&1
if errorlevel 1 goto nodocker
rem Docker says here what is wrong with the settings of this folder.
docker compose ps -q >nul
if errorlevel 1 exit /b 1
for /f %%i in ('docker compose ps -q --status running study') do goto run
if defined ask goto help
echo Study Lab is not running. Start it with: docker compose up -d
echo Study Lab esta parado. Arrancalo con: docker compose up -d
exit /b 1
:run
docker compose exec study python core/lab.py %*
exit /b %ERRORLEVEL%
:nodocker
if defined ask goto help
echo Study Lab runs inside Docker. Start Docker and try again.
echo Study Lab va dentro de Docker. Arranca Docker y vuelve a intentarlo.
exit /b 1
:help
echo The machines of Study Lab from the terminal.
echo Usage: .\study.cmd [--help] [arguments passed to the lab]
echo The server always runs inside Docker. Start it with docker compose up -d, then run a command.
exit /b 0
:report
powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0tools\report.ps1"
exit /b %ERRORLEVEL%
