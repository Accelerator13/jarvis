# Permissão total: faz o Jarvis rodar como ADMINISTRADOR, sem a tela do UAC a cada vez.
#
#   Ligar:    botão direito > Executar com o PowerShell   (ou: permissao_total.ps1 -Ativar)
#   Desligar: permissao_total.ps1 -Desativar
#
# Como funciona: cria duas tarefas no Agendador de Tarefas do Windows, "Jarvis" e
# "Jarvis (bandeja)", com "executar com privilégios mais altos". O atalho do Jarvis (Jarvis.vbs)
# vê que elas existem e abre o Jarvis por elas. O Windows pergunta UMA vez (agora), não a cada uso.
#
# Atenção: como administrador, o Jarvis consegue mexer em qualquer coisa do PC, inclusive em
# janelas e programas que rodam como administrador. As ações perigosas continuam pedindo "sim".

param(
    [switch]$Ativar,
    [switch]$Desativar,
    [string]$Usuario = "$env:USERDOMAIN\$env:USERNAME",
    [switch]$Silencioso
)

$Pasta = Split-Path -Parent $MyInvocation.MyCommand.Path
$Tarefas = @("Jarvis", "Jarvis (bandeja)")

function Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Existe($nome) {
    return [bool](Get-ScheduledTask -TaskName $nome -ErrorAction SilentlyContinue)
}

if (-not $Ativar -and -not $Desativar) {
    $resposta = Read-Host "Dar permissão total (administrador) ao Jarvis? [S]im / [N]ão / [R]emover"
    switch -Regex ($resposta) {
        "^[sS]" { $Ativar = $true }
        "^[rR]" { $Desativar = $true }
        default { exit 0 }
    }
}

if ($Desativar -and -not ($Tarefas | Where-Object { Existe $_ })) {
    if (-not $Silencioso) { Write-Host "A permissão total já está desligada." }
    exit 0
}

# Já está ligada e apontando para esta pasta (ex.: numa atualização): não pergunta de novo
if ($Ativar -and -not ($Tarefas | Where-Object { -not (Existe $_) })) {
    $atual = (Get-ScheduledTask -TaskName "Jarvis").Actions | Select-Object -First 1
    if ($atual.Arguments -like "*$Pasta\Jarvis.vbs*") {
        if (-not $Silencioso) { Write-Host "A permissão total já está ligada." -ForegroundColor Green }
        exit 0
    }
}

# Precisa ser administrador para criar/remover as tarefas: pede ao Windows (UAC) uma vez
if (-not (Admin)) {
    $acao = if ($Ativar) { "-Ativar" } else { "-Desativar" }
    $argumentos = "-NoProfile -ExecutionPolicy Bypass -File `"$($MyInvocation.MyCommand.Path)`" $acao -Usuario `"$Usuario`""
    if ($Silencioso) { $argumentos += " -Silencioso" }
    try {
        $p = Start-Process powershell.exe -Verb RunAs -ArgumentList $argumentos -Wait -PassThru -WindowStyle Hidden
        exit $p.ExitCode
    } catch {
        Write-Host "O Windows não deu a permissão (o pedido foi recusado)." -ForegroundColor Yellow
        if (-not $Silencioso) { Read-Host "Aperte Enter para fechar" }
        exit 1
    }
}

if ($Desativar) {
    foreach ($t in $Tarefas) {
        if (Existe $t) { Unregister-ScheduledTask -TaskName $t -Confirm:$false }
    }
    if (-not $Silencioso) {
        Write-Host "Permissão total desligada. O Jarvis volta a rodar como usuário normal." -ForegroundColor Green
        Read-Host "Aperte Enter para fechar"
    }
    exit 0
}

$Vbs = Join-Path $Pasta "Jarvis.vbs"
if (-not (Test-Path $Vbs)) {
    Write-Host "Não achei o Jarvis.vbs nesta pasta." -ForegroundColor Red
    exit 1
}

$principal = New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Highest
# Sem limite de tempo (o padrão do Windows mata a tarefa depois de 3 dias) e roda na bateria também
$config = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$acoes = @{
    "Jarvis"           = "`"$Vbs`" --direto"
    "Jarvis (bandeja)" = "`"$Vbs`" --direto --bandeja"
}
foreach ($t in $Tarefas) {
    $acao = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\wscript.exe" -Argument $acoes[$t] -WorkingDirectory $Pasta
    Register-ScheduledTask -TaskName $t -Action $acao -Principal $principal -Settings $config `
        -Description "Abre o J.A.R.V.I.S. como administrador (permissão total)." -Force | Out-Null
}

if (-not $Silencioso) {
    Write-Host "Pronto! A partir de agora o Jarvis abre como administrador, sem perguntar." -ForegroundColor Green
    Write-Host "Feche o Jarvis (se estiver aberto) e abra de novo pelo atalho."
    Read-Host "Aperte Enter para fechar"
}
exit 0
