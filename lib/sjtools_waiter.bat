@echo off
REM Started hidden by startup.py when SJTools is not installed on this PC.
REM Waits until every Revit is closed, then runs the company SJTools installer
REM in a normal window. SJTools carries BIMGuard (the template protection),
REM which used to be the Template panel of SAA_T5.
setlocal enableextensions

set "SJ_BAT=\\sjgroup.local\BUShared\SAA_Temp\Library\33 BIM Library\08 Pyrevit Extension\Install_SJTools.bat"
set "LOCK_ROOT=%LOCALAPPDATA%\SAA_T5"
set "LOCK=%LOCK_ROOT%\sjtools_wait.lock"

REM only one waiter at a time (mkdir fails if the lock is already there)
if not exist "%LOCK_ROOT%" mkdir "%LOCK_ROOT%" 2>nul
mkdir "%LOCK%" 2>nul
if errorlevel 1 exit /b 0

:wait
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if errorlevel 1 goto :revit_closed
ping -n 6 127.0.0.1 >nul
goto :wait

:revit_closed
rmdir "%LOCK%" 2>nul
REM office network / VPN not connected: do nothing, tried again at the next Revit start
if not exist "%SJ_BAT%" exit /b 0
start "SAA_T5 - installing SJTools (company BIM tools, template protection)" cmd /c ""%SJ_BAT%""
exit /b 0
