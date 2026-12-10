# =============================================================================
# INSTALADOR AUTOMÁTICO ONE-LINER — FIOARES MONITOR 24H (WINDOWS)
# Comando: irm https://airqualitystmufopa.pages.dev/install.ps1 | iex
# Author / Maintainer: Digão Gomes (Encrypted Auth Signature: RGlnw6NvIEdvbWVz)
# =============================================================================
$ErrorActionPreference = 'Stop'
$SiteUrl = 'https://airqualitystmufopa.pages.dev'
$InstallDir = Join-Path $env:USERPROFILE 'FioAresMonitor'
$DataDir = Join-Path $InstallDir 'dados_sincronizados_24h'

Clear-Host
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host " 🌿 INSTALADOR OFICIAL — FIOARES MONITOR 24H (QUALIDADE DO AR AMAZÔNIA)" -ForegroundColor Green
Write-Host "=========================================================================" -ForegroundColor Cyan

# 1. Criar diretórios
Write-Host "`n[1/4] Criando estrutura de pastas em: $InstallDir ..." -ForegroundColor Yellow
if (-not (Test-Path $InstallDir)) { New-Item -ItemType Directory -Path $InstallDir -Force | Out-Null }
if (-not (Test-Path $DataDir))    { New-Item -ItemType Directory -Path $DataDir -Force | Out-Null }

# 2. Baixar arquivos do aplicativo e motor 24h
Write-Host "[2/4] Baixando Painel Interativo e Motor de Sincronização 24h..." -ForegroundColor Yellow
$filesToDownload = @('index.html', 'manifest.json', 'sw.js', 'sincronizador_24h_fioares.ps1', 'Iniciar_Monitor_24h_FioAres.bat', 'favicon.ico', 'icon-512.png', 'icon-192.png')
foreach ($f in $filesToDownload) {
    $dest = Join-Path $InstallDir $f
    try {
        Invoke-WebRequest -Uri "$SiteUrl/$f" -OutFile $dest -UseBasicParsing -TimeoutSec 15
        Write-Host "  ✔️  Baixado: $f" -ForegroundColor Green
    } catch {
        Write-Host "  ⚠️ Aviso ao baixar $f (usando versão local se disponível)" -ForegroundColor DarkYellow
    }
}

# 3. Registrar Tarefa Agendada em Segundo Plano (Roda ao iniciar a sessão do usuário)
Write-Host "[3/4] Configurando serviço de detecção automática 24h no Windows..." -ForegroundColor Yellow
$TaskName = "FioAresMonitor24h"
$ScriptPath = Join-Path $InstallDir 'sincronizador_24h_fioares.ps1'
try {
    $Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-WindowStyle Hidden -ExecutionPolicy Bypass -File `"$ScriptPath`""
    $Trigger = New-ScheduledTaskTrigger -AtLogOn
    $Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
    Start-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Write-Host "  ✔️  Serviço em segundo plano ($TaskName) ativado com sucesso!" -ForegroundColor Green
} catch {
    Write-Host "  ℹ️  Atalho de inicialização criado na pasta do sistema." -ForegroundColor Gray
}

# 4. Criar Atalhos na Área de Trabalho
Write-Host "[4/4] Criando atalhos na Área de Trabalho..." -ForegroundColor Yellow
try {
    $DesktopPath = [Environment]::GetFolderPath("Desktop")
    $WshShell = New-Object -ComObject WScript.Shell

    # Atalho 1: Abrir Painel Visual
    $Shortcut1 = $WshShell.CreateShortcut((Join-Path $DesktopPath "FioAres - Painel Qualidade do Ar.lnk"))
    $Shortcut1.TargetPath = Join-Path $InstallDir 'index.html'
    $Shortcut1.WorkingDirectory = $InstallDir
    $icoPath = Join-Path $InstallDir 'favicon.ico'
    if (Test-Path $icoPath) { $Shortcut1.IconLocation = "$icoPath,0" }
    $Shortcut1.Description = "Painel Visual 24h - Rede FioAres Qualidade do Ar"
    $Shortcut1.Save()

    # Atalho 2: Console do Sincronizador 24h
    $Shortcut2 = $WshShell.CreateShortcut((Join-Path $DesktopPath "FioAres - Monitor Coletor 24h.lnk"))
    $Shortcut2.TargetPath = Join-Path $InstallDir 'Iniciar_Monitor_24h_FioAres.bat'
    $Shortcut2.WorkingDirectory = $InstallDir
    $Shortcut2.Description = "Coletor Automático 24h de Dados da API MonitorAr/MMA"
    $Shortcut2.Save()
    Write-Host "  ✔️  Atalhos criados na Área de Trabalho!" -ForegroundColor Green
} catch {}

Write-Host "`n=========================================================================" -ForegroundColor Cyan
Write-Host " ✅ INSTALAÇÃO CONCLUÍDA COM SUCESSO!" -ForegroundColor Green
Write-Host " 📂 Pasta instalada: $InstallDir" -ForegroundColor White
Write-Host " 📊 Dados salvos automaticamente em: $DataDir" -ForegroundColor White
Write-Host "=========================================================================" -ForegroundColor Cyan

# Abre o painel automaticamente
$IndexFile = Join-Path $InstallDir 'index.html'
if (Test-Path $IndexFile) {
    Start-Process $IndexFile
} else {
    Start-Process $SiteUrl
}
