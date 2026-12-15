# =============================================================================
# ATUALIZADOR AUTOMÁTICO DE DADOS FIOARES
# Atualiza index.html, painel_visual, banco CSV (PT e EN) e site_fioares.zip
# Suporta transição de meses e respeita o limite de requisição da API Fiocruz
# =============================================================================
$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ScriptDir) { $ScriptDir = $PSScriptRoot }

$sitePubDir = Join-Path $ScriptDir "site_publicado"
$indexPath = Join-Path $ScriptDir "index.html"
$painelPath = Join-Path $ScriptDir "painel_visual_qualidade_ar_santarem.html"

# Carrega chave Bearer da API ICICT/FioAres (variável de ambiente ou .env local)
$fioApiKey = $env:FIOARES_API_KEY
if (-not $fioApiKey) { $fioApiKey = $env:API_TOKEN }
if (-not $fioApiKey) {
    $envPath = Join-Path $ScriptDir ".env"
    if (Test-Path $envPath) {
        foreach ($line in (Get-Content -Path $envPath -Encoding UTF8)) {
            $trim = $line.Trim()
            if (-not $trim -or $trim.StartsWith("#")) { continue }
            if ($trim -match '^(?:FIOARES_API_KEY|API_TOKEN)\s*=\s*(.+)$') {
                $candidate = $Matches[1].Trim().Trim('"').Trim("'")
                if ($candidate) {
                    $fioApiKey = $candidate
                    if ($trim.StartsWith("FIOARES_API_KEY")) { break }
                }
            }
        }
    }
}
$fioHeaders = @{ 'Accept' = 'application/json' }
if ($fioApiKey) {
    $fioHeaders['Authorization'] = "Bearer $fioApiKey"
}

# Janela móvel de consulta (últimos 15 dias até hoje) para nunca estourar o limite de 30 dias da API
$today = (Get-Date).ToString('yyyy-MM-dd')
$dtInicio = (Get-Date).AddDays(-15).ToString('yyyy-MM-dd')

Write-Host "1. Baixando dados de $dtInicio ate $today da API Oficial FioAres..." -ForegroundColor Cyan
$fioUrl = "https://api-fioares.icict.fiocruz.br/estacoes?dtInicio=$dtInicio&dtFim=$today"
$resp = Invoke-RestMethod -Uri $fioUrl -Headers $fioHeaders -TimeoutSec 35
Write-Host "   -> $($resp.Count) estacoes obtidas com sucesso." -ForegroundColor Green

# Salva banco JSON bruto dos últimos dias
$jsonOut = Join-Path $ScriptDir "banco_dados_fioares_recente.json"
$resp | ConvertTo-Json -Depth 6 | Out-File -FilePath $jsonOut -Encoding utf8
Write-Host "   -> Salvo: $jsonOut" -ForegroundColor Gray

# Mapeamento oficial
$mapping = @{
    'fioares-santarem' = '178589'
    'fioares-belem'    = '178587'
    'fioares-amazonas' = '178586'
    'fioares-rondonia' = '178588'
    'fioares-acre'     = '178585'
}

