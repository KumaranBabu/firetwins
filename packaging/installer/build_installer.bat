@echo off
rem Builds dist\FireTwins-Setup-<version>.exe:  1) PyInstaller folder build with the "agent" conda env  2) NSIS.
rem Usage: build_installer.bat [path\to\fds_smv]      (the optional folder becomes an unticked "FDS and Smokeview solver" component)
rem The program code is PyArmor-protected by default (needs "pip install pyarmor" in the agent env); set PYFDS_PLAIN=1 for an unprotected build.
rem Needs makensis (NSIS 3.x) on PATH or in a standard folder; set NSIS_DIR to its folder if it lives elsewhere (e.g. E:\NSIS).
setlocal
set HERE=%~dp0
set ROOT=%HERE%..\..
set PY=E:\miniconda3\envs\agent\python.exe
if not exist "%PY%" set PY=python

set MAKENSIS=
if defined NSIS_DIR if exist "%NSIS_DIR%\makensis.exe" set MAKENSIS=%NSIS_DIR%\makensis.exe
if not defined MAKENSIS if exist "E:\NSIS\makensis.exe" set MAKENSIS=E:\NSIS\makensis.exe
if not defined MAKENSIS for %%P in (makensis.exe) do set MAKENSIS=%%~$PATH:P
if not defined MAKENSIS if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set MAKENSIS=%ProgramFiles(x86)%\NSIS\makensis.exe
if not defined MAKENSIS if exist "%ProgramFiles%\NSIS\makensis.exe" set MAKENSIS=%ProgramFiles%\NSIS\makensis.exe
if not defined MAKENSIS (
  echo makensis not found. Install NSIS 3 ^(https://nsis.sourceforge.io^) or set NSIS_DIR.
  exit /b 1
)

set VERSION=
for /f "delims=" %%V in ('%PY% "%HERE%get_version.py"') do set VERSION=%%V
if not defined VERSION set VERSION=0.0.0
echo Version %VERSION%

if not exist "%HERE%pyfds.ico" "%PY%" "%HERE%make_icon.py"
set PROTECT=--protect
if defined PYFDS_PLAIN set PROTECT=
if defined PROTECT "%PY%" -c "import pyarmor" 2>nul || (echo PyArmor is missing: "%PY%" -m pip install pyarmor & exit /b 1)
"%PY%" "%ROOT%\packaging\build_windows.py" --onedir %PROTECT% || exit /b 1

set FDS=
if not "%~1"=="" set FDS=/DFDS_DIR=%~f1
"%MAKENSIS%" /DVERSION=%VERSION% /DSRC=%ROOT%\dist\FireTwins %FDS% "%HERE%pyfds.nsi" || exit /b 1
echo.
echo Installer: %ROOT%\dist\FireTwins-Setup-%VERSION%.exe
