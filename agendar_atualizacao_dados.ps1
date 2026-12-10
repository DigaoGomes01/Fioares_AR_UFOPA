# =============================================================================
# AGENDADOR AUTOMÁTICO DE ATUALIZAÇÃO DA BASE DE DADOS (WINDOWS TASK SCHEDULER)
# Executa a rotina de sincronização e exportação do banco de dados 4x ao dia:
# 06:30, 12:30, 18:30 e 23:30 (com StartWhenAvailable para recuperar se o PC estava desligado)
# =============================================================================
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ScriptDir) { $ScriptDir = $PSScriptRoot }

$TaskName = "AtualizarBancoFioAres"
$PsScript = Join-Path $ScriptDir "atualizar_dados_fioares.ps1"

Write-Host "Configurando agendamento da tarefa '$TaskName' no Windows..." -ForegroundColor Cyan

try {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue | Out-Null

    $argList = "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PsScript`""
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $argList -WorkingDirectory $ScriptDir

    # 4 disparos diários
    $t1 = New-ScheduledTaskTrigger -Daily -At 06:30
    $t2 = New-ScheduledTaskTrigger -Daily -At 12:30
    $t3 = New-ScheduledTaskTrigger -Daily -At 18:30
    $t4 = New-ScheduledTaskTrigger -Daily -At 23:30

    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($t1, $t2, $t3, $t4) -Settings $settings -Force | Out-Null

    Write-Host "[OK] Tarefa Agendada '$TaskName' registrada com sucesso no Windows!" -ForegroundColor Green
    Write-Host "Horários diários de atualização:" -ForegroundColor Yellow
    Write-Host "   - 06:30 | 12:30 | 18:30 | 23:30" -ForegroundColor White
    Write-Host "Se o computador estiver desligado na hora, o Windows executa assim que o PC ligar." -ForegroundColor Gray
} catch {
    Write-Host "[ERRO] Falha ao registrar tarefa: $($_.Exception.Message)" -ForegroundColor Red
}
