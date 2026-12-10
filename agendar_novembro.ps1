# =============================================================================
# AGENDADOR DO BOLETIM DA QUALIDADE DO AR - SANTARÉM (PA)
# Agendamento Diário às 00:05 no Agendador de Tarefas do Windows
# Vigência: Novembro de 2026 até 02/12/2026
# =============================================================================

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$TaskName = "BoletimSantaremNovembro2026"
$PythonScript = Join-Path $ScriptDir "gerar_boletins_novembro.py"

Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "  CONFIGURANDO AGENDAMENTO AUTOMÁTICO: $TaskName" -ForegroundColor Cyan
Write-Host "====================================================================" -ForegroundColor Cyan

# Localiza o executável do Python
$PythonExe = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $PythonExe) {
    $PythonExe = (Get-Command py.exe -ErrorAction SilentlyContinue).Source
}
if (-not $PythonExe) {
    $PythonExe = "python.exe"
}

Write-Host "[INFO] Interpretador Python detectado: $PythonExe" -ForegroundColor Yellow
Write-Host "[INFO] Script de automação: $PythonScript" -ForegroundColor Yellow
Write-Host "[INFO] Pasta de trabalho: $ScriptDir" -ForegroundColor Yellow

try {
    # Remove agendamento anterior caso já exista
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
    
    # Ação: Executar Python com o script gerar_boletim_gemini.py
    $argList = "`"$PythonScript`""
    $action = New-ScheduledTaskAction -Execute $PythonExe -Argument $argList -WorkingDirectory $ScriptDir
    
    # Disparo Diário às 00:05
    $trigger = New-ScheduledTaskTrigger -Daily -At "00:05"
    
    # Trava final do agendamento até 02/12/2026 (vigência exclusiva para Novembro/2026)
    $trigger.EndBoundary = "2026-12-02T23:59:59"
    
    # Configurações de resiliência (executa assim que possível se o PC estiver desligado na hora)
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    
    # Registra no Agendador de Tarefas do Windows
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings -Description "Automação diária do Boletim de Qualidade do Ar de Santarém (PA) para Novembro de 2026 desenhando sobre template_fundo.png." -Force | Out-Null
    
    Write-Host ""
    Write-Host "[SUCESSO] Tarefa agendada com sucesso no Windows!" -ForegroundColor Green
    Write-Host "--------------------------------------------------------------------" -ForegroundColor Gray
    Write-Host "  Nome da Tarefa:  $TaskName" -ForegroundColor White
    Write-Host "  Horário Diário:  00:05 da madrugada" -ForegroundColor White
    Write-Host "  Validade Final:  Até 02/12/2026 às 23:59" -ForegroundColor White
    Write-Host "  Ação Executada:  $PythonExe $PythonScript" -ForegroundColor White
    Write-Host "--------------------------------------------------------------------" -ForegroundColor Gray
    Write-Host "Para executar manualmente agora e testar:" -ForegroundColor Yellow
    Write-Host "  Start-ScheduledTask -TaskName '$TaskName'" -ForegroundColor Cyan
    Write-Host "Ou diretamente no terminal:" -ForegroundColor Yellow
    Write-Host "  python gerar_boletins_novembro.py" -ForegroundColor Cyan
} catch {
    Write-Host "[ERRO] Falha ao configurar a tarefa agendada: $($_.Exception.Message)" -ForegroundColor Red
}
