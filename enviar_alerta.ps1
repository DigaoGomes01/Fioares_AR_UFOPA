# =============================================================================
# MOTOR DE DISPARO DE ALERTAS (WHATSAPP, TELEGRAM & E-MAIL) — REDE FIOARES
# =============================================================================
param(
    [Parameter(Mandatory=$false)][string]$Titulo = "Alerta FioAres Santarem",
    [Parameter(Mandatory=$false)][string]$Mensagem = "Falha detectada no monitoramento.",
    [Parameter(Mandatory=$false)][ValidateSet('ERRO', 'RECUPERADO', 'TESTE', 'COMUNICADO', 'AVISO')][string]$Tipo = "ERRO"
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ConfigFile = Join-Path $ScriptDir "config_alertas.json"

if (-not (Test-Path $ConfigFile)) {
    Write-Host "Arquivo de configuracao '$ConfigFile' nao encontrado." -ForegroundColor Yellow
    return
}

try {
    $rawCfg = [System.IO.File]::ReadAllText($ConfigFile, [System.Text.Encoding]::UTF8)
    $config = $rawCfg | ConvertFrom-Json
} catch {
    Write-Host "Erro ao ler '$ConfigFile': $($_.Exception.Message)" -ForegroundColor Red
    return
}

$nowStr = (Get-Date).ToString("dd/MM/yyyy HH:mm:ss")
$prefixo = if ($Tipo -eq 'RECUPERADO') { "[RECUPERADO]" } elseif ($Tipo -eq 'TESTE') { "[TESTE]" } elseif ($Tipo -eq 'COMUNICADO' -or $Tipo -eq 'AVISO') { "[COMUNICADO OFICIAL]" } else { "[ALERTA URGENTE]" }

# -----------------------------------------------------------------------------
# 1. DISPARO VIA WHATSAPP (GREEN-API OU CALLMEBOT)
# -----------------------------------------------------------------------------
if ($config.whatsapp -and $config.whatsapp.ativo) {
    Write-Host "Enviando alertas por WhatsApp..." -ForegroundColor Cyan

    # Opcao A: Green-API (QR Code / Instancia propria gratuita)
    if ($config.whatsapp.green_api -and $config.whatsapp.green_api.id_instance -and $config.whatsapp.green_api.api_token_instance) {
        $idInst = "$($config.whatsapp.green_api.id_instance)".Trim()
        $tokInst = "$($config.whatsapp.green_api.api_token_instance)".Trim()

        if ($idInst -and $tokInst -and $idInst -ne "XXXXXX") {
            $wppText = "$prefixo *$Titulo*`n`n$Mensagem`n`nData/Hora: $nowStr`nPainel: https://airqualitystmufopa.pages.dev/"
            $apiUrl = "https://api.green-api.com/waInstance$idInst/sendMessage/$tokInst"

            $destinatariosAlvo = @()
            if ($config.whatsapp.green_api.grupo_chat_id -and "$($config.whatsapp.green_api.grupo_chat_id)".Trim() -ne "") {
                $destinatariosAlvo += "$($config.whatsapp.green_api.grupo_chat_id)".Trim()
            }
            if ($config.whatsapp.green_api.destinatarios) {
                foreach ($d in $config.whatsapp.green_api.destinatarios) {
                    if ($d -and $d -notlike "*XXXX*" -and ($destinatariosAlvo -notcontains "$d".Trim())) {
                        $destinatariosAlvo += "$d".Trim()
                    }
                }
            }

            foreach ($chatId in $destinatariosAlvo) {
                $cleanChat = "$chatId".Trim()
                if ($cleanChat -notmatch '@') {
                    $cleanChat = "$cleanChat@c.us"
                }

                $payloadObj = @{
                    chatId = $cleanChat
                    message = $wppText
                }
                $payloadJson = $payloadObj | ConvertTo-Json

                try {
                    $r = Invoke-RestMethod -Uri $apiUrl -Method Post -Body $payloadJson -ContentType "application/json" -TimeoutSec 15
                    Write-Host "   WhatsApp (Green-API) entregue para: $cleanChat" -ForegroundColor Green
                } catch {
                    Write-Host "   Falha ao enviar WhatsApp Green-API para ${cleanChat}: $($_.Exception.Message)" -ForegroundColor Red
                }
            }
        } else {
            Write-Host "   WhatsApp (Green-API): id_instance ou api_token pendente em config_alertas.json." -ForegroundColor DarkYellow
        }
    }

    # Opcao B: CallMeBot
    if ($config.whatsapp.callmebot -and $config.whatsapp.callmebot.destinatarios) {
        foreach ($dest in $config.whatsapp.callmebot.destinatarios) {
            if (-not $dest.telefone -or -not $dest.apikey -or $dest.apikey -eq "XXXXXX" -or $dest.telefone -like "*XXXX*") {
                continue
            }

            $wppText = "$prefixo *$Titulo*`n`n$Mensagem`n`nData/Hora: $nowStr`nPainel: https://airqualitystmufopa.pages.dev/"
            $encText = [System.Uri]::EscapeDataString($wppText)
            $tel = $dest.telefone
            $key = $dest.apikey
            $url = "https://api.callmebot.com/whatsapp.php?phone=$tel&text=$encText&apikey=$key"

            try {
                $resp = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 15
                Write-Host "   WhatsApp (CallMeBot) entregue para $($dest.nome) ($tel)" -ForegroundColor Green
            } catch {
                Write-Host "   Falha ao enviar WhatsApp CallMeBot para $($dest.nome): $($_.Exception.Message)" -ForegroundColor Red
            }
        }
    }
}

# -----------------------------------------------------------------------------
# 2. DISPARO VIA TELEGRAM
# -----------------------------------------------------------------------------
if ($config.telegram -and $config.telegram.ativo -and $config.telegram.bot_token) {
    $token = $config.telegram.bot_token
    $chatIds = $config.telegram.chat_ids
    if ($chatIds -and $chatIds.Count -gt 0) {
        Write-Host "Enviando alertas por Telegram..." -ForegroundColor Cyan
        $telegramText = "$prefixo *$Titulo*`n`n$Mensagem`n`nData/Hora: $nowStr`nPainel: https://airqualitystmufopa.pages.dev/"
        $encText = [System.Uri]::EscapeDataString($telegramText)

        foreach ($chatId in $chatIds) {
            $url = "https://api.telegram.org/bot$token/sendMessage?chat_id=$chatId&text=$encText&parse_mode=Markdown"
            try {
                $r = Invoke-RestMethod -Uri $url -TimeoutSec 15
                Write-Host "   Telegram entregue para o Chat ID: $chatId" -ForegroundColor Green
            } catch {
                Write-Host "   Falha ao enviar Telegram para ${chatId}: $($_.Exception.Message)" -ForegroundColor Red
            }
        }
    }
}

# -----------------------------------------------------------------------------
# 3. DISPARO VIA E-MAIL (SMTP)
# -----------------------------------------------------------------------------
if ($config.email -and $config.email.ativo) {
    Write-Host "Enviando alertas por E-mail..." -ForegroundColor Cyan
    $emailCfg = $config.email

    if (-not $emailCfg.remetente_email -or -not $emailCfg.remetente_senha_app -or $emailCfg.remetente_senha_app -like "*coloque*") {
        Write-Host "   E-mail remetente ou senha de aplicativo nao configurados em config_alertas.json." -ForegroundColor DarkYellow
    } elseif (-not $emailCfg.destinatarios -or $emailCfg.destinatarios.Count -eq 0) {
        Write-Host "   Nenhum destinatario de e-mail listado." -ForegroundColor DarkYellow
    } else {
        $corpoTexto = "$prefixo $Titulo`n`n$Mensagem`n`nHorario de Registro: $nowStr`n`nPainel: https://airqualitystmufopa.pages.dev/`n`nSistema Autonomo de Monitoramento 24h - Rede FioAres Brasil (Ufopa / Fiocruz)"

        try {
            $smtpServer = if ($emailCfg.smtp_server) { $emailCfg.smtp_server } else { "smtp.gmail.com" }
            $smtpPort = if ($emailCfg.smtp_port) { [int]$emailCfg.smtp_port } else { 587 }

            $mail = New-Object System.Net.Mail.MailMessage
            $mail.From = New-Object System.Net.Mail.MailAddress($emailCfg.remetente_email, "Monitor 24h FioAres Brasil")
            foreach ($destEmail in $emailCfg.destinatarios) {
                if ($destEmail -and $destEmail -notlike "*destinatario1*") {
                    $mail.To.Add($destEmail)
                }
            }

            if ($mail.To.Count -gt 0) {
                $mail.Subject = "$prefixo $Titulo"
                $mail.Body = $corpoTexto
                $mail.IsBodyHtml = $false

                $smtp = New-Object System.Net.Mail.SmtpClient($smtpServer, $smtpPort)
                $smtp.EnableSsl = $true
                $cleanPass = ($emailCfg.remetente_senha_app -replace '\s', '')
                $smtp.Credentials = New-Object System.Net.NetworkCredential($emailCfg.remetente_email, $cleanPass)
                $smtp.Send($mail)
                Write-Host "   E-mail enviado com sucesso para: $($mail.To -join ', ')" -ForegroundColor Green
            } else {
                Write-Host "   Nenhum e-mail de destino valido configurado." -ForegroundColor DarkYellow
            }
        } catch {
            Write-Host "   Falha no envio de e-mail: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}
