@echo off
REM Opened by startup.py and by the Update SAA_T5 button on a PC where SJ Apps
REM (the company SJTools extension) is not installed. Guides the user through
REM the company installer, including the one manual OneDrive step, and checks
REM the result. Can also be double-clicked.
setlocal enableextensions

title SAA_T5 - install SJ Apps

set "SJ_BAT=\\sjgroup.local\BUShared\SAA_Temp\Library\33 BIM Library\08 Pyrevit Extension\Install_SJTools.bat"
set "SJ_JSON=%appdata%\pyRevit\Extensions\Bootstrap.extension\bootstrap.json"
set "SJ_CFG="

echo ============================================
echo   SJ Apps is not installed on this PC
echo ============================================
echo.
echo   SJ Apps is the company BIM tool set (SJ tab in Revit). It now
echo   holds the template protection that used to be in the SAA_T5 tab.
echo   SAA_T5 opened this window to install it for you (about 1 minute).
echo.
echo   Revit must be CLOSED for the install. Save your work first.
echo   Not now? Just close this window - nothing is changed, and SAA_T5
echo   asks again tomorrow.
echo.

if not exist "%SJ_BAT%" goto :no_network
if not defined OneDriveCommercial goto :no_onedrive

REM SJ Apps installs and updates itself from the "BIM Config" SharePoint
REM folder, which must be on this PC as a OneDrive shortcut.
call :find_sj_cfg
if defined SJ_CFG goto :have_shortcut

echo   ---------------------------------------------------------------
echo    ONE MANUAL STEP IS NEEDED ON THIS PC  (OneDrive shortcut)
echo   ---------------------------------------------------------------
echo    SJ Apps installs and updates itself from the "BIM Config"
echo    SharePoint folder. That folder is not on this PC yet.
echo.
echo    After you press a key:
echo      1. Your browser opens the "BIM Config" folder.
echo      2. Click  "Add shortcut to My files"  in the top bar.
echo         (If you only see "Remove shortcut from My files", it is
echo          already added - OneDrive just needs a minute to sync.)
echo      3. Come back to this window and wait. It carries on by
echo         itself once OneDrive has synced the folder (up to 3 min).
echo   ---------------------------------------------------------------
pause
goto :run

:have_shortcut
echo   BIM Config OneDrive shortcut found - no browser step needed.
pause

:run
REM wait here until every Revit is closed (the company installer needs that)
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if errorlevel 1 goto :revit_closed
echo.
echo   Revit is still open. Save your work and close every Revit window.
echo   This window carries on by itself as soon as Revit is closed...
:wait_revit
ping -n 3 127.0.0.1 >nul
tasklist /FI "IMAGENAME eq Revit.exe" 2>nul | find /I "Revit.exe" >nul
if not errorlevel 1 goto :wait_revit
echo   Revit is closed.

:revit_closed
echo.
cmd /c ""%SJ_BAT%""

REM The company installer always exits 0. It worked only if the BIM Config
REM folder is on this PC and bootstrap.json was written.
call :find_sj_cfg
echo.
echo ============================================
echo   Finished
echo ============================================
if not defined SJ_CFG goto :no_shortcut
if not exist "%SJ_JSON%" goto :sj_error
echo   SJ Apps: installed
echo   Updates from: "%SJ_CFG%"
echo.
echo   Start Revit. SJ Apps downloads itself at that first start: click
echo   pyRevit ^> Reload once when it asks, then the SJ tab shows.
echo   After that SJ Apps updates by itself at every Revit start, as long
echo   as the BIM Config OneDrive shortcut stays on this PC.
goto :done

:no_network
echo   SJ Apps: NOT installed - office network not reachable
echo.
echo   Connect to the office network or VPN. SAA_T5 opens this window
echo   again at a Revit start tomorrow.
goto :later

:no_onedrive
echo   SJ Apps: NOT installed - OneDrive for work is not signed in
echo.
echo   Sign in to OneDrive with your work account (cloud icon near the
echo   clock). SAA_T5 opens this window again at a Revit start tomorrow.
goto :later

:no_shortcut
echo   SJ Apps: NOT installed - BIM Config OneDrive shortcut was not added
echo.
echo   The "BIM Config" folder did not appear in your OneDrive. Check:
echo     - In the browser page that opened, did you click
echo       "Add shortcut to My files"?
echo     - Is OneDrive running and finished syncing?
echo     - No access to that page? Ask the BIM team for access.
echo   SAA_T5 opens this window again at a Revit start tomorrow.
goto :later

:sj_error
echo   SJ Apps: NOT installed - see the messages above
echo.
echo   SAA_T5 opens this window again at a Revit start tomorrow.

:later
echo.
echo   Until SJ Apps is installed, template protection keeps running from
echo   SAA_T5. To try again sooner: SAA_T5 tab ^> Settings ^> Update SAA_T5.
echo   Or close Revit, press Win + R, paste the line below and press Enter.
echo   "%SJ_BAT%"

:done
echo.
pause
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