function Get-ConamaIqar([double]$mp) {
    if ($mp -lt 0) { return 0 }
    # Resolução CONAMA nº 506/2024 & Guia Técnico MMA 2026 (Seção 7.3.1, Equação 3, Quadro 17)
    # Pré-arredondamento da concentração para inteiro mais próximo (par mais próximo em X,500)
    $c = [Math]::Round($mp, [MidpointRounding]::ToEven)
    # N1 - Boa: 0 a 25 µg/m³ -> IQAr 0 a 40 (CONAMA nº 506/2024)
    if ($c -le 25.0) { return [int][Math]::Round(($c / 25.0) * 40.0, [MidpointRounding]::ToEven) }
    # N2 - Moderada: >25 a 50 µg/m³ (26 a 50) -> IQAr 41 a 80
    if ($c -le 50.0) { return [int][Math]::Round(41.0 + (($c - 26.0) / 24.0) * 39.0, [MidpointRounding]::ToEven) }
    # N3 - Ruim: >50 a 75 µg/m³ (51 a 75) -> IQAr 81 a 120
    if ($c -le 75.0) { return [int][Math]::Round(81.0 + (($c - 51.0) / 24.0) * 39.0, [MidpointRounding]::ToEven) }
    # N4 - Muito Ruim: >75 a 125 µg/m³ (76 a 125) -> IQAr 121 a 200
    if ($c -le 125.0) { return [int][Math]::Round(121.0 + (($c - 76.0) / 49.0) * 79.0, [MidpointRounding]::ToEven) }
    # N5 - Péssima: >125 a 300 µg/m³ (126 a 300) -> IQAr 201 a 400
    if ($c -le 300.0) { return [int][Math]::Round(201.0 + (($c - 126.0) / 174.0) * 199.0, [MidpointRounding]::ToEven) }
    return [int][Math]::Min(500, [Math]::Round(400.0 + ($c - 300.0), [MidpointRounding]::ToEven))
}

# 2. Carrega cache de cache_dados.js (v3.0+) ou fallback de EMBEDDED_CACHE em index.html
$cacheJsPath = Join-Path $ScriptDir "cache_dados.js"
$useExternalCacheJs = Test-Path $cacheJsPath
if ($useExternalCacheJs) {
    Write-Host "2. Carregando cache existente em cache_dados.js..." -ForegroundColor Cyan
    $cacheContent = [System.IO.File]::ReadAllText($cacheJsPath, [System.Text.Encoding]::UTF8)
    $cachePrefix = "window.__FIOARES_CACHE__ = "
    $cStart = $cacheContent.IndexOf($cachePrefix)
    if ($cStart -lt 0) { throw "window.__FIOARES_CACHE__ nao encontrado em cache_dados.js" }
    $existingJson = $cacheContent.Substring($cStart + $cachePrefix.Length).Trim().TrimEnd(";`r`n ")
    $cacheObj = $existingJson | ConvertFrom-Json
} else {
    Write-Host "2. Carregando cache existente em index.html..." -ForegroundColor Cyan
    $indexContent = [System.IO.File]::ReadAllText($indexPath, [System.Text.Encoding]::UTF8)
    $prefix = "const EMBEDDED_CACHE = "
    $startIndex = $indexContent.IndexOf($prefix)
    if ($startIndex -lt 0) { throw "EMBEDDED_CACHE nao encontrado em index.html" }
    $jsonStartIndex = $startIndex + $prefix.Length
    $lineEndIndex = $indexContent.IndexOf("`n", $jsonStartIndex)
    if ($lineEndIndex -lt 0) { $lineEndIndex = $indexContent.Length }
    $existingJson = $indexContent.Substring($jsonStartIndex, $lineEndIndex - $jsonStartIndex).TrimEnd("`r;`n ")
    $cacheObj = $existingJson | ConvertFrom-Json
}

