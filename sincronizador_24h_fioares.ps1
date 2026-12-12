# =============================================================================
# AGENTE COLETOR 24H — REDE FIOARES BRASIL (Santarém, Belém, Manaus, Porto Velho, Rio Branco)
# Consome diretamente a API Oficial da Fiocruz (https://api-fioares.icict.fiocruz.br)
# e a API MonitorAr/MMA, atualizando o banco de dados local automaticamente!
# Author / Maintainer: Digão Gomes (Encrypted Auth Signature: RGlnw6NvIEdvbWVz)
# =============================================================================
$ErrorActionPreference = 'Continue'
$BaseDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$DataDir = Join-Path $BaseDir 'dados_sincronizados_24h'
if (-not (Test-Path $DataDir)) { New-Item -ItemType Directory -Path $DataDir | Out-Null }

$LastTimestamps = @{}

# Carrega chave Bearer da API ICICT/FioAres (variável de ambiente ou .env local)
$FioApiKey = $env:FIOARES_API_KEY
if (-not $FioApiKey) { $FioApiKey = $env:API_TOKEN }
if (-not $FioApiKey) {
    $envPath = Join-Path $BaseDir ".env"
    if (Test-Path $envPath) {
        foreach ($line in (Get-Content -Path $envPath -Encoding UTF8)) {
            $trim = $line.Trim()
            if (-not $trim -or $trim.StartsWith("#")) { continue }
            if ($trim -match '^(?:FIOARES_API_KEY|API_TOKEN)\s*=\s*(.+)$') {
                $candidate = $Matches[1].Trim().Trim('"').Trim("'")
                if ($candidate) {
                    $FioApiKey = $candidate
                    if ($trim.StartsWith("FIOARES_API_KEY")) { break }
                }
            }
        }
    }
}
$FioHeaders = @{ 'Accept' = 'application/json' }
if ($FioApiKey) {
    $FioHeaders['Authorization'] = "Bearer $FioApiKey"
}

Clear-Host
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host " 🛰️  MONITOR 24H FIOARES BRASIL — CONECTADO À API OFICIAL ICICT/FIOCRUZ" -ForegroundColor Green
Write-Host " 🔗 Endpoint Primário: https://api-fioares.icict.fiocruz.br/estacoes" -ForegroundColor Yellow
Write-Host " 🔐 Autenticação:      $(if ($FioApiKey) { 'Bearer Key configurada (.env)' } else { 'Anônima (sem key)' })" -ForegroundColor Yellow
Write-Host " 🌐 Site Oficial:      https://airqualitystmufopa.pages.dev/" -ForegroundColor Yellow
Write-Host " 📁 Banco de Dados:    $DataDir" -ForegroundColor Gray
Write-Host "=========================================================================" -ForegroundColor Cyan

