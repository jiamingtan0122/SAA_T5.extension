@echo off
REM SAA_T5 check-in. Started HIDDEN by startup.py at every pyRevit load.
REM Copies this PC's small record file to the shared "SAA_T5 Users" folder -
REM only if that folder can be reached. Off the office network / VPN it is
REM skipped. It takes a second and Revit never waits for it.
REM (The record is written by lib\saa_team.py. The auto-update is separate:
REM lib\background.bat.)
setlocal enableextensions

set "WORK=%LOCALAPPDATA%\SAA_T5"
set "CHECKIN=%WORK%\checkin"
set "CSTATUS=%WORK%\checkin_status.txt"
set "TEAM1=\\sjgroup.local\BUShared\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users"
set "TEAM2=S:\SAA_Temp\SG_Projs3\S19003T5AB - Terminal 5AB\06 BIM\07-RESOURCES\BIM Standards & Guidelines\SAA_T5 Users"
set "TEAM="

if not exist "%CHECKIN%\*.json" exit /b 0
if exist "%TEAM1%\" set "TEAM=%TEAM1%"
if not defined TEAM if exist "%TEAM2%\" set "TEAM=%TEAM2%"
if not defined TEAM goto :skip
copy /y "%CHECKIN%\*.json" "%TEAM%\" >nul 2>nul
if errorlevel 1 goto :fail
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - checked in to the shared folder
exit /b 0

:skip
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - shared folder not reachable, skipped
exit /b 0

:fail
> "%CSTATUS%" echo %DATE% %TIME:~0,5% - could not write to the shared folder
exit /b 0
