Unicode true
!include MUI2.nsh
Name "AssemblyPilot AI ${VERSION}"
OutFile "AssemblyPilot-${VERSION}-Setup-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\AssemblyPilot-AI-${VERSION}"
RequestExecutionLevel user
SetCompressor zlib
Icon "pilot.ico"
UninstallIcon "pilot.ico"
!define MUI_ICON "pilot.ico"
!define MUI_UNICON "pilot.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\AssemblyPilot.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AssemblyPilot-AI-${VERSION}"
Section
    SetOutPath "$INSTDIR"
    File /r "${TARGET}\*"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    CreateShortcut "$DESKTOP\AssemblyPilot AI ${VERSION}.lnk" "$INSTDIR\AssemblyPilot.exe"
    CreateShortcut "$SMPROGRAMS\AssemblyPilot AI ${VERSION}.lnk" "$INSTDIR\AssemblyPilot.exe"
    WriteRegStr HKCU "${KEY}" "DisplayName" "AssemblyPilot AI ${VERSION}"
    WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
    WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\AssemblyPilot.exe"
    WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
    Delete "$DESKTOP\AssemblyPilot AI ${VERSION}.lnk"
    Delete "$SMPROGRAMS\AssemblyPilot AI ${VERSION}.lnk"
    DeleteRegKey HKCU "${KEY}"
    !include "vendor\remove-files.nsh"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir "$INSTDIR"
SectionEnd
