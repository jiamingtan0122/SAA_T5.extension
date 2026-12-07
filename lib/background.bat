@echo off
REM SAA_T5 background helper. Started HIDDEN by startup.py once per Revit
REM session. Revit never waits for it, and it never touches the Revit that
REM is running.
REM
REM   1. Check-in: copies this PC's small record file to the shared
REM      "SAA_T5 Users" folder - only if that folder can be reached. Off the
REM      office network / VPN this step is skipped.
REM
REM   2. Auto-update: waits until every Revit is CLOSED, then brings the
REM      SAA_T5 folder up to date from GitHub. The next Revit start loads
REM      the new version. Files changed on this PC are never overwritten:
REM      if the update would touch them it is left for the Update SAA_T5
REM      button.
REM
REM What happened is written to %LOCALAPPDATA%\SAA_T5\
REM   checkin_status.txt   and   auto_update.txt
REM Switch off on one PC with an empty file in that folder:
REM   no_checkin.txt   /   no_auto_update.txt
setlocal enableextensions

set "EXT=%~1"
set "WORK=%LOCALAPPDATA%\SAA_T5"
set "LOCK=%WORK%\background.lock"
set "CHECKIN=%WORK%\checkin"
set "CSTATUS=%WORK%\checkin_status.txt"
set "LOG=%WORK%\auto_update.txt"
set "TEAM1=\\sjgroup.local\BUShared\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users"
set "TEAM2=S:\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users"
set "BRANCH=master"
set "REPO_URL=https://github.com/jiamingtan0122/SAA_T5.extension.git"
set "TEAM="
set "RESULT="
set "LOCAL="
set "REMOTE="
set "NEWHEAD="
set "ONLINE="

if not defined EXT exit /b 0
if not exist "%WORK%" mkdir "%WORK%" 2>nul

REM one helper at a time (mkdir fails if another one is already running)
mkdir "%LOCK%" 2>nul
if errorlevel 1 exit /b 0

REM ------------------------------------------------------------ 1. CHECK-IN
if not exist "%CHECKIN%\*.json" goto :update
if exist "%TEAM1%\" set "TEAM=%TEAM1%"
if not defined TEAM if exist "%TEAM2%\" set "TEAM=%TEAM2%"
if not defined TEAM goto :checkin_skip
copy /y "%CHECKIN%\*.json" "%TEAM%\" >nul 2>nul
if errorlevel 1 goto :checkin_fail
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - checked in to the shared folder
goto :update

:checkin_skip
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - shared folder not reachable, skipped
goto :update

:checkin_fail
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - could not write to the shared folder
goto :update

REM ---------------------------------------------------------- 2. AUTO-UPDATE
:update
if not exist "%EXT%\.git" goto :end
if exist "%WORK%\no_auto_update.txt" goto :end

where git >nul 2>nul
if errorlevel 1 if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
git --version >nul 2>nul
if errorlevel 1 set "RESULT=git is not installed" & goto :done

REM never wait for a password prompt in a hidden window
set "GIT_TERMINAL_PROMPT=0"

REM look at GitHub once now (this only downloads, it changes no SAA_T5 file)
ping -n 20 127.0.0.1 >nul
git -C "%EXT%" remote set-url origin "%REPO_URL%" >nul 2>nul
call :fetch

REM wait until every Revit is closed
:wait
> "%LOCK%\alive.txt" echo waiting for Revit to close
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if errorlevel 1 goto :closed
ping -n 16 127.0.0.1 >nul
goto :wait

:closed
REM look again, in case something was pushed during this Revit session
call :fetch
for /f "delims=" %%i in ('git -C "%EXT%" rev-parse HEAD 2^>nul') do set "LOCAL=%%i"
for /f "delims=" %%i in ('git -C "%EXT%" rev-parse origin/%BRANCH% 2^>nul') do set "REMOTE=%%i"
if not defined LOCAL set "RESULT=could not read the version on this PC" & goto :done
if not defined REMOTE set "RESULT=could not reach GitHub" & goto :done
if "%LOCAL%"=="%REMOTE%" goto :same

REM Revit was started again in the meantime: do not change files under it
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if not errorlevel 1 goto :wait

REM fast-forward only: never overwrites files changed on this PC
git -C "%EXT%" merge --ff-only --quiet origin/%BRANCH% >nul 2>nul
if errorlevel 1 set "RESULT=update could not be applied automatically - use the Update SAA_T5 button" & goto :done
for /f "delims=" %%i in ('git -C "%EXT%" rev-parse HEAD 2^>nul') do set "NEWHEAD=%%i"
if "%NEWHEAD%"=="%LOCAL%" set "RESULT=this PC is ahead of GitHub - nothing to update" & goto :done
set "RESULT=UPDATED %LOCAL:~0,7% to %REMOTE:~0,7%"

:same
if defined ONLINE set "RESULT=already up to date" & goto :done
set "RESULT=could not reach GitHub (offline?) - checked again next time"
goto :done

:done
> "%LOG%" echo %DATE% %TIME:~0,5% - %RESULT%

:end
rmdir /s /q "%LOCK%" 2>nul
exit /b 0

:fetch
REM gives up by itself when the connection is too slow or missing
set "ONLINE="
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=20 -C "%EXT%" fetch --quiet origin %BRANCH% >nul 2>nul
if not errorlevel 1 set "ONLINE=1"
exit /b 0
