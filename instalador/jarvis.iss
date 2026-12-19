; Instalador do J.A.R.V.I.S. (Inno Setup 6)
; Gerado automaticamente pelo GitHub Actions (.github/workflows/instalador.yml).
; Para gerar no seu PC: instale o Inno Setup 6 e rode
;   iscc /DVersao=1.0.0 instalador\jarvis.iss
;
; O instalador copia o Jarvis e, no final, roda o configurar.ps1, que baixa o Python,
; as bibliotecas, o Ollama e os modelos de IA. Não precisa de administrador.

#ifndef Versao
  #define Versao "1.0.0"
#endif

[Setup]
AppId={{6C1B7E2A-3F4D-4B8E-9A51-4A7E2C9D1F13}
AppName=J.A.R.V.I.S.
AppVersion={#Versao}
AppVerName=J.A.R.V.I.S. {#Versao}
AppPublisher=Alexandre Pereira de Paula
AppPublisherURL=https://github.com/Accelerator13/jarvis
AppSupportURL=https://github.com/Accelerator13/jarvis/issues
DefaultDirName={localappdata}\Programs\Jarvis
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=saida
OutputBaseFilename=Jarvis-Setup-{#Versao}
SetupIconFile=jarvis.ico
UninstallDisplayIcon={app}\jarvis.ico
UninstallDisplayName=J.A.R.V.I.S.
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
ptbr.Requisitos=Antes de continuar:%n%n• Windows 10 ou 11 de 64 bits%n• Uns 15 GB livres (modelos de IA)%n• Internet: no final ele baixa o Python, o Ollama e os modelos (cerca de 8 GB)%n• Recomendado: 16 GB de RAM e placa NVIDIA (sem ela, funciona mais devagar)%n%nTudo roda no seu PC, de graça, sem chave de API.
ptbr.Configurando=Configurando o Python, o Ollama e os modelos de IA (abre uma janela, pode demorar)...
ptbr.TarefaInicio=Iniciar o Jarvis junto com o Windows (escondido na bandeja)
ptbr.TarefaAtalho=Criar atalho na Área de Trabalho
ptbr.AbrirAgora=Abrir o Jarvis agora
ptbr.TarefaAdmin=Permissão total: rodar o Jarvis como administrador (o Windows pergunta uma vez)
ptbr.PermissaoTotal=Configurando a permissão total (confirme na tela do Windows)...

[Tasks]
Name: "atalho"; Description: "{cm:TarefaAtalho}"
Name: "inicio"; Description: "{cm:TarefaInicio}"; Flags: unchecked
Name: "admin"; Description: "{cm:TarefaAdmin}"; Flags: unchecked

[Files]
Source: "..\*"; DestDir: "{app}"; \
  Excludes: "\.git,\.github,\instalador,\.venv,\tests,\.pytest_cache,\pytest.ini,\requirements-dev.txt,__pycache__,*.pyc,*.log,\.env,\env,\docs\*.mp4,\docs\*.gif,\memoria.json,\lembretes.json,\estado.json,\celular.token,\google_*.json,\devices.json,\snapshot.json,\tinytuya.json,\tuya-raw.json,\ultima_organizacao.json,\versao.txt,\modelos,\gestos.json,\voz_dono.json,\push_chave.pem,\push_inscricoes.json,\curriculo.json,\vagas.json,\rotinas.json,\protocolos.json,\estatisticas.json,\treinos.json,\rosto_dono.npy,\contatos.json,\site"; \
  Flags: recursesubdirs ignoreversion createallsubdirs
; As rotinas são editadas pelo usuário: numa atualização, mantém as dele
Source: "..\rotinas.json"; DestDir: "{app}"; Flags: onlyifdoesntexist
Source: "..\protocolos.json"; DestDir: "{app}"; Flags: onlyifdoesntexist
Source: "configurar.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "Jarvis.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "permissao_total.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "jarvis.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\J.A.R.V.I.S."; Filename: "{sys}\wscript.exe"; Parameters: """{app}\Jarvis.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\jarvis.ico"; Comment: "Seu assistente pessoal"
Name: "{userprograms}\J.A.R.V.I.S. (reparar instalação)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\configurar.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\jarvis.ico"
Name: "{userprograms}\J.A.R.V.I.S. (permissão total - ligar ou desligar)"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\permissao_total.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\jarvis.ico"
Name: "{userdesktop}\J.A.R.V.I.S."; Filename: "{sys}\wscript.exe"; Parameters: """{app}\Jarvis.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\jarvis.ico"; Tasks: atalho

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\configurar.ps1"""; WorkingDir: "{app}"; StatusMsg: "{cm:Configurando}"; Flags: waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\permissao_total.ps1"" -Ativar -Silencioso"; WorkingDir: "{app}"; StatusMsg: "{cm:PermissaoTotal}"; Tasks: admin; Flags: runhidden waituntilterminated
Filename: "{sys}\wscript.exe"; Parameters: """{app}\Jarvis.vbs"""; WorkingDir: "{app}"; Description: "{cm:AbrirAgora}"; Flags: postinstall nowait skipifsilent
; Atualização automática (instalador rodando em modo silencioso): reabre o Jarvis sozinho
Filename: "{sys}\wscript.exe"; Parameters: """{app}\Jarvis.vbs"""; WorkingDir: "{app}"; Flags: nowait; Check: WizardSilent

[UninstallRun]
; Remove as tarefas de administrador, se existirem (o Windows pede confirmação)
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\permissao_total.ps1"" -Desativar -Silencioso"; Flags: runhidden waituntilterminated; RunOnceId: "RemoverPermissaoTotal"

[UninstallDelete]
; Apaga só o que o próprio Jarvis gerou para rodar. Seus dados (memória, lembretes,
; .env, chaves) ficam na pasta, para não perder nada sem querer.
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\ferramentas\__pycache__"
Type: filesandordirs; Name: "{app}\voz\__pycache__"
Type: filesandordirs; Name: "{app}\hud\__pycache__"
Type: files; Name: "{userstartup}\Jarvis.vbs"

[Code]
function InitializeSetup(): Boolean;
begin
  Result := True;
  if not WizardSilent() then
    Result := MsgBox(ExpandConstant('{cm:Requisitos}'), mbInformation, MB_OKCANCEL) = IDOK;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Script: String;
begin
  { A versão instalada: o Jarvis usa para saber se existe atualização no GitHub }
  if CurStep = ssPostInstall then
    SaveStringToFile(ExpandConstant('{app}\versao.txt'), '{#Versao}', False);

  { Mesmo formato que o menu da bandeja usa, então "Iniciar com o Windows" continua
    podendo ser ligado e desligado por lá. Passa pelo Jarvis.vbs, que respeita a
    permissão total (abre como administrador, se ela estiver ligada). }
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('inicio') then
  begin
    Script := 'CreateObject("WScript.Shell").Run "wscript.exe ""' + ExpandConstant('{app}') +
              '\Jarvis.vbs"" --bandeja", 0, False' + #13#10;
    SaveStringToFile(ExpandConstant('{userstartup}\Jarvis.vbs'), Script, False);
  end;
end;
