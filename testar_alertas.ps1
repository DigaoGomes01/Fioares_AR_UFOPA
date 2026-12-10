# =============================================================================
# TESTE RAPIDO DO SISTEMA DE ALERTAS (WHATSAPP & E-MAIL)
# =============================================================================
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$AlertaScript = Join-Path $ScriptDir "enviar_alerta.ps1"

Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host " [TESTE] DISPARO DE ALERTAS - MONITOR FIOARES 24H" -ForegroundColor Green
Write-Host "=========================================================================" -ForegroundColor Cyan

$msg = "Este e um disparo de teste para confirmar que o canal de notificacao esta funcionando 100%! Quando o sensor de Santarem acusar erro (99999) ou a estacao cair, voce recebera um aviso exatamente neste formato."

& powershell -ExecutionPolicy Bypass -File $AlertaScript -Titulo "Teste do Sistema de Alerta FioAres" -Mensagem $msg -Tipo "TESTE"

Write-Host "=========================================================================" -ForegroundColor Cyan
