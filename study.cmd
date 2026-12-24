@echo off
rem The machines of Study Lab from the terminal: .\study.cmd --help
cd /d "%~dp0"
docker compose exec study python core/lab.py %*
