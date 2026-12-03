#ifndef AppBundle
  #define AppBundle "thesis_copy\dist\Main"
#endif
#ifndef MariaDbRoot
  #define MariaDbRoot "thesis_copy\vendor\mariadb"
#endif
#ifndef SetupOutput
  #define SetupOutput "thesis_copy\dist\installer"
#endif

[Setup]
AppId=CapSU.ComputerStudies.ManagedLocal
AppName=Computer Studies
AppVersion=2.0.0
AppPublisher=Capiz State University Computer Studies Department
DefaultDirName={autopf}\CapSU\Computer Studies
DefaultGroupName=Computer Studies
OutputDir={#SetupOutput}
OutputBaseFilename=ComputerStudiesSetup
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\Main.exe
SetupIconFile=Image\CSD.ico
CloseApplications=yes

[Files]
Source: "{#AppBundle}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "config.ini"
Source: "{#MariaDbRoot}\bin\*"; DestDir: "{app}\mariadb\bin"; Flags: ignoreversion recursesubdirs createallsubdirs onlyifdoesntexist; Excludes: "*.pdb,*.lib"
Source: "{#MariaDbRoot}\share\*"; DestDir: "{app}\mariadb\share"; Flags: ignoreversion recursesubdirs createallsubdirs onlyifdoesntexist; Excludes: "*.pdb,*.lib"
Source: "{#MariaDbRoot}\lib\*"; DestDir: "{app}\mariadb\lib"; Flags: ignoreversion recursesubdirs createallsubdirs onlyifdoesntexist; Excludes: "*.pdb,*.lib"
Source: "{#MariaDbRoot}\COPYING"; DestDir: "{app}\mariadb"; Flags: ignoreversion
Source: "{#MariaDbRoot}\CREDITS"; DestDir: "{app}\mariadb"; Flags: ignoreversion
Source: "{#MariaDbRoot}\THIRDPARTY"; DestDir: "{app}\mariadb"; Flags: ignoreversion
Source: "thesis_copy\MariaDB-NOTICE.txt"; DestDir: "{app}\mariadb"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Icons]
Name: "{group}\Computer Studies"; Filename: "{app}\Main.exe"; WorkingDir: "{app}"
Name: "{commondesktop}\Computer Studies"; Filename: "{app}\Main.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Main.exe"; Description: "Open Computer Studies"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if CurStep = ssPostInstall then
  begin
    WizardForm.StatusLabel.Caption := 'Setting up the local database...';
    if not Exec(ExpandConstant('{app}\Main.exe'), '--provision-local-database',
      ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
      RaiseException('Setup could not launch the database provisioning tool.');
    if ResultCode <> 0 then
      RaiseException('Local database setup did not complete. Run Setup again to retry.');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  ResultCode: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    if not Exec(ExpandConstant('{app}\Main.exe'), '--remove-local-service',
      ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
      RaiseException('Uninstall could not launch the database service cleanup.');
    if ResultCode <> 0 then
      RaiseException('Uninstall could not stop and remove the database service.');
  end;
end;

