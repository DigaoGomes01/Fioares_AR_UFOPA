# =============================================================================
# DETECTOR AUTOMATICO DE CHAT ID DO TELEGRAM
# =============================================================================
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigFile = Join-Path $ScriptDir "config_alertas.json"
$config = Get-Content -Path $ConfigFile -Raw -Encoding UTF8 | ConvertFrom-Json
$token = $config.telegram.bot_token

Clear-Host
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host " [TELEGRAM] CONECTANDO BOT - FIOARES SANTAREM" -ForegroundColor Green
Write-Host " Link do Bot: https://t.me/Fioares_santarem_bot" -ForegroundColor Yellow
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host "Abra o Telegram e envie /start para o bot: https://t.me/Fioares_santarem_bot" -ForegroundColor White
Write-Host "Aguardando mensagem..." -ForegroundColor DarkGray

$found = $false
for ($i = 1; $i -le 60; $i++) {
    try {
        $res = Invoke-RestMethod -Uri "https://api.telegram.org/bot$token/getUpdates" -TimeoutSec 10
        if ($res.ok -and $res.result.Count -gt 0) {
            $newChats = @()
            foreach ($u in $res.result) {
                if ($u.message -and $u.message.chat) {
                    $cId = "$($u.message.chat.id)"
                    if ($newChats -notcontains $cId) {
                        $newChats += $cId
                        $nome = if ($u.message.chat.title) { $u.message.chat.title } else { "$($u.message.chat.first_name) $($u.message.chat.last_name)" }
                        Write-Host "CONEXAO DETECTADA!" -ForegroundColor Green
                        Write-Host "   Nome/Grupo: $nome" -ForegroundColor White
                        Write-Host "   Chat ID:    $cId" -ForegroundColor Yellow
                    }
                }
            }

            if ($newChats.Count -gt 0) {
                $existing = @($config.telegram.chat_ids)
                foreach ($id in $newChats) {
                    if ($existing -notcontains $id) { $existing += $id }
                }
                $config.telegram.chat_ids = $existing
                $config.telegram.ativo = $true
                $config | ConvertTo-Json -Depth 5 | Set-Content -Path $ConfigFile -Encoding UTF8
                Write-Host "Configuracao salva em: $ConfigFile" -ForegroundColor Green

                # Dispara teste
                Write-Host "Enviando mensagem de teste de boas-vindas..." -ForegroundColor Cyan
                $alertaScript = Join-Path $ScriptDir "enviar_alerta.ps1"
                $msgTeste = "Parabens! Este canal agora esta conectado ao Monitor 24h da Estacao Ufopa. Sempre que o sensor de MP2,5 registrar erro (99999) ou o equipamento parar de transmitir, o alerta chegara aqui na hora!"
                & powershell -ExecutionPolicy Bypass -File $alertaScript -Titulo "Bot FioAres Santarem Ativado!" -Mensagem $msgTeste -Tipo "TESTE"

                $found = $true
                break
            }
        }
    } catch {
        Write-Host "Aguardando... ($_)" -ForegroundColor DarkGray
    }

    Start-Sleep -Seconds 2
}

if (-not $found) {
    Write-Host "Nenhuma mensagem recebida nos ultimos 120 segundos. Execute novamente assim que mandar mensagem no Telegram!" -ForegroundColor Yellow
}
Write-Host "=========================================================================" -ForegroundColor Cyan
