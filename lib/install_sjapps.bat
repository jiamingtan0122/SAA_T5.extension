@echo off
REM Opened by startup.py and by the Update SAA_T5 button on a PC where SJ Apps
REM (the company SJTools extension) is not installed. Installs it straight
REM away with Revit open - SJ Apps then shows at the next Revit start.
REM Handles the one manual OneDrive step and checks the result.
REM Can also be double-clicked.
setlocal enableextensions

REM only one of these windows at a time (startup.py and the Update button
REM clear a lock that a closed window left behind)
set "SJ_LOCK=%LOCALAPPDATA%\SAA_T5\sjapps_install.lock"
if not exist "%LOCALAPPDATA%\SAA_T5" mkdir "%LOCALAPPDATA%\SAA_T5" 2>nul
mkdir "%SJ_LOCK%" 2>nul
if errorlevel 1 exit /b 0

title SAA_T5 - installing SJ Apps

set "SJ_BAT=\\sjgroup.local\BUShared\SAA_Temp\Library\33 BIM Library\08 Pyrevit Extension\Install_SJTools.bat"
set "SJ_JSON=%appdata%\pyRevit\Extensions\Bootstrap.extension\bootstrap.json"
set "SJ_CFG="
set "SJ_URL="
set "SJ_RETRIED="
set "SJ_T0="
set "SJ_T1="

echo ============================================
echo   Installing SJ Apps
echo ============================================
echo.
echo   SJ Apps is the company BIM tool set (SJ tab in Revit). It now
echo   holds the template protection that used to be in the SAA_T5 tab.
echo   It is not on this PC yet, so SAA_T5 is installing it now.
echo.
echo   Revit can stay open - keep working. The SJ tab appears the next
echo   time you start Revit.
echo.

if not exist "%SJ_BAT%" goto :no_network
if not defined OneDriveCommercial goto :no_onedrive

REM remember when bootstrap.json was last written, to tell a real install
REM from one left behind by an earlier run
if exist "%SJ_JSON%" for %%f in ("%SJ_JSON%") do set "SJ_T0=%%~tf"

REM SJ Apps installs and updates itself from the "BIM Config" SharePoint
REM folder, which must be on this PC as a OneDrive shortcut.
call :find_sj_cfg
if defined SJ_CFG goto :run_quiet

REM Shortcut missing: open the BIM Config page (link taken from the company
REM installer) and wait for OneDrive to sync it.
for /f "tokens=1,* delims==" %%a in ('findstr /i /c:"ODOPEN=http" "%SJ_BAT%"') do set "SJ_URL=%%b"
if not defined SJ_URL goto :run_interactive
set "SJ_URL=%SJ_URL:"=%"

echo   ---------------------------------------------------------------
echo    ONE CLICK IS NEEDED  (OneDrive shortcut)
echo   ---------------------------------------------------------------
echo    Your browser is opening the "BIM Config" folder.
echo      1. Click  "Add shortcut to My files"  in the top bar.
echo         (If you only see "Remove shortcut from My files", it is
echo          already added - OneDrive just needs a minute to sync.)
echo      2. That is all. This window carries on by itself once
echo         OneDrive has synced the folder (up to 3 minutes).
echo   ---------------------------------------------------------------
start "" "%SJ_URL%"
set /a SJ_TRIES=0
:wait_cfg
ping -n 3 127.0.0.1 >nul
call :find_sj_cfg
if defined SJ_CFG goto :run_quiet
set /a SJ_TRIES+=1
if %SJ_TRIES% LSS 90 goto :wait_cfg
goto :no_shortcut

:run_quiet
echo.
echo   BIM Config folder found. Installing...
echo   (If a line below asks you to close Revit, ignore it - the install
echo    carries on by itself.)
echo.
REM "<nul" answers the company installer's "close Revit" and "press any key"
REM prompts by itself, so it installs while Revit is open.
cmd /c ""%SJ_BAT%"" <nul
goto :check

:run_interactive
echo.
echo   NOTE: if the next lines ask you to close Revit, you do not need to.
echo   Just press any key to carry on. When your browser opens the
echo   "BIM Config" folder, click "Add shortcut to My files".
echo.
cmd /c ""%SJ_BAT%""
goto :check

