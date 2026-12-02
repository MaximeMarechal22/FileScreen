; ─────────────────────────────────────────────────────────────────────────────
;  Installeur FileScreen (Inno Setup 6+)
;  Compilé par build.ps1 :  ISCC.exe /DAppVersion=2.4.0 installer\FileScreen.iss
;
;  IMPORTANT : AppId doit rester "FileScreen" — c'est l'identifiant des versions
;  déjà installées (clé de désinstallation FileScreen_is1). Le changer créerait
;  une 2e installation au lieu de mettre à jour l'existante.
;
;  La configuration (token du bot, ID du salon…) est stockée HORS du dossier
;  d'installation (%USERPROFILE%\filescreen_config.json + copie de secours dans
;  %APPDATA%\FileScreen) : une mise à jour ou une désinstallation n'y touche pas.
; ─────────────────────────────────────────────────────────────────────────────

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId=FileScreen
AppName=FileScreen
AppVersion={#AppVersion}
AppVerName=FileScreen {#AppVersion}
AppPublisher=FileScreen Team
AppPublisherURL=https://github.com/MaximeMarechal22/FileScreen
AppUpdatesURL=https://github.com/MaximeMarechal22/FileScreen/releases
VersionInfoVersion={#AppVersion}
; Installation par utilisateur, sans droits administrateur (comme les versions précédentes)
PrivilegesRequired=lowest
DefaultDirName={autopf}\FileScreen
DefaultGroupName=FileScreen
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\FileScreen.exe
UninstallDisplayName=FileScreen {#AppVersion}
SetupIconFile=..\assets\filescreen.ico
OutputDir=..\dist
OutputBaseFilename=FileScreen_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Ferme FileScreen s'il tourne encore pendant la mise à jour, puis le relance
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Supprime les bibliothèques de l'ancienne version pour éviter les mélanges
; (_internal = ancien build PyInstaller ≤ 2.3, lib = build cx_Freeze ≥ 2.4)
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\lib"

[Files]
Source: "..\dist\FileScreen\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\filescreen.ico"; DestDir: "{app}"; Flags: ignoreversion

[Registry]
; Option « Lancer avec Windows » : la valeur est retirée à la désinstallation
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "FileScreen"; Flags: uninsdeletevalue dontcreatekey

[UninstallDelete]
; ffmpeg téléchargé au premier lancement (static_ffmpeg) — la config utilisateur n'est PAS supprimée
Type: filesandordirs; Name: "{app}\lib"

[Icons]
Name: "{group}\FileScreen"; Filename: "{app}\FileScreen.exe"; IconFilename: "{app}\filescreen.ico"
Name: "{group}\{cm:UninstallProgram,FileScreen}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FileScreen"; Filename: "{app}\FileScreen.exe"; IconFilename: "{app}\filescreen.ico"; Tasks: desktopicon

[Run]
; Relance FileScreen après l'installation (y compris en mise à jour automatique)
Filename: "{app}\FileScreen.exe"; Description: "{cm:LaunchProgram,FileScreen}"; Flags: nowait postinstall