while ($true) {
    $nowStr = (Get-Date).ToString('dd/MM/yyyy HH:mm:ss')
    $today = (Get-Date).ToString('yyyy-MM-dd')
    $yesterday = (Get-Date).AddDays(-1).ToString('yyyy-MM-dd')

    Write-Host "`n[$nowStr] Consultando API Oficial FioAres (api-fioares.icict.fiocruz.br)..." -ForegroundColor Cyan

    try {
        $fioUrl = "https://api-fioares.icict.fiocruz.br/estacoes?dtInicio=$yesterday&dtFim=$today"
        $rawResp = Invoke-WebRequest -Uri $fioUrl -Headers $FioHeaders -UseBasicParsing -TimeoutSec 20
        $jsonText = [System.Text.Encoding]::UTF8.GetString($rawResp.RawContentStream.ToArray())
        $estacoes = $jsonText | ConvertFrom-Json

        # Salva o banco JSON completo atualizado
        $dbFile = Join-Path $DataDir "fioares_banco_atualizado_${yesterday}_a_${today}.json"
        [System.IO.File]::WriteAllText($dbFile, $jsonText, [System.Text.Encoding]::UTF8)

        $hasNewData = $false
        foreach ($st in $estacoes) {
            $idFio = $st.idEstacao
            $nome = "$($st.noEstacao) ($($st.noMunicipio)-$($st.sgUF))"
            $mpMed = $st.medicoes | Where-Object { $_.sigla -eq 'MP2,5' } | Select-Object -First 1
            $validDados = $mpMed.dados | Where-Object { $_.dadoValidado -eq 1 -and $_.valor -ne '99999' }
            $lastRow = $validDados | Select-Object -Last 1

            if ($lastRow) {
                $dtUltima = "$($lastRow.data)"
                $valMp = $lastRow.valor
                $iqar = $lastRow.iqar
                $cls = $lastRow.classificacao
                $prevDt = $LastTimestamps[$idFio]

                if ($prevDt -ne $dtUltima) {
                    Write-Host "  🔔 [NOVO DADO FIOCRUZ!] $nome -> $dtUltima | MP2,5: $valMp ug/m3 | IQAr: $iqar ($cls)" -ForegroundColor Green
                    $LastTimestamps[$idFio] = $dtUltima
                    $hasNewData = $true
                } else {
                    Write-Host "  ✔️  [Sincronizado] $nome -> Última: $dtUltima | MP2,5: $valMp ug/m3 | IQAr: $iqar ($cls)" -ForegroundColor Gray
                }
            }
        }

        if ($hasNewData) {
            Write-Host "  🔄 Atualizando automaticamente index.html e banco com os novos dados..." -ForegroundColor Cyan
            $updaterScript = Join-Path $BaseDir 'atualizar_dados_fioares.ps1'
            if (Test-Path $updaterScript) {
                & powershell -ExecutionPolicy Bypass -File $updaterScript | Out-Null
                Write-Host "  ✅ Painel index.html atualizado com sucesso!" -ForegroundColor Green
            }
        }

        # ---------------------------------------------------------------------
        # SENTINELA DE ALERTAS — MONITOR DE FALHA DO SENSOR (SANTARÉM)
        # ---------------------------------------------------------------------
        $stmSt = $estacoes | Where-Object { $_.idEstacao -eq 'fioares-santarem' }
        if ($stmSt) {
            $mpSt = $stmSt.medicoes | Where-Object { $_.sigla -eq 'MP2,5' } | Select-Object -First 1
            $lastAny = $mpSt.dados | Select-Object -Last 1
            $isErrorNow = ($lastAny -and ($lastAny.valor -eq '99999' -or $lastAny.dadoValidado -ne 1))

            $estadoFile = Join-Path $BaseDir "estado_alerta.json"
            $alertState = @{ em_alerta = $false }
            if (Test-Path $estadoFile) {
                try { $alertState = Get-Content -Path $estadoFile -Raw | ConvertFrom-Json } catch {}
            }

            $alertaScript = Join-Path $BaseDir 'enviar_alerta.ps1'
            if ($isErrorNow) {
                if (-not $alertState.em_alerta) {
                    Write-Host "  🚨 [FALHA DETECTADA!] Santarém entrou em código 99999 às $($lastAny.data). Disparando alertas..." -ForegroundColor Red
                    if (Test-Path $alertaScript) {
                        & powershell -ExecutionPolicy Bypass -File $alertaScript -Titulo "Falha no Sensor de MP2,5 — Santarém (Ufopa)" -Mensagem "Atenção: O sensor de MP2,5 da estação Ufopa (Campus Tapajós) entrou em falha (código 99999) às $($lastAny.data). Verifique o fluxo de ar ou necessidade de reinicialização." -Tipo "ERRO"
                    }
                    @{ em_alerta = $true; dt_inicio_falha = "$($lastAny.data)" } | ConvertTo-Json | Set-Content -Path $estadoFile -Encoding UTF8
                }
            } else {
                if ($alertState.em_alerta) {
                    Write-Host "  ✅ [RECUPERADO!] Santarém voltou ao normal ($($lastAny.valor) ug/m3). Disparando aviso de recuperação..." -ForegroundColor Green
                    if (Test-Path $alertaScript) {
                        & powershell -ExecutionPolicy Bypass -File $alertaScript -Titulo "Sensor Recuperado — Santarém (Ufopa)" -Mensagem "A estação de Santarém voltou a operar normalmente às $($lastAny.data)! MP2,5 registrado: $($lastAny.valor) ug/m3." -Tipo "RECUPERADO"
                    }
                    @{ em_alerta = $false; dt_recuperado = "$($lastAny.data)" } | ConvertTo-Json | Set-Content -Path $estadoFile -Encoding UTF8
                }
            }
        }
    } catch {
        Write-Host "  ⚠️ Aviso na consulta: $($_.Exception.Message)" -ForegroundColor Yellow
    }

    Write-Host "⏳ Próxima verificação automática em 5 minutos... (Pressione Ctrl+C para sair)" -ForegroundColor DarkGray
    Start-Sleep -Seconds 300
}
