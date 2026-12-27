; Inno Setup 6 script - Gate & Dock Tracker
; Produces one self-contained setup .exe (Python runtime, web app and all libraries bundled; no internet needed).
; Build:  iscc /DAppVersion=1.0.0 packaging\installer.iss
;
; Install  : choose folder, port, HTTPS, database (SQLite or SQL Server) and the owner account,
;            then installs + starts the Windows service and opens the firewall port.
; Update   : run a newer setup. The same AppId upgrades in place: the service is stopped, files are
;            replaced, data/settings are kept, the database schema is upgraded on start.
; Uninstall: Settings > Apps or Start menu. Stops/removes the service and firewall rule; asks whether to
;            keep the data folder (database, backups, settings).

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppName "Gate & Dock Tracker"
#define ExeName "GateDockTracker.exe"
#define ServiceName "GateDockTracker"
#define DataDir "{commonappdata}\GateDockTracker"

[Setup]
AppId={{6B1E7C2A-4F1D-4C55-9C3E-1A7D2B9E4F10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=GB TECH CORP
AppPublisherURL=https://www.isensiot.com
AppSupportURL=https://www.isensiot.com
AppCopyright=Copyright (c) 2026 GB TECH CORP
VersionInfoVersion={#AppVersion}
VersionInfoCompany=GB TECH CORP
VersionInfoDescription={#AppName} Setup
DefaultDirName={autopf}\GateDockTracker
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=GateDockTracker-Setup-{#AppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#ExeName}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardImageFile=wizard-side.bmp
WizardSmallImageFile=wizard-small.bmp
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\dist\GateDockTracker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{#DataDir}"; Permissions: system-full admins-full

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#ExeName}"; Parameters: "open"; IconFilename: "{app}\{#ExeName}"
Name: "{group}\Data folder"; Filename: "{#DataDir}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; Parameters: "open"; IconFilename: "{app}\{#ExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Run]
Filename: "{app}\{#ExeName}"; Parameters: "open"; Description: "Open {#AppName} in the browser"; Flags: postinstall nowait skipifsilent shellexec

[UninstallRun]
Filename: "{app}\{#ExeName}"; Parameters: "service remove"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveService"
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""{#AppName}"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveFirewall"

[Code]
var
  PortPage: TInputQueryWizardPage;
  OptPage: TInputOptionWizardPage;
  DbPage: TInputOptionWizardPage;
  SqlPage: TInputQueryWizardPage;
  OwnerPage: TInputQueryWizardPage;
  IsUpgrade: Boolean;

function ConfigExists(): Boolean;
begin
  Result := FileExists(ExpandConstant('{#DataDir}\config.json'));
end;

function JsonEscape(S: String): String;
begin
  StringChangeEx(S, '\', '\\', True);
  StringChangeEx(S, '"', '\"', True);
  Result := S;
end;

function PortInUse(Port: String): Boolean;
var
  Tmp: String;
  Code: Integer;
  Lines: TArrayOfString;
begin
  Result := False;
  Tmp := ExpandConstant('{tmp}\portcheck.txt');
  Exec(ExpandConstant('{cmd}'), '/C netstat -ano -p tcp | findstr /R /C:":' + Port + ' .*LISTENING" > "' + Tmp + '"',
       '', SW_HIDE, ewWaitUntilTerminated, Code);
  if LoadStringsFromFile(Tmp, Lines) then
    Result := GetArrayLength(Lines) > 0;
end;

procedure InitializeWizard();
begin
  IsUpgrade := ConfigExists();

  PortPage := CreateInputQueryPage(wpSelectDir, 'Network port',
    'Which port should the web application use?',
    'Users open the application at http://<this-server>:<port>/ . Choose a free port (default 8090).');
  PortPage.Add('Port (1-65535):', False);
  PortPage.Values[0] := '8090';

  OptPage := CreateInputOptionPage(PortPage.ID, 'Secure connection (HTTPS)',
    'Enable HTTPS?', 'HTTPS is required to install the app (PWA) on other PCs and phones. A local certificate is created automatically; you can change this later in Settings > Server.',
    False, False);
  OptPage.Add('Use HTTPS (recommended)');
  OptPage.Values[0] := False;

  DbPage := CreateInputOptionPage(OptPage.ID, 'Database', 'Where should the data be stored?',
    'SQLite is built in and needs no setup. Choose SQL Server if your IT team provides one. You can switch later in Settings > Database.',
    True, False);
  DbPage.Add('SQLite - built in (recommended for a single server)');
  DbPage.Add('Microsoft SQL Server');
  DbPage.SelectedValueIndex := 0;

  SqlPage := CreateInputQueryPage(DbPage.ID, 'SQL Server connection',
    'Enter the SQL Server details', 'The database must already exist. Tables are created automatically. Use a SQL login (SQL Server authentication).');
  SqlPage.Add('Server name or IP:', False);
  SqlPage.Add('Port:', False);
  SqlPage.Add('Database name:', False);
  SqlPage.Add('SQL login:', False);
  SqlPage.Add('Password:', True);
  SqlPage.Values[1] := '1433';
  SqlPage.Values[2] := 'GateDock';

  OwnerPage := CreateInputQueryPage(SqlPage.ID, 'Owner account',
    'Create the owner (super administrator) account',
    'The owner manages users, settings, database and the license. Password: at least 8 characters with letters and numbers.');
  OwnerPage.Add('Username:', False);
  OwnerPage.Add('Password:', True);
  OwnerPage.Add('Confirm password:', True);
  OwnerPage.Values[0] := 'owner';
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if IsUpgrade and ((PageID = PortPage.ID) or (PageID = OptPage.ID) or (PageID = DbPage.ID) or
                    (PageID = SqlPage.ID) or (PageID = OwnerPage.ID)) then
    Result := True
  else if (PageID = SqlPage.ID) and (DbPage.SelectedValueIndex <> 1) then
    Result := True;
end;

function HasLetterAndDigit(S: String): Boolean;
var i: Integer; L, D: Boolean;
begin
  L := False; D := False;
  for i := 1 to Length(S) do begin
    if ((S[i] >= 'a') and (S[i] <= 'z')) or ((S[i] >= 'A') and (S[i] <= 'Z')) then L := True;
    if (S[i] >= '0') and (S[i] <= '9') then D := True;
  end;
  Result := L and D;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var P: Integer;
begin
  Result := True;
  if CurPageID = PortPage.ID then begin
    P := StrToIntDef(Trim(PortPage.Values[0]), 0);
    if (P < 1) or (P > 65535) then begin
      MsgBox('Enter a port number between 1 and 65535.', mbError, MB_OK); Result := False;
    end else if PortInUse(IntToStr(P)) then begin
      MsgBox('Port ' + IntToStr(P) + ' is already used by another program. Choose another port.', mbError, MB_OK); Result := False;
    end;
  end else if CurPageID = SqlPage.ID then begin
    if (Trim(SqlPage.Values[0]) = '') or (Trim(SqlPage.Values[2]) = '') or (Trim(SqlPage.Values[3]) = '') then begin
      MsgBox('Server, database and SQL login are required.', mbError, MB_OK); Result := False;
    end;
  end else if CurPageID = OwnerPage.ID then begin
    if Length(Trim(OwnerPage.Values[0])) < 3 then begin
      MsgBox('Username must have at least 3 characters.', mbError, MB_OK); Result := False;
    end else if (Length(OwnerPage.Values[1]) < 8) or not HasLetterAndDigit(OwnerPage.Values[1]) then begin
      MsgBox('Password must be at least 8 characters and contain letters and numbers.', mbError, MB_OK); Result := False;
    end else if OwnerPage.Values[1] <> OwnerPage.Values[2] then begin
      MsgBox('The passwords do not match.', mbError, MB_OK); Result := False;
    end;
  end;
end;

function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo, MemoComponentsInfo,
  MemoGroupInfo, MemoTasksInfo: String): String;
begin
  Result := MemoDirInfo + NewLine + NewLine;
  if IsUpgrade then
    Result := Result + 'Upgrade: existing data and settings are kept.' + NewLine
  else begin
    Result := Result + 'Port: ' + PortPage.Values[0] + NewLine;
    if OptPage.Values[0] then Result := Result + 'HTTPS: enabled' + NewLine else Result := Result + 'HTTPS: disabled' + NewLine;
    if DbPage.SelectedValueIndex = 1 then
      Result := Result + 'Database: SQL Server ' + SqlPage.Values[0] + ' / ' + SqlPage.Values[2] + NewLine
    else
      Result := Result + 'Database: SQLite (built in)' + NewLine;
    Result := Result + 'Owner account: ' + OwnerPage.Values[0] + NewLine;
  end;
  Result := Result + NewLine + MemoTasksInfo;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer;
begin
  { stop a running service before files are replaced (upgrade) }
  Exec(ExpandConstant('{sys}\sc.exe'), 'stop {#ServiceName}', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(3000);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#ExeName}', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;

function RunExe(Params: String): Integer;
var Code: Integer;
begin
  if not Exec(ExpandConstant('{app}\{#ExeName}'), Params, ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) then
    Code := -1;
  Result := Code;
end;

function WriteOptions(UseSql: Boolean): String;
var J, F: String;
begin
  F := ExpandConstant('{tmp}\gdt-options.json');
  J := '{"port":"' + Trim(PortPage.Values[0]) + '",';
  if OptPage.Values[0] then J := J + '"https":"1",' else J := J + '"https":"0",';
  if UseSql then
    J := J + '"db":"mssql","mssql_server":"' + JsonEscape(Trim(SqlPage.Values[0])) + '","mssql_port":"' +
         Trim(SqlPage.Values[1]) + '","mssql_db":"' + JsonEscape(Trim(SqlPage.Values[2])) + '","mssql_user":"' +
         JsonEscape(Trim(SqlPage.Values[3])) + '","mssql_password":"' + JsonEscape(SqlPage.Values[4]) + '",'
  else
    J := J + '"db":"sqlite",';
  J := J + '"owner_user":"' + JsonEscape(Trim(OwnerPage.Values[0])) + '","owner_password":"' + JsonEscape(OwnerPage.Values[1]) + '"}';
  SaveStringToFile(F, J, False);
  Result := F;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var UseSql: Boolean; F, Msg: String; Port: String; Code: Integer; Lines: TArrayOfString;
begin
  if CurStep <> ssPostInstall then Exit;
  if not IsUpgrade then begin
    UseSql := DbPage.SelectedValueIndex = 1;
    if UseSql then begin
      WizardForm.StatusLabel.Caption := 'Testing the SQL Server connection...';
      F := WriteOptions(True);
      if RunExe('test-db --from-file "' + F + '"') <> 0 then begin
        Msg := '';
        if LoadStringsFromFile(ExpandConstant('{#DataDir}\last_db_test.txt'), Lines) and (GetArrayLength(Lines) > 0) then Msg := Lines[0];
        MsgBox('Could not connect to SQL Server:' + #13#10 + Msg + #13#10#13#10 +
               'The built-in SQLite database will be used for now. You can switch to SQL Server later in Settings > Database.',
               mbInformation, MB_OK);
        UseSql := False;
      end;
    end;
    WizardForm.StatusLabel.Caption := 'Saving configuration...';
    F := WriteOptions(UseSql);
    RunExe('configure --from-file "' + F + '"');
    Port := Trim(PortPage.Values[0]);
    Exec(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall delete rule name="{#AppName}"', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Exec(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall add rule name="{#AppName}" dir=in action=allow protocol=TCP localport=' + Port,
         '', SW_HIDE, ewWaitUntilTerminated, Code);
  end;
  WizardForm.StatusLabel.Caption := 'Installing and starting the Windows service...';
  if RunExe('service install') <> 0 then
    MsgBox('The Windows service could not be installed.' + #13#10 +
           'Log files: ' + ExpandConstant('{#DataDir}\logs'), mbError, MB_OK)
  else begin
    RunExe('service start');
    WizardForm.StatusLabel.Caption := 'Waiting for the server to answer...';
    if RunExe('wait-ready --seconds 60') <> 0 then
      MsgBox('The service was installed but the server did not answer within 60 seconds.' + #13#10 +
             'It may still be starting. If the browser shows "site can''t be reached", restart the PC or the' + #13#10 +
             '"Gate & Dock Tracker" service (services.msc) and check the log files in:' + #13#10 +
             ExpandConstant('{#DataDir}\logs'), mbInformation, MB_OK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then begin
    if MsgBox('Do you also want to delete all application data (database, backups and settings)?' + #13#10 +
              'Choose No to keep the data for a later reinstall.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{#DataDir}'), True, True, True);
  end;
end;
