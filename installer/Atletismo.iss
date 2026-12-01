; Script de Inno Setup para generar el instalador de Atletismo (modo PyInstaller --onedir)
; Uso desde línea de comandos:
;   iscc /DMyAppVersion=1.2.0 installer\Atletismo.iss

#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif

#define MyAppName "Atletismo"
#define MyAppPublisher "Atletismo Misiones"
#define MyAppURL "https://github.com/raikot365/athletics"
#define MyAppExeName "Atletismo.exe"

[Setup]
; Identificador único estable para permitir actualizaciones limpias sobre instalaciones previas
AppId={{8E9A3B2D-6C41-4F7A-9B12-5D4E8F1C2A90}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Instalación por usuario (no requiere permisos de administrador para actualizar desde la app)
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
; Cierra automáticamente la aplicación si está en ejecución durante una actualización
CloseApplications=yes
CloseApplicationsFilter=*.exe
RestartApplications=no
OutputDir=..\dist\installer
OutputBaseFilename=Atletismo_Setup_{#MyAppVersion}
SetupIconFile=..\assets\logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Empaqueta todo el directorio generado por PyInstaller --onedir (dist\Atletismo\*)
Source: "..\dist\Atletismo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
