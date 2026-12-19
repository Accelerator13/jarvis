# Configuração do J.A.R.V.I.S. (roda sozinho no fim do instalador).
# Pode rodar de novo a qualquer momento para reparar a instalação:
#   botão direito em configurar.ps1 > Executar com o PowerShell
#
# 1. Python 3.12 (instala pelo winget se não tiver)
# 2. Ambiente virtual (.venv) com as bibliotecas do requirements.txt
# 3. Ollama + os modelos de IA locais (qwen3:8b e qwen3-vl:4b)
# 4. Arquivo .env com o seu nome e cidade

$ErrorActionPreference = "Continue"   # erros de programas externos são checados pelo $LASTEXITCODE
$ProgressPreference = "SilentlyContinue"
$Pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Pasta
$Host.UI.RawUI.WindowTitle = "J.A.R.V.I.S. - configuração"

function Titulo($texto) {
    Write-Host ""
    Write-Host "==> $texto" -ForegroundColor Cyan
}

function Falhar($texto) {
    Write-Host ""
    Write-Host "ERRO: $texto" -ForegroundColor Red
    Write-Host "Depois de resolver, rode de novo: botão direito em configurar.ps1 > Executar com o PowerShell"
    Read-Host "Aperte Enter para fechar"
    exit 1
}

function Tem-Winget { [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Atualizar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "Machine")
}

Write-Host ""
Write-Host "   J.A.R.V.I.S.  -  Just A Rather Very Intelligent System" -ForegroundColor Cyan
Write-Host "   Configurando tudo. Na primeira vez são uns 8 GB de download" -ForegroundColor Gray
Write-Host "   (modelos de IA), então pode ir pegar um café." -ForegroundColor Gray

# ---------------------------------------------------------------- 1. Python
Titulo "Procurando o Python 3.12"
function Achar-Python {
    $candidatos = @(
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:ProgramFiles\Python312\python.exe"
    )
    foreach ($c in $candidatos) { if (Test-Path $c) { return $c } }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $saida = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $saida) { return $saida.Trim() }
    }
    return $null
}

$Python = Achar-Python
if (-not $Python) {
    if (-not (Tem-Winget)) {
        Falhar "Não achei o Python 3.12 nem o winget. Instale o Python 3.12 em python.org (marque 'Add to PATH')."
    }
    Write-Host "Instalando o Python 3.12 (winget)..."
    winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
    Atualizar-Path
    $Python = Achar-Python
    if (-not $Python) { Falhar "O Python foi instalado, mas não achei o python.exe. Reinicie o PC e rode de novo." }
}
Write-Host "Python: $Python" -ForegroundColor Green

# ---------------------------------------------------------------- 2. .venv
Titulo "Preparando o ambiente do Jarvis (.venv)"
$VenvPython = Join-Path $Pasta ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { Falhar "Não consegui criar o ambiente virtual." }
}
& $VenvPython -m pip install --upgrade pip --quiet --disable-pip-version-check

# Sem placa NVIDIA, as bibliotecas CUDA (1,5 GB) não servem: o Whisper roda no processador.
$TemNvidia = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
$Requisitos = Join-Path $Pasta "requirements.txt"
if (-not $TemNvidia) {
    Write-Host "Sem placa NVIDIA: o reconhecimento de voz vai rodar no processador (modelo menor)." -ForegroundColor Yellow
    $Requisitos = Join-Path $env:TEMP "jarvis_requirements_cpu.txt"
    Get-Content (Join-Path $Pasta "requirements.txt") |
        Where-Object { $_ -notmatch "^nvidia-" } |
        Set-Content $Requisitos -Encoding UTF8
}
Write-Host "Instalando as bibliotecas (alguns minutos)..."
& $VenvPython -m pip install -r $Requisitos --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { Falhar "A instalação das bibliotecas falhou (veja a mensagem acima). Confira a internet." }
Write-Host "Bibliotecas prontas." -ForegroundColor Green

# ---------------------------------------------------------------- 3. Ollama
Titulo "Preparando o Ollama (a IA local, de graça)"
function Achar-Ollama {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $padrao = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (Test-Path $padrao) { return $padrao }
    return $null
}

$Ollama = Achar-Ollama
if (-not $Ollama) {
    if (-not (Tem-Winget)) { Falhar "Não achei o Ollama. Instale em ollama.com e rode de novo." }
    Write-Host "Instalando o Ollama (winget)..."
    winget install -e --id Ollama.Ollama --silent --accept-package-agreements --accept-source-agreements | Out-Host
    Atualizar-Path
    $Ollama = Achar-Ollama
    if (-not $Ollama) { Falhar "O Ollama foi instalado, mas não achei o ollama.exe. Reinicie o PC e rode de novo." }
}

function Ollama-Ativo {
    try { Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null; return $true }
    catch { return $false }
}
if (-not (Ollama-Ativo)) {
    Start-Process -FilePath $Ollama -ArgumentList "serve" -WindowStyle Hidden
    for ($i = 0; $i -lt 30 -and -not (Ollama-Ativo); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Ollama-Ativo)) { Falhar "O Ollama não respondeu. Abra o Ollama pelo Menu Iniciar e rode de novo." }
}

foreach ($modelo in @("qwen3:8b", "qwen3-vl:4b")) {
    $lista = & $Ollama list 2>$null | Out-String
    if ($lista -match [regex]::Escape($modelo)) {
        Write-Host "Modelo $modelo já está baixado." -ForegroundColor Green
        continue
    }
    Write-Host "Baixando o modelo $modelo..."
    & $Ollama pull $modelo
    if ($LASTEXITCODE -ne 0) { Falhar "Não consegui baixar o modelo $modelo." }
}

# ---------------------------------------------------------------- 4. .env
Titulo "Personalizando"
$ArquivoEnv = Join-Path $Pasta ".env"
if (-not (Test-Path $ArquivoEnv)) {
    $nome = Read-Host "Como o Jarvis deve te chamar? (Enter = senhor)"
    if (-not $nome) { $nome = "senhor" }
    # Sugere a cidade pela internet (aproximada); o usuário confirma com Enter ou digita outra
    $sugestao = "São Paulo"
    try {
        $local = Invoke-RestMethod "http://ip-api.com/json/?lang=pt-BR&fields=status,city" -TimeoutSec 5
        if ($local.status -eq "success" -and $local.city) { $sugestao = $local.city }
    } catch { }
    $cidade = Read-Host "Sua cidade, para o clima (Enter = $sugestao)"
    if (-not $cidade) { $cidade = $sugestao }
    $linhas = Get-Content (Join-Path $Pasta ".env.example") -Encoding UTF8 | ForEach-Object {
        if ($_ -match "^JARVIS_USUARIO=") { "JARVIS_USUARIO=$nome" }
        elseif ($_ -match "^JARVIS_CIDADE=") { "JARVIS_CIDADE=$cidade" }
        else { $_ }
    }
    # UTF-8 sem BOM (o python-dotenv lê assim)
    [IO.File]::WriteAllLines($ArquivoEnv, $linhas, (New-Object Text.UTF8Encoding $false))
    Write-Host "Configuração salva no .env (dá para editar depois no Bloco de Notas)." -ForegroundColor Green
} else {
    Write-Host "Já existe um .env: mantive as suas configurações." -ForegroundColor Green
}

Write-Host ""
Write-Host "Tudo pronto! Abra o Jarvis pelo atalho na Área de Trabalho ou no Menu Iniciar" -ForegroundColor Cyan
Write-Host "e diga: ""Jarvis, que horas são?""" -ForegroundColor Cyan
Write-Host ""
Start-Sleep -Seconds 3
