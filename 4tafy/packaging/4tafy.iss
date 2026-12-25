; Installateur Windows de 4tafy (Inno Setup 6 : https://jrsoftware.org/isinfo.php)
; Ne pas compiler à la main : packaging/build_exe.bat le fait (avec le bon numéro de version).
; Installation PAR UTILISATEUR (pas besoin d'être administrateur), dans %LOCALAPPDATA%\Programs\4tafy.
; Les musiques, playlists et réglages (dossier ~/4tafy) ne sont jamais touchés, même à la désinstallation.

#ifndef AppVersion
  #define AppVersion "0.00"
#endif

[Setup]
#ifdef TestBuild
; installateur de TEST (packaging/test_installer.py) : autre identifiant, aucune trace dans Windows
AppId={{5E0C7B42-1D3A-4F6E-9C2B-7A4F7E57AF00}
AppName=4tafy-test
OutputBaseFilename=4tafy-test-Setup-{#AppVersion}
Uninstallable=no
CreateUninstallRegKey=no
#else
AppId={{DC10A4CF-04BB-4EBE-8047-8BDF23AFA2F1}
AppName=4tafy
OutputBaseFilename=4tafy-Setup-{#AppVersion}
UninstallDisplayIcon={app}\4tafy.exe
UninstallDisplayName=4tafy
#endif
AppVersion={#AppVersion}
AppVerName=4tafy {#AppVersion}
AppPublisher=4tafy
AppPublisherURL=https://github.com/1fame-lgtm/4tafy
AppSupportURL=https://github.com/1fame-lgtm/4tafy/issues
VersionInfoVersion={#AppVersion}
VersionInfoProductName=4tafy
VersionInfoProductVersion={#AppVersion}
VersionInfoCompany=4tafy
VersionInfoDescription=Installateur de 4tafy
DefaultDirName={localappdata}\Programs\4tafy
DefaultGroupName=4tafy
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
SetupIconFile=4tafy.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

; Mise à jour = on copie les fichiers de la nouvelle version PAR-DESSUS l'ancienne : les fichiers sont ajoutés ou
; remplacés, JAMAIS supprimés (pas de section [InstallDelete]).

[Files]
Source: "dist\4tafy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

#ifndef TestBuild
[Icons]
; AppUserModelID = celui de 4tafy (app.py) : Windows affiche alors « 4tafy » et son icône dans le panneau multimédia
Name: "{autoprograms}\4tafy"; Filename: "{app}\4tafy.exe"; AppUserModelID: "4tafy.player"
Name: "{autodesktop}\4tafy"; Filename: "{app}\4tafy.exe"; Tasks: desktopicon; AppUserModelID: "4tafy.player"
#endif

[Run]
; à la fin : case « Lancer 4tafy » quand on installe à la main ; en mise à jour silencieuse depuis l'appli, 4tafy
; n'est relancé que si l'appli l'a demandé (/relaunch=1), pas quand la mise à jour se fait à la fermeture.
Filename: "{app}\4tafy.exe"; Description: "{cm:LaunchProgram,4tafy}"; Flags: nowait postinstall; Check: ShouldLaunch

[Code]
function ShouldLaunch(): Boolean;
begin
  Result := (not WizardSilent()) or (ExpandConstant('{param:relaunch|0}') = '1');
end;