# 3. Mescla novos dados
Write-Host "3. Mesclando medicoes recentes..." -ForegroundColor Cyan
foreach ($st in $resp) {
    $stId = $mapping[$st.idEstacao]
    if (-not $stId) { continue }

    $rowDict = [ordered]@{}
    $existingRows = $cacheObj.$stId
    if ($existingRows) {
        foreach ($r in $existingRows) {
            $key = "$($r.iso)_$($r.h)"
            $rowDict[$key] = [ordered]@{
                iso = "$($r.iso)"
                d   = "$($r.d)"
                h   = "$($r.h)"
                iq  = [int]$r.iq
                mp  = [double]$r.mp
                p   = [double]$r.p
                t   = [double]$r.t
                u   = [double]$r.u
            }
        }
    }

    foreach ($m in $st.medicoes) {
        $sigla = $m.sigla
        foreach ($d in $m.dados) {
            if ($d.dadoValidado -ne 1 -or $d.flag -eq 'I' -or $d.valor -eq '99999') { continue }
            $dt = "$($d.data)"
            if ($dt.Length -lt 16) { continue }
            $iso = $dt.Substring(0, 10)
            $dFmt = $dt.Substring(8, 2) + "/" + $dt.Substring(5, 2)
            $hFmt = $dt.Substring(11, 5)
            $key = "${iso}_${hFmt}"

            if (-not $rowDict.Contains($key)) {
                $rowDict[$key] = [ordered]@{
                    iso = $iso
                    d   = $dFmt
                    h   = $hFmt
                    iq  = 0
                    mp  = -1.0
                    p   = 0.0
                    t   = 0.0
                    u   = 0.0
                }
            }

            $val = [double]("$($d.valor)" -replace ',', '.')
            if ($sigla -eq 'MP2,5') {
                $rowDict[$key].mp = [Math]::Round($val, 2)
                # Sempre calcula pela Resolução CONAMA nº 506/2024 para uniformidade
                $rowDict[$key].iq = Get-ConamaIqar $val
            } elseif ($sigla -eq 'PRESS') {
                $rowDict[$key].p = [Math]::Round($val, 2)
            } elseif ($sigla -eq 'TEMP') {
                $rowDict[$key].t = [Math]::Round($val, 2)
            } elseif ($sigla -eq 'UR') {
                $rowDict[$key].u = [Math]::Round($val, 2)
            }
        }
    }

    $sortedRows = @()
    foreach ($k in ($rowDict.Keys | Sort-Object)) {
        if ($rowDict[$k].mp -ge 0) {
            $sortedRows += [PSCustomObject]$rowDict[$k]
        }
    }

    $cacheObj.$stId = $sortedRows
    $lastR = $sortedRows | Select-Object -Last 1
    Write-Host "   $($st.noEstacao) ($stId): $($sortedRows.Count) registros totais. Ultimo: $($lastR.iso) $($lastR.h)" -ForegroundColor Gray
}

# 4. Grava cache_dados.js (v3.0+) ou index.html legado
$newCacheJson = $cacheObj | ConvertTo-Json -Compress -Depth 10
if ($useExternalCacheJs) {
    Write-Host "4. Regravando cache_dados.js (raiz e site_publicado)..." -ForegroundColor Cyan
    $newCacheJs = "window.__FIOARES_CACHE__ = " + $newCacheJson + ";`n"
    [System.IO.File]::WriteAllText($cacheJsPath, $newCacheJs, [System.Text.Encoding]::UTF8)
    [System.IO.File]::WriteAllText((Join-Path $sitePubDir "cache_dados.js"), $newCacheJs, [System.Text.Encoding]::UTF8)
} else {
    Write-Host "4. Regravando index.html e painel..." -ForegroundColor Cyan
    $newIndexContent = $indexContent.Substring(0, $jsonStartIndex) + $newCacheJson + ";" + $indexContent.Substring($lineEndIndex)
    [System.IO.File]::WriteAllText($indexPath, $newIndexContent, [System.Text.Encoding]::UTF8)

    if (Test-Path $painelPath) {
        [System.IO.File]::WriteAllText($painelPath, $newIndexContent, [System.Text.Encoding]::UTF8)
    }
}

# 5. Exporta arquivos CSV
Write-Host "5. Exportando CSVs atualizados (PT e EN)..." -ForegroundColor Cyan
$stationsMeta = @(
    @{ Id = "178589"; FioId = "fioares-santarem"; City = "Santarém";    Uf = "PA"; Code = "Campus Tapajós Ufopa (RU)" },
    @{ Id = "178587"; FioId = "fioares-belem";    City = "Belém";       Uf = "PA"; Code = "Estação FioAres Belém" },
    @{ Id = "178586"; FioId = "fioares-amazonas"; City = "Manaus";      Uf = "AM"; Code = "Estação FioAres Amazonas" },
    @{ Id = "178588"; FioId = "fioares-rondonia"; City = "Porto Velho"; Uf = "RO"; Code = "Estação FioAres Rondônia" },
    @{ Id = "178585"; FioId = "fioares-acre";     City = "Rio Branco";  Uf = "AC"; Code = "Estação FioAres Acre" }
)