:check
REM The company installer always exits 0. It worked only if the BIM Config
REM folder is on this PC and bootstrap.json was written just now.
call :find_sj_cfg
if not defined SJ_CFG goto :no_shortcut
if exist "%SJ_JSON%" for %%f in ("%SJ_JSON%") do set "SJ_T1=%%~tf"
if not defined SJ_T1 goto :not_written
if "%SJ_T1%"=="%SJ_T0%" goto :not_written
goto :ok

:not_written
REM Most likely an old tool copy could not be replaced while Revit is open.
REM Try once more with Revit closed.
if defined SJ_RETRIED goto :sj_error
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if errorlevel 1 goto :sj_error
set "SJ_RETRIED=1"
echo.
echo   ---------------------------------------------------------------
echo    The install could not finish while Revit is open (see above).
echo    Save your work and close every Revit window. This window tries
echo    again by itself as soon as Revit is closed.
echo   ---------------------------------------------------------------
:wait_revit
ping -n 3 127.0.0.1 >nul
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if not errorlevel 1 goto :wait_revit
echo   Revit is closed. Trying again...
goto :run_quiet

:ok
call :finished
echo   SJ Apps: installed
echo   Updates from: "%SJ_CFG%"
echo.
echo   Nothing else to do now. The next time you start Revit, SJ Apps
echo   downloads itself: click pyRevit ^> Reload once when it asks, and
echo   the SJ tab shows.
echo   After that it updates by itself at every Revit start, as long as
echo   the BIM Config OneDrive shortcut stays on this PC.
goto :done

:no_network
call :finished
echo   SJ Apps: NOT installed - office network not reachable
echo.
echo   Connect to the office network or VPN. SAA_T5 tries again at a
echo   Revit start tomorrow.
goto :later

:no_onedrive
call :finished
echo   SJ Apps: NOT installed - OneDrive for work is not signed in
echo.
echo   Sign in to OneDrive with your work account (cloud icon near the
echo   clock). SAA_T5 tries again at a Revit start tomorrow.
goto :later

:no_shortcut
call :finished
echo   SJ Apps: NOT installed - BIM Config OneDrive shortcut was not added
echo.
echo   The "BIM Config" folder did not appear in your OneDrive. Check:
echo     - In the browser page that opened, did you click
echo       "Add shortcut to My files"?
echo     - Is OneDrive running and finished syncing?
echo     - No access to that page? Ask the BIM team for access.
echo   SAA_T5 tries again at a Revit start tomorrow.
goto :later

:sj_error
call :finished
echo   SJ Apps: NOT installed - see the messages above
echo.
echo   SAA_T5 tries again at a Revit start tomorrow.

:later
echo.
echo   Until SJ Apps is installed, template protection keeps running from
echo   SAA_T5. To try again sooner: SAA_T5 tab ^> Settings ^> Update SAA_T5.
echo   Or close Revit, press Win + R, paste the line below and press Enter.
echo   "%SJ_BAT%"

:done
rmdir "%SJ_LOCK%" 2>nul
echo.
pause
exit /b 0

:finished
echo.
echo ============================================
echo   Finished
echo ============================================
exit /b 0

:find_sj_cfg
REM Same places the company installer looks in, in the same order.
set "SJ_CFG="
if not defined OneDriveCommercial exit /b 0
if exist "%OneDriveCommercial%\BIM Config\Release\version.json" set "SJ_CFG=%OneDriveCommercial%\BIM Config"
for /d %%d in ("%OneDriveCommercial%\*BIM Resource*BIM Config*") do if not defined SJ_CFG if exist "%%d\Release\version.json" set "SJ_CFG=%%d"
for /d %%d in ("%OneDriveCommercial%\Shortcuts\*BIM Resource*BIM Config*") do if not defined SJ_CFG if exist "%%d\Release\version.json" set "SJ_CFG=%%d"
for /d %%d in ("%OneDriveCommercial%\*BIM Config*") do if not defined SJ_CFG if exist "%%d\Release\version.json" set "SJ_CFG=%%d"
for /d %%d in ("%OneDriveCommercial%\Shortcuts\*BIM Config*") do if not defined SJ_CFG if exist "%%d\Release\version.json" set "SJ_CFG=%%d"
exit /b 0
