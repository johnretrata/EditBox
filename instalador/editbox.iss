; Instalador do EditBox (Inno Setup 6). Quem roda isto é o GERAR_VERSOES.bat.
; O nome e a versão vêm de editbox\__init__.py (passados como /DAppName e /DAppVersion).

#ifndef AppName
  #define AppName "EditBox"
#endif
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
; AppId identifica o programa no Windows: NUNCA mude (senão as atualizações viram uma segunda instalação)
AppId={{C362FC8B-CA48-4D81-93D2-FAFCD8AABF83}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=@johnretrata
AppComments=Ferramentas para editores de vídeo. Idealizado por @johnretrata.
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Pergunta se instala para todos (Arquivos de Programas, pede admin) ou só para você (sem admin)
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\versoes
OutputBaseFilename={#AppName}-{#AppVersion}-Instalador
SetupIconFile=..\assets\editbox.ico
UninstallDisplayIcon={app}\{#AppName}.exe
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\build\dist\{#AppName}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LEIA-ME.md"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; versão portátil copiada por cima não pode deixar o app instalado em "modo portátil"
Type: files; Name: "{app}\portatil.txt"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; ; runasoriginaluser: sem isso o app abre como administrador e o Windows bloqueia arrastar arquivos do Explorer para ele
Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallDelete]
; remove o yt-dlp/ffmpeg/rclone que o app baixou (as configurações e os vídeos ficam)
Type: filesandordirs; Name: "{localappdata}\{#AppName}\ferramentas"
