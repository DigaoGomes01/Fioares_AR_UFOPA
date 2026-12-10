# =============================================================================
# AGENDADOR AUTOMÁTICO DO BOLETIM DE 8 EM 8 HORAS
# Cria a Tarefa Agendada no Windows para rodar às 07:00, 15:00 e 23:00
# =============================================================================
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$TaskName = "BoletimFioAresSantarem8h"
$PsScript = Join-Path $ScriptDir "gerar_boletim_8h.ps1"

Write-Host "Configurando agendamento da tarefa '$TaskName'..." -ForegroundColor Cyan

try {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
    
    $argList = "-ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PsScript`""
    $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $argList -WorkingDirectory $ScriptDir
    
    # Disparos às 07:00, 15:00 e 23:00 diariamente
    $t1 = New-ScheduledTaskTrigger -Daily -At 07:00
    $t2 = New-ScheduledTaskTrigger -Daily -At 15:00
    $t3 = New-ScheduledTaskTrigger -Daily -At 23:00
    
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger @($t1, $t2, $t3) -Settings $settings -Force | Out-Null
    
    Write-Host "[OK] Tarefa Agendada registrada com sucesso no Windows!" -ForegroundColor Green
    Write-Host "Horários diários de envio para o seu WhatsApp:" -ForegroundColor Yellow
    Write-Host "   - 🌅 Manhã:  07:00" -ForegroundColor White
    Write-Host "   - ☀️ Tarde:  15:00" -ForegroundColor White
    Write-Host "   - 🌙 Noite:  23:00" -ForegroundColor White
    Write-Host "Status atual da tarefa: Registrada e Pronta." -ForegroundColor Green
} catch {
    Write-Host "[ERRO] Falha ao agendar tarefa: $($_.Exception.Message)" -ForegroundColor Red
}
