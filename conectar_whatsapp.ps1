# =============================================================================
# ASSISTENTE DE TESTE E CONEXAO DO WHATSAPP — REDE FIOARES
# =============================================================================
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigFile = Join-Path $ScriptDir "config_alertas.json"

Clear-Host
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  VERIFICADOR DE CONEXAO WHATSAPP - MONITOR FIOARES" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan

if (-not (Test-Path $ConfigFile)) {
    Write-Host "Arquivo 'config_alertas.json' nao encontrado." -ForegroundColor Red
    return
}

$rawCfg = [System.IO.File]::ReadAllText($ConfigFile, [System.Text.Encoding]::UTF8)
$config = $rawCfg | ConvertFrom-Json

$greenId = "$($config.whatsapp.green_api.id_instance)".Trim()
$greenTok = "$($config.whatsapp.green_api.api_token_instance)".Trim()

if ($greenId -and $greenTok -and $greenId -ne "XXXXXX") {
    Write-Host "Testando status da instancia Green-API..." -ForegroundColor Cyan
    try {
        $statusUrl = "https://api.green-api.com/waInstance$greenId/getStateInstance/$greenTok"
        $statusResp = Invoke-RestMethod -Uri $statusUrl -TimeoutSec 10
        Write-Host "Estado da Instancia: $($statusResp.stateInstance)" -ForegroundColor Green

        if ($statusResp.stateInstance -eq "authorized") {
            Write-Host "Instancia AUTORIZADA e conectada ao WhatsApp com sucesso!" -ForegroundColor Green
            Write-Host "Enviando mensagem de teste..." -ForegroundColor Cyan
            & "$ScriptDir\enviar_alerta.ps1" -Titulo "TESTE CONEXAO WHATSAPP" -Mensagem "Conexao com WhatsApp realizada com sucesso! Os alertas de falha do sensor chegarao aqui." -Tipo TESTE
        } else {
            Write-Host "A instancia esta no estado '$($statusResp.stateInstance)'. Escaneie o QR Code no console Green-API." -ForegroundColor Yellow
        }
    } catch {
        Write-Host "Erro ao consultar Green-API: $($_.Exception.Message)" -ForegroundColor Red
    }
} else {
    Write-Host "Nenhuma credencial Green-API configurada ainda em config_alertas.json." -ForegroundColor Yellow
    Write-Host "Siga o passo a passo para conectar em 2 minutos via QR Code." -ForegroundColor White
}
