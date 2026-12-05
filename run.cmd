@echo off
rem Daily AlchemistAI autopost. Task Scheduler starts this through run-hidden.vbs so no console window appears
rem (closing a console window kills the job). Each run logs to runs\logs\<yyyy-mm-dd_hhmm>.log.
rem Permissions are passed here explicitly (headless runs ignore project settings until the folder is trusted):
rem the agent may only use the autopost skill, run the listed pipeline subcommands, read files inside autopost\,
rem write inside runs\ (not the QA results), and web search. Task Scheduler's 2-hour limit caps a stuck run.
setlocal
cd /d "%~dp0"
if not exist runs\logs mkdir runs\logs
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set STAMP=%%i
set LOG=runs\logs\%STAMP%.log
set PROMPT_ARG=%~1
if "%PROMPT_ARG%"=="" set PROMPT_ARG=/autopost run
echo ==== %STAMP% %PROMPT_ARG% ==== > "%LOG%"
call claude -p "%PROMPT_ARG%" --model sonnet ^
  --allowedTools "Skill(autopost)" "Bash(python -m pipeline prepare:*)" "Bash(python -m pipeline produce:*)" "Bash(python -m pipeline publish:*)" "Bash(python -m pipeline stock:*)" "Bash(python -m pipeline backlog:*)" "Bash(python -m pipeline backlog-post:*)" "Bash(python -m pipeline status:*)" "Bash(python -m pipeline pause:*)" "Bash(python -m pipeline.spec:*)" "Bash(python -m pipeline.ideas:*)" "Read(./**)" "Glob(./**)" "Grep(./**)" "Edit(./runs/**)" "WebSearch" ^
  --disallowedTools "Read(./.env)" "Read(./secrets/**)" "Read(../**)" "Edit(./runs/*/qa.json)" "Edit(./runs/*/check.json)" "Edit(./runs/*/music.json)" "Edit(./backlog/**)" "Edit(./.env)" "Edit(./secrets/**)" "PowerShell" "WebFetch" ^
  >> "%LOG%" 2>&1
set ERR=%ERRORLEVEL%
echo ==== exit %ERR% ==== >> "%LOG%"
copy /y "%LOG%" runs\last-run.log >nul
exit /b %ERR%
