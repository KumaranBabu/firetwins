; NSIS installer for FireTwins (Windows, 64-bit).   Build with build_installer.bat   (or: makensis /DVERSION=0.3.0 /DSRC=<dist\FireTwins> pyfds.nsi)
;   /DVERSION=x.y.z   version shown in Programs and Features
;   /DSRC=folder      the PyInstaller folder build (contains FireTwins.exe and _internal)
;   /DOUT=file        installer to write
;   /DFDS_DIR=folder  optional: an fds_smv folder to offer as the "FDS and Smokeview solver" component
; Installs per user (no administrator rights needed): files in %LOCALAPPDATA%\Programs, Start menu + optional desktop shortcut, registry under HKCU
; (uninstall entry, App Paths, .pyfdsv file type), and an uninstaller. User data (settings, libraries, logs) is kept on uninstall.

Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"

!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef SRC
  !define SRC "..\..\dist\FireTwins"
!endif
!ifndef OUT
  !define OUT "..\..\dist\FireTwins-Setup-${VERSION}.exe"
!endif

!define APP "FireTwins"
!define PUBLISHER "FireTwins"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP}"
!define APP_KEY "Software\${APP}"
!define PROGID "FireTwins.Results.File"

Name "${APP} ${VERSION}"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\${APP}"
InstallDirRegKey HKCU "${APP_KEY}" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
BrandingText "${APP} ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APP}"
VIAddVersionKey "FileDescription" "${APP} installer"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "${PUBLISHER}"

!define MUI_ICON "pyfds.ico"
!define MUI_UNICON "pyfds.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\FireTwins.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Start ${APP}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "${APP} needs 64-bit Windows."
    Abort
  ${EndIf}
  SetRegView 64
FunctionEnd

Function un.onInit
  SetRegView 64
FunctionEnd

Section "${APP} (required)" SecMain
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${SRC}\*.*"
  File "pyfds.ico"

  ; --- registry -------------------------------------------------------------------------------------------
  WriteRegStr HKCU "${APP_KEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${APP_KEY}" "Version" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\App Paths\FireTwins.exe" "" "$INSTDIR\FireTwins.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\App Paths\FireTwins.exe" "Path" "$INSTDIR"

  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\pyfds.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" $0

  WriteUninstaller "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Start menu shortcuts" SecStart
  SetShellVarContext current
  CreateDirectory "$SMPROGRAMS\${APP}"
  CreateShortcut "$SMPROGRAMS\${APP}\${APP}.lnk" "$INSTDIR\FireTwins.exe" "" "$INSTDIR\pyfds.ico"
  CreateShortcut "$SMPROGRAMS\${APP}\${APP} Results.lnk" "$INSTDIR\FireTwins.exe" "--results" "$INSTDIR\pyfds.ico"
  CreateShortcut "$SMPROGRAMS\${APP}\Uninstall ${APP}.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Desktop shortcut" SecDesktop
  SetShellVarContext current
  CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\FireTwins.exe" "" "$INSTDIR\pyfds.ico"
SectionEnd

Section "Open .pyfdsv files with ${APP} Results" SecAssoc
  WriteRegStr HKCU "Software\Classes\.pyfdsv" "" "${PROGID}"
  WriteRegStr HKCU "Software\Classes\${PROGID}" "" "FireTwins visualization"
  WriteRegStr HKCU "Software\Classes\${PROGID}\DefaultIcon" "" "$INSTDIR\pyfds.ico"
  WriteRegStr HKCU "Software\Classes\${PROGID}\shell\open\command" "" '"$INSTDIR\FireTwins.exe" --results "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

Section "Open .pyfdspatch files with ${APP} (apply a patch by double-click)" SecPatch
  WriteRegStr HKCU "Software\Classes\.pyfdspatch" "" "FireTwins.Patch.File"
  WriteRegStr HKCU "Software\Classes\FireTwins.Patch.File" "" "FireTwins patch"
  WriteRegStr HKCU "Software\Classes\FireTwins.Patch.File\DefaultIcon" "" "$INSTDIR\pyfds.ico"
  WriteRegStr HKCU "Software\Classes\FireTwins.Patch.File\shell\open\command" "" '"$INSTDIR\FireTwins.exe" --apply-patch "%1"'
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

!ifdef FDS_DIR
Section /o "FDS and Smokeview solver" SecFds
  SetOutPath "$INSTDIR\fds_smv"
  File /r "${FDS_DIR}\*.*"
SectionEnd
!endif

LangString DESC_Main ${LANG_ENGLISH} "The FireTwins model editor and results viewer with their own Python runtime."
LangString DESC_Start ${LANG_ENGLISH} "Start menu entries for FireTwins, FireTwins Results and the uninstaller."
LangString DESC_Desktop ${LANG_ENGLISH} "An icon on your desktop."
LangString DESC_Patch ${LANG_ENGLISH} "Double-clicking a .pyfdspatch file applies that patch to FireTwins."
LangString DESC_Assoc ${LANG_ENGLISH} "Double-clicking a .pyfdsv file opens it in FireTwins Results."
!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} $(DESC_Main)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecStart} $(DESC_Start)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} $(DESC_Desktop)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecAssoc} $(DESC_Assoc)
  !insertmacro MUI_DESCRIPTION_TEXT ${SecPatch} $(DESC_Patch)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\${APP}\*.lnk"
  RMDir "$SMPROGRAMS\${APP}"
  Delete "$DESKTOP\${APP}.lnk"

  DeleteRegKey HKCU "Software\Classes\FireTwins.Patch.File"
  ReadRegStr $0 HKCU "Software\Classes\.pyfdspatch" ""
  ${If} $0 == "FireTwins.Patch.File"
    DeleteRegKey HKCU "Software\Classes\.pyfdspatch"
  ${EndIf}
  DeleteRegKey HKCU "Software\Classes\${PROGID}"
  ReadRegStr $0 HKCU "Software\Classes\.pyfdsv" ""
  ${If} $0 == "${PROGID}"
    DeleteRegKey HKCU "Software\Classes\.pyfdsv"
  ${EndIf}
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\App Paths\FireTwins.exe"
  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "${APP_KEY}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'

  ; the program folder (user settings and libraries live in the user's own data folder and stay)
  RMDir /r "$INSTDIR"
SectionEnd