$csvPt = New-Object System.Text.StringBuilder
$csvEn = New-Object System.Text.StringBuilder

[void]$csvPt.AppendLine("ID_FioAres;ID_MonitorAr;Estacao;Municipio;UF;Data;Hora;Data_ISO;IQAr;Classificacao;MP25_ugm3;Pressao_hPa;Temperatura_C;Umidade_pct")
[void]$csvEn.AppendLine("Station_ID;MonitorAr_ID;Station_Name;City;State;Date;Hour;Date_ISO;AQI;Classification;PM25_ugm3;Pressure_hPa;Temperature_C;Humidity_pct")

foreach ($st in $stationsMeta) {
    $rows = $cacheObj.($st.Id)
    if (-not $rows) { continue }
    foreach ($r in $rows) {
        $dateParts = $r.iso.Split('-')
        $dateBr = if ($dateParts.Length -eq 3) { "$($dateParts[2])/$($dateParts[1])/$($dateParts[0])" } else { "$($r.d)" }
        $iqVal = [double]$r.iq

        $classifPt = "Boa"
        $classifEn = "Good"
        if ($iqVal -gt 200) { $classifPt = "Péssima"; $classifEn = "Hazardous" }
        elseif ($iqVal -gt 120) { $classifPt = "Muito Ruim"; $classifEn = "Very Poor" }
        elseif ($iqVal -gt 80) { $classifPt = "Ruim"; $classifEn = "Poor" }
        elseif ($iqVal -gt 40) { $classifPt = "Moderada"; $classifEn = "Moderate" }

        [void]$csvPt.AppendLine("$($st.FioId);$($st.Id);`"$($st.Code)`";`"$($st.City)`";$($st.Uf);$dateBr;$($r.h);$($r.iso);$($r.iq);$classifPt;$($r.mp);$($r.p);$($r.t);$($r.u)")
        [void]$csvEn.AppendLine("$($st.FioId);$($st.Id);`"$($st.Code)`";`"$($st.City)`";$($st.Uf);$($r.iso);$($r.h);$($r.iso);$($r.iq);$classifEn;$($r.mp);$($r.p);$($r.t);$($r.u)")
    }
}

$utf8Bom = New-Object System.Text.UTF8Encoding($true)

[System.IO.File]::WriteAllText((Join-Path $ScriptDir "dados.csv"), $csvPt.ToString(), $utf8Bom)
[System.IO.File]::WriteAllText((Join-Path $ScriptDir "banco_dados_fioares_5_estacoes_completo_historico.csv"), $csvPt.ToString(), $utf8Bom)
[System.IO.File]::WriteAllText((Join-Path $sitePubDir "dados.csv"), $csvPt.ToString(), $utf8Bom)

[System.IO.File]::WriteAllText((Join-Path $ScriptDir "data.csv"), $csvEn.ToString(), $utf8Bom)
[System.IO.File]::WriteAllText((Join-Path $sitePubDir "data.csv"), $csvEn.ToString(), $utf8Bom)
[System.IO.File]::WriteAllText((Join-Path $sitePubDir "fioares_amazon_air_quality_2026.csv"), $csvEn.ToString(), $utf8Bom)

# 6. Atualiza site_publicado e gera ZIP
Write-Host "6. Atualizando site_publicado e zip para deploy..." -ForegroundColor Cyan
Copy-Item $indexPath -Destination (Join-Path $sitePubDir "index.html") -Force
$workerPath = Join-Path $ScriptDir "_worker.js"
if (Test-Path $workerPath) {
    Copy-Item $workerPath -Destination (Join-Path $sitePubDir "_worker.js") -Force
}
$swPath = Join-Path $ScriptDir "sw.js"
if (Test-Path $swPath) {
    Copy-Item $swPath -Destination (Join-Path $sitePubDir "sw.js") -Force
}
$zipPath = Join-Path $ScriptDir "site_fioares.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }
Compress-Archive -Path "$sitePubDir\*" -DestinationPath $zipPath -Force

Write-Host "`n[SUCESSO] Base de dados e site atualizados com sucesso!" -ForegroundColor Green
