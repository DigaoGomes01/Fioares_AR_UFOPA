param(
    [switch]$EnviarWhatsApp = $false
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. API FioAres (com suporte a Bearer Key do .env ou variável de ambiente)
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

$today = (Get-Date).ToString('yyyy-MM-dd')
$start = (Get-Date).AddDays(-3).ToString('yyyy-MM-dd')
$url = "https://api-fioares.icict.fiocruz.br/estacoes?dtInicio=$start&dtFim=$today"

$raw = Invoke-RestMethod -Uri $url -Headers $fioHeaders -TimeoutSec 20
$stm = $raw | Where-Object { $_.idEstacao -eq 'fioares-santarem' }

$mpMed   = $stm.medicoes | Where-Object { $_.sigla -eq 'MP2,5' }
$tempMed = $stm.medicoes | Where-Object { $_.sigla -eq 'TEMP' }
$urMed   = $stm.medicoes | Where-Object { $_.sigla -eq 'UR' }

# Pegar medições válidas de MP2.5
$mpValidos = $mpMed.dados | Where-Object { $_.dadoValidado -eq 1 -and $_.valor -ne '99999' -and $_.flag -ne 'I' }
$dadosHoje = $mpValidos | Where-Object { $_.data -like "$today*" }

if ($dadosHoje.Count -lt 12) {
    $serie24h = $mpValidos | Select-Object -Last 24
} else {
    $serie24h = $dadosHoje
}
$serie24h = $serie24h | Sort-Object { [DateTime]$_.data }

function Get-ConamaIqar24h([double]$mp24h) {
    if ($mp24h -lt 0) { return 0 }
    $c = [Math]::Round($mp24h, [MidpointRounding]::ToEven)
    if ($c -le 15.0) { return [int][Math]::Round(($c / 15.0) * 40.0, [MidpointRounding]::ToEven) }
    if ($c -le 50.0) { return [int][Math]::Round(41.0 + (($c - 16.0) / 34.0) * 39.0, [MidpointRounding]::ToEven) }
    if ($c -le 75.0) { return [int][Math]::Round(81.0 + (($c - 51.0) / 24.0) * 39.0, [MidpointRounding]::ToEven) }
    if ($c -le 125.0) { return [int][Math]::Round(121.0 + (($c - 76.0) / 49.0) * 79.0, [MidpointRounding]::ToEven) }
    if ($c -le 300.0) { return [int][Math]::Round(201.0 + (($c - 126.0) / 174.0) * 199.0, [MidpointRounding]::ToEven) }
    return [int][Math]::Min(500, [Math]::Round(400.0 + ($c - 300.0), [MidpointRounding]::ToEven))
}

# Estatísticas (representatividade mínima de 16h em 24h — Guia Técnico MMA 2026)
$valoresDouble = $serie24h | ForEach-Object { [double]("$($_.valor)" -replace ',', '.') }
$totalHorasValidas = $serie24h.Count
$isRepresentativo24h = ($totalHorasValidas -ge 16)

$mediaDiaria = [Math]::Round(($valoresDouble | Measure-Object -Average).Average, 1)
$picoValor = [Math]::Round(($valoresDouble | Measure-Object -Maximum).Maximum, 1)

$pontoPico = $serie24h | Where-Object { [Math]::Round([double]("$($_.valor)" -replace ',', '.'), 1) -eq $picoValor } | Select-Object -First 1
$horaPico = if ($pontoPico.data.Length -ge 16) { $pontoPico.data.Substring(11,2) + "h" + $pontoPico.data.Substring(14,2) } else { "00h00" }

$mediaIq = if ($isRepresentativo24h) { Get-ConamaIqar24h $mediaDiaria } else { $null }
$mediaIqStr = if ($isRepresentativo24h) { "$mediaIq pts" } else { "Indisponível (<16h)" }

# Classificação Dinâmica do IQAr — CONAMA nº 506/2024 & Guia Técnico MMA (2026)
# Desvinculada dos estados de episódios críticos da CONAMA nº 518/2026 e sem expressões de falsa segurança
if (-not $isRepresentativo24h) {
    $faixaTexto = "DADOS PARCIAIS (&lt;16h)"
    $faixaTextoTxt = "DADOS PARCIAIS (<16h)"
    $faixaCor = "#475569"
    $faixaBg = "rgba(100, 116, 139, 0.16)"
    $faixaBorder = "#64748b"
    $pointerPct = 10
    $recomendacaoHtml = "Janela com apenas $totalHorasValidas h v&aacute;lidas (m&iacute;nimo de 16h para IQAr 24h). Acompanhe os registros hor&aacute;rios recentes e comunicados dos &oacute;rg&atilde;os ambientais."
    $recomendacaoTxt = "Janela com apenas $totalHorasValidas h válidas (mínimo de 16h para IQAr 24h). Acompanhe os registros horários recentes e comunicados dos órgãos ambientais."
} elseif ($mediaIq -le 40) {
    $faixaTexto = "N1 — BOA"
    $faixaTextoTxt = "N1 — BOA"
    $faixaCor = "#0a6e3f"
    $faixaBg = "rgba(22, 163, 74, 0.12)"
    $faixaBorder = "#16a34a"
    $pointerPct = [Math]::Max(5, [Math]::Min(20, [Math]::Round(($mediaIq / 40.0) * 20)))
    $recomendacaoHtml = "Condi&ccedil;&otilde;es adequadas para atividades cotidianas e exerc&iacute;cios ao ar livre; mantenha hidrata&ccedil;&atilde;o e acompanhe eventuais sintomas em pessoas muito sens&iacute;veis."
    $recomendacaoTxt = "Condições adequadas para atividades cotidianas e exercícios ao ar livre; mantenha hidratação e acompanhe eventuais sintomas em pessoas muito sensíveis."
} elseif ($mediaIq -le 80) {
    $faixaTexto = "N2 — MODERADA"
    $faixaTextoTxt = "N2 — MODERADA"
    $faixaCor = "#a86602"
    $faixaBg = "rgba(245, 158, 11, 0.12)"
    $faixaBorder = "#f59e0b"
    $pointerPct = [Math]::Round(20 + (($mediaIq - 40.0) / 40.0) * 20)
    $recomendacaoHtml = "Pessoas de grupos sens&iacute;veis devem reduzir esfor&ccedil;os f&iacute;sicos pesados ou prolongados ao ar livre e manter boa hidrata&ccedil;&atilde;o."
    $recomendacaoTxt = "Pessoas de grupos sensíveis devem reduzir esforços físicos pesados ou prolongados ao ar livre e manter boa hidratação."
} elseif ($mediaIq -le 120) {
    $faixaTexto = "N3 — RUIM"
    $faixaTextoTxt = "N3 — RUIM"
    $faixaCor = "#c2410c"
    $faixaBg = "rgba(234, 88, 12, 0.12)"
    $faixaBorder = "#ea580c"
    $pointerPct = [Math]::Round(40 + (($mediaIq - 80.0) / 40.0) * 20)
    $recomendacaoHtml = "Reduza esfor&ccedil;o f&iacute;sico intenso ou prolongado ao ar livre e <strong>reforce a hidrata&ccedil;&atilde;o</strong>; grupos sens&iacute;veis devem preferir ambientes internos protegidos."
    $recomendacaoTxt = "Reduza esforço físico intenso ou prolongado ao ar livre e reforce a hidratação; grupos sensíveis devem preferir ambientes internos protegidos."
} elseif ($mediaIq -le 200) {
    $faixaTexto = "N4 — MUITO RUIM"
    $faixaTextoTxt = "N4 — MUITO RUIM"
    $faixaCor = "#b91c1c"
    $faixaBg = "rgba(220, 38, 38, 0.12)"
    $faixaBorder = "#dc2626"
    $pointerPct = [Math]::Round(60 + (($mediaIq - 120.0) / 80.0) * 20)
    $recomendacaoHtml = "Evite exerc&iacute;cios ao ar livre, mantenha janelas fechadas durante picos de fuma&ccedil;a e considere m&aacute;scara PFF2/N95 em deslocamentos externos."
    $recomendacaoTxt = "Evite exercícios ao ar livre, mantenha janelas fechadas durante picos de fumaça e considere máscara PFF2/N95 em deslocamentos externos."
} else {
    $faixaTexto = "N5 — P&Eacute;SSIMA"
    $faixaTextoTxt = "N5 — PÉSSIMA"
    $faixaCor = "#6b21a8"
    $faixaBg = "rgba(126, 34, 206, 0.12)"
    $faixaBorder = "#7e22ce"
    $pointerPct = [Math]::Min(95, [Math]::Round(80 + (($mediaIq - 200.0) / 200.0) * 20))
    $recomendacaoHtml = "Risco elevado de agravos agudos: evite atividades ao ar livre, permane&ccedil;a em ambiente fechado protegido e procure atendimento de sa&uacute;de se sentir falta de ar."
    $recomendacaoTxt = "Risco elevado de agravos agudos: evite atividades ao ar livre, permaneça em ambiente fechado protegido e procure atendimento de saúde se sentir falta de ar."
}

# Comparação com diretriz diária da OMS (15 µg/m³ em 24h) — somente quando representativo (>= 16h)
if (-not $isRepresentativo24h) {
    $omsNota = "Amostragem parcial ($totalHorasValidas h/24h &lt; 16h)"
    $omsNotaTxt = "amostragem parcial ($totalHorasValidas h/24h < 16h)"
} elseif ($mediaDiaria -gt 15.0) {
    $omsRazao = [Math]::Round(($mediaDiaria / 15.0), 1)
    $omsRazaoFmt = ("{0:N1}" -f $omsRazao) -replace '\.', ','
    $omsNota = "${omsRazaoFmt}x o valor-guia di&aacute;rio OMS (15 &micro;g/m&sup3;)"
    $omsNotaTxt = "${omsRazaoFmt}x o valor-guia diário OMS (15 µg/m³)"
} else {
    $omsNota = "Dentro do valor-guia di&aacute;rio OMS (&le; 15 &micro;g/m&sup3;)"
    $omsNotaTxt = "dentro do valor-guia diário OMS (≤ 15 µg/m³)"
}

# Referência independente CONAMA nº 518/2026 (Art. 5º — sem declaração automática)
$crit518Txt = if (-not $isRepresentativo24h) {
    "Sem representatividade 24h (<16h) para comparação com referenciais da CONAMA 518/2026."
} elseif ($mediaDiaria -ge 150.0) {
    "Referencial 24h de Emergência (≥150 µg/m³) superado — não caracteriza episódio crítico automático (depende de previsão 24h e declaração do órgão ambiental, Art. 5º)."
} elseif ($mediaDiaria -ge 105.0) {
    "Referencial 24h de Alerta (≥105 µg/m³) superado — não caracteriza episódio crítico automático (depende de previsão 24h e declaração do órgão ambiental, Art. 5º)."
} elseif ($mediaDiaria -ge 50.0) {
    "Referencial 24h de Atenção (≥50 µg/m³) superado — não caracteriza episódio crítico automático (depende de previsão 24h e declaração do órgão ambiental, Art. 5º)."
} else {
    "Abaixo dos valores referenciais de 24h da CONAMA 518/2026 (<50 µg/m³)."
}

# Clima
$tempValidos = $tempMed.dados | Where-Object { $_.data -like "$today*" -and $_.valor -ne '99999' }
$urValidos = $urMed.dados | Where-Object { $_.data -like "$today*" -and $_.valor -ne '99999' }

$tempDoubleList = $tempValidos | ForEach-Object { [double]("$($_.valor)" -replace ',', '.') }
$urDoubleList = $urValidos | ForEach-Object { [double]("$($_.valor)" -replace ',', '.') }

$maxTemp = if ($tempDoubleList) { [Math]::Round(($tempDoubleList | Measure-Object -Maximum).Maximum, 1) } else { 36.0 }
$minUr = if ($urDoubleList) { [Math]::Round(($urDoubleList | Measure-Object -Minimum).Minimum, 0) } else { 31 }

$climaFrase = "Extremos meteorol&oacute;gicos"
$dataFmt = (Get-Date).ToString('dd/MM/yyyy')

# Gráfico SVG (Concentrações HORÁRIAS em escala descritiva — sem linha OMS 24h sobre barras horárias)
$chartWidth = 980
$chartHeight = 310
$baseY = 245
$topY = 35
$usableH = $baseY - $topY
$chartMax = [Math]::Max(50.0, [Math]::Ceiling(($picoValor * 1.15) / 25.0) * 25.0)
$avgLineY = [Math]::Round($baseY - (($mediaDiaria / $chartMax) * $usableH), 1)

$totalBarras = $serie24h.Count
$barW = 24
$slotW = 860.0 / [Math]::Max(1, $totalBarras)
$startX = 75

$barsSvg = ""
$labelHours = @(0, 3, 5, 9, 12, 14, 16, 18, 21)

for ($i = 0; $i -lt $totalBarras; $i++) {
    $item = $serie24h[$i]
    $v = [double]("$($item.valor)" -replace ',', '.')
    $barH = [Math]::Max(5.0, [Math]::Round(($v / $chartMax) * $usableH, 1))
    $bx = [Math]::Round($startX + ($i * $slotW) + (($slotW - $barW) / 2), 1)
    $by = [Math]::Round($baseY - $barH, 1)
    $centerX = [Math]::Round($bx + ($barW / 2), 1)

    $barCor = if ($v -gt 75) {
        "#7f1d1d"
    } elseif ($v -gt 50) {
        "#c2410c"
    } elseif ($v -gt 35) {
        "#d97706"
    } elseif ($v -gt 15) {
        "#0284c7"
    } else {
        "#0f766e"
    }

    $barsSvg += "<rect x='$bx' y='$by' width='$barW' height='$barH' rx='3' fill='$barCor'/>`n"

    $horaInt = if ($item.data.Length -ge 13) { [int]$item.data.Substring(11,2) } else { $i }
    if ($labelHours -contains $horaInt) {
        $hStr = "{0:D2}h" -f $horaInt
        $barsSvg += "<text x='$centerX' y='270' fill='#94a3b8' font-size='15' font-weight='600' text-anchor='middle'>$hStr</text>`n"
    }
}

$chartSvg = @"
<svg width="$chartWidth" height="$chartHeight" viewBox="0 0 $chartWidth $chartHeight" xmlns="http://www.w3.org/2000/svg">
  <text x="65" y="24" fill="#cbd5e1" font-size="16" font-weight="700">Concentra&#231;&#245;es Hor&#225;rias de MP2,5 (escala descritiva hor&#225;ria)</text>
  <text x="$($chartWidth - 30)" y="24" fill="#94a3b8" font-size="14" font-weight="600" text-anchor="end">IQAr e OMS aplicam-se &#224; m&#233;dia de 24h</text>

  <g transform="translate(24, 145) rotate(-90)">
    <text x="0" y="0" fill="#94a3b8" font-size="15" font-weight="600" text-anchor="middle">MP2,5 hor&#225;rio (&#181;g/m&#179;)</text>
  </g>

  <line x1="55" y1="$avgLineY" x2="$($chartWidth - 30)" y2="$avgLineY" stroke="#e2e8f0" stroke-width="1.8" stroke-dasharray="6,4"/>
  <rect x="$($chartWidth - 245)" y="$($avgLineY - 20)" width="215" height="18" fill="#131e2f" rx="3"/>
  <text x="$($chartWidth - 30)" y="$($avgLineY - 6)" fill="#e2e8f0" font-size="13.5" font-weight="700" text-anchor="end">M&#233;dia 24h ($mediaDiaria &#181;g/m&#179;)</text>

  <line x1="55" y1="$baseY" x2="$($chartWidth - 30)" y2="$baseY" stroke="#334155" stroke-width="2"/>
  $barsSvg
</svg>
"@

$mediaDiariaStr = ("{0:N1}" -f $mediaDiaria) -replace '\.', ','
$picoValorStr = ("{0:N1}" -f $picoValor) -replace '\.', ','
$maxTempStr = ("{0:N1}" -f $maxTemp) -replace '\.', ','

# Ícones SVG embutidos
$svgCalendar = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#cbd5e1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>'
$svgWind = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.59 4.59A2 2 0 1 1 11 8H2m10.59 11.41A2 2 0 1 0 14 16H2m15.73-8.27A2.5 2.5 0 1 1 19.5 12H2"/></svg>'
$svgAlert = '<svg width="24" height="24" viewBox="0 0 24 24" fill="#ef4444"><path d="M12 2L1 21h22L12 2zm0 3.5l8.5 14.5H3.5L12 5.5zM11 10v4h2v-4h-2zm0 6v2h2v-2h-2z"/></svg>'
$svgThermometer = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#ef4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/></svg>'
$svgDrop = '<svg width="24" height="24" viewBox="0 0 24 24" fill="#38bdf8"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>'
$svgBulb = '<svg width="28" height="28" viewBox="0 0 24 24" fill="#facc15"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg>'
$svgPointer = '<svg width="18" height="16" viewBox="0 0 18 16" fill="#ffffff"><polygon points="0,16 9,0 18,16"/></svg>'

$html = @"
<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800;900&display=swap');

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      width: 1080px;
      background-color: #0b121e;
      font-family: 'Plus Jakarta Sans', system-ui, -apple-system, sans-serif;
      color: #ffffff;
      padding: 38px 48px 32px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      -webkit-font-smoothing: antialiased;
    }

    .header-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
    }
    .header-left .title-sub {
      font-size: 28px;
      font-weight: 800;
      letter-spacing: 0.5px;
      color: #ffffff;
      line-height: 1.15;
    }
    .header-left .title-main {
      font-size: 42px;
      font-weight: 900;
      letter-spacing: 0.5px;
      color: #ffffff;
      line-height: 1.15;
    }
    .header-right {
      text-align: right;
    }
    .header-right .city {
      font-size: 32px;
      font-weight: 800;
      color: #ffffff;
      line-height: 1.2;
    }
    .header-right .date-box {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      gap: 8px;
      font-size: 24px;
      font-weight: 600;
      color: #cbd5e1;
      margin-top: 4px;
    }
    .station-badge {
      text-align: center;
      font-size: 26px;
      font-weight: 700;
      color: #ffffff;
      margin-top: 14px;
      margin-bottom: 14px;
    }

    .status-banner {
      background: $faixaBg;
      border: 2px solid $faixaBorder;
      border-radius: 18px;
      padding: 16px 20px;
      text-align: center;
    }
    .status-banner .status-title {
      font-size: 42px;
      font-weight: 900;
      color: $faixaCor;
      letter-spacing: 1px;
      line-height: 1.1;
      text-transform: uppercase;
    }
    .status-banner .status-sub {
      font-size: 21px;
      font-weight: 700;
      color: #ffffff;
      margin-top: 6px;
    }

    .gauge-wrapper {
      margin-top: 12px;
      margin-bottom: 2px;
    }
    .gauge-bar {
      display: flex;
      width: 100%;
      height: 18px;
      gap: 6px;
    }
    .gauge-seg {
      flex: 1;
      height: 100%;
    }
    .seg-boa     { background: #22c55e; border-top-left-radius: 9px; border-bottom-left-radius: 9px; }
    .seg-mod     { background: #eab308; }
    .seg-ruim    { background: #ea580c; }
    .seg-mruim   { background: #ef4444; }
    .seg-pessima { background: #a855f7; border-top-right-radius: 9px; border-bottom-right-radius: 9px; }

    .gauge-pointer-track {
      position: relative;
      width: 100%;
      height: 20px;
      margin-top: 4px;
    }
    .gauge-pointer {
      position: absolute;
      left: ${pointerPct}%;
      transform: translateX(-50%);
      line-height: 1;
    }

    .cards-grid {
      display: grid;
      grid-template-columns: 1.15fr 1.15fr 1.1fr;
      gap: 16px;
      margin-top: 10px;
    }
    .card-box {
      background: #131e2f;
      border: 1.5px solid #1e2c40;
      border-radius: 20px;
      padding: 20px 18px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-height: 190px;
    }
    .card-header {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 18px;
      font-weight: 800;
      color: #cbd5e1;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .card-header.center {
      justify-content: center;
    }
    .card-value {
      font-size: 46px;
      font-weight: 900;
      color: #ffffff;
      line-height: 1.1;
      margin: 8px 0 6px;
    }
    .card-value small {
      font-size: 22px;
      font-weight: 700;
      color: #cbd5e1;
      margin-left: 3px;
    }
    .card-note {
      font-size: 15px;
      color: #94a3b8;
      font-weight: 600;
      line-height: 1.3;
    }

    .clima-rows {
      display: flex;
      flex-direction: column;
      gap: 2px;
      margin: 4px 0 6px;
    }
    .clima-row {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 8px;
      font-size: 34px;
      font-weight: 900;
      color: #ffffff;
      line-height: 1.2;
    }
    .clima-row.umid {
      font-size: 26px;
      font-weight: 700;
    }

    .chart-box {
      background: #131e2f;
      border: 1.5px solid #1e2c40;
      border-radius: 22px;
      padding: 18px 20px 10px;
    }

    .rec-box {
      background: #131e2f;
      border: 1.5px solid #1e2c40;
      border-radius: 18px;
      padding: 18px 22px;
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .rec-icon {
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .rec-text {
      font-size: 18px;
      line-height: 1.4;
      color: #ffffff;
      font-weight: 500;
    }
    .rec-text strong {
      font-weight: 800;
    }

    .footer-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
      color: #94a3b8;
      padding: 0 4px;
    }
  </style>
</head>
<body>

  <!-- 1. TOPO -->
  <div>
    <div class="header-top">
      <div class="header-left">
        <div class="title-sub">BOLETIM DI&Aacute;RIO DA</div>
        <div class="title-main">QUALIDADE DO AR</div>
      </div>
      <div class="header-right">
        <div class="city">Santar&eacute;m (PA)</div>
        <div class="date-box">
          $svgCalendar <span>$dataFmt</span>
        </div>
      </div>
    </div>
    <div class="station-badge">Esta&ccedil;&atilde;o de Santar&eacute;m - PA</div>
  </div>

  <!-- 2. STATUS BANNER (IQAr 24h — CONAMA 506/2024 & Guia MMA 2026) -->
  <div class="status-banner">
    <div class="status-title">$faixaTexto</div>
    <div class="status-sub">IQAr (24h): $mediaIqStr (CONAMA 506/2024 &amp; Guia MMA 2026 · $totalHorasValidas h v&aacute;lidas)</div>
  </div>

  <!-- 3. GAUGE BAR -->
  <div class="gauge-wrapper">
    <div class="gauge-bar">
      <div class="gauge-seg seg-boa"></div>
      <div class="gauge-seg seg-mod"></div>
      <div class="gauge-seg seg-ruim"></div>
      <div class="gauge-seg seg-mruim"></div>
      <div class="gauge-seg seg-pessima"></div>
    </div>
    <div class="gauge-pointer-track">
      <div class="gauge-pointer">$svgPointer</div>
    </div>
  </div>

  <!-- 4. GRID DE 3 CARDS -->
  <div class="cards-grid">
    <div class="card-box">
      <div class="card-header">
        $svgWind <span>M&Eacute;DIA DI&Aacute;RIA</span>
      </div>
      <div class="card-value">$mediaDiariaStr <small>&micro;g/m&sup3;</small></div>
      <div class="card-note">$omsNota</div>
    </div>

    <div class="card-box">
      <div class="card-header">
        $svgAlert <span>M&Aacute;XIMA HOR&Aacute;RIA</span>
      </div>
      <div class="card-value">$picoValorStr <small>&micro;g/m&sup3;</small></div>
      <div class="card-note">Registro hor&aacute;rio &agrave;s $horaPico (n&atilde;o equivale a IQAr)</div>
    </div>

    <div class="card-box">
      <div class="card-header center">
        <span>CLIMA</span>
      </div>
      <div class="clima-rows">
        <div class="clima-row">$svgThermometer <span>$maxTempStr&deg;C</span></div>
        <div class="clima-row umid">$svgDrop <span>$minUr% umid.</span></div>
      </div>
      <div class="card-note" style="text-align: center;">$climaFrase</div>
    </div>
  </div>

  <!-- 5. GRÁFICO HISTÓRICO -->
  <div class="chart-box">
    $chartSvg
  </div>

  <!-- 6. RECOMENDAÇÕES -->
  <div class="rec-box">
    <div class="rec-icon">$svgBulb</div>
    <div class="rec-text">
      <strong>RECOMENDA&Ccedil;&Otilde;ES:</strong> $recomendacaoHtml
    </div>
  </div>

  <!-- 7. RODAPÉ -->
  <div class="footer-bar">
    <div>Fonte: Rede FioAres (Fiocruz / MMA / Ufopa) &bull; Dados preliminares sujeitos &agrave; valida&ccedil;&atilde;o</div>
    <div>IQAr (CONAMA 506/2024) independente de Epis&oacute;dios Cr&iacute;ticos (CONAMA 518/2026)</div>
  </div>

</body>
</html>
"@

$tempHtml = "C:\ProgramData\boletim_temp\boletim_exato.html"
$tempPng = "C:\ProgramData\boletim_temp\boletim_exato.png"

$utf8Bom = New-Object System.Text.UTF8Encoding($true)
[System.IO.File]::WriteAllText($tempHtml, $html, $utf8Bom)

$chromePath = "C:\Program Files\Google\Chrome\Application\chrome.exe"
if (-not (Test-Path $chromePath)) {
    $chromePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
}

$fileUri = "file:///" + ($tempHtml -replace '\\', '/')
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $chromePath
$psi.Arguments = "--headless --disable-gpu --no-sandbox --screenshot=`"$tempPng`" --window-size=1080,1380 `"$fileUri`""
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.UseShellExecute = $false

$proc = [System.Diagnostics.Process]::Start($psi)
$proc.WaitForExit(15000)

$finalPng = Join-Path $ScriptDir "boletim_santarem_latest.png"
Copy-Item $tempPng $finalPng -Force
Write-Host "Renderizado com sucesso em $finalPng"

# Legenda para WhatsApp
$legenda = @"
📊 *RESUMO DA QUALIDADE DO AR — SANTARÉM (PA)*
*Referência: $dataFmt • Estação Ufopa Campus Tapajós ($totalHorasValidas h válidas)*

🟢 *IQAr (24h — CONAMA 506/2024 & Guia MMA 2026):* $faixaTextoTxt ($mediaIqStr)
💨 *Média de 24h (MP₂,₅):* $mediaDiariaStr µg/m³ ($omsNotaTxt)
📈 *Máxima Horária (registro pontual):* $picoValorStr µg/m³ (às $horaPico)
🌡️ *Clima:* $maxTempStr°C | 💧 $minUr% umidade

📋 *Referências para Episódios Críticos (CONAMA 518/2026 — seção independente do IQAr):*
$crit518Txt

💡 *ORIENTAÇÕES (base IQAr 24h):*
$recomendacaoTxt

📍 *Fonte:* Rede FioAres (Fiocruz / MMA / Ufopa) — dados preliminares sujeitos à validação técnica.
🌐 *Painel 24h:* https://airqualitystmufopa.pages.dev/

---
#Santarem #Tapajos #QualidadeDoAr #FioAres #Ufopa #MeioAmbiente #STM #SantarémPA
"@

$finalTxt = Join-Path $ScriptDir "boletim_legenda_latest.txt"
[System.IO.File]::WriteAllText($finalTxt, $legenda, $utf8Bom)

# Envio WhatsApp
$configFile = Join-Path $ScriptDir "config_alertas.json"
$config = [System.IO.File]::ReadAllText($configFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json

$idInst = "$($config.whatsapp.green_api.id_instance)".Trim()
$tokInst = "$($config.whatsapp.green_api.api_token_instance)".Trim()

if ($EnviarWhatsApp -and $idInst -and $tokInst) {
    $destinatarios = @()
    if ($config.whatsapp.green_api.grupo_chat_id -and "$($config.whatsapp.green_api.grupo_chat_id)".Trim() -ne "") {
        $destinatarios += "$($config.whatsapp.green_api.grupo_chat_id)".Trim()
    }
    if ($config.whatsapp.green_api.destinatarios) {
        foreach ($d in $config.whatsapp.green_api.destinatarios) {
            if ($d -and $destinatarios -notcontains "$d".Trim()) {
                $destinatarios += "$d".Trim()
            }
        }
    }

    $apiUrl = "https://api.green-api.com/waInstance$idInst/sendFileByUpload/$tokInst"
    Add-Type -AssemblyName System.Net.Http

    foreach ($dest in $destinatarios) {
        $cleanChat = "$dest".Trim()
        if ($cleanChat -notmatch '@') { $cleanChat = "$cleanChat@c.us" }

        Write-Host "Enviando para $cleanChat via Green-API..." -ForegroundColor Cyan
        try {
            $client = New-Object System.Net.Http.HttpClient
            $client.Timeout = [System.TimeSpan]::FromSeconds(45)
            $form = New-Object System.Net.Http.MultipartFormDataContent

            $chatContent = New-Object System.Net.Http.StringContent($cleanChat)
            $form.Add($chatContent, "chatId")

            $capContent = New-Object System.Net.Http.StringContent($legenda, [System.Text.Encoding]::UTF8)
            $form.Add($capContent, "caption")

            $fileStream = [System.IO.File]::OpenRead($finalPng)
            $fileContent = New-Object System.Net.Http.StreamContent($fileStream)
            $fileContent.Headers.ContentType = New-Object System.Net.Http.Headers.MediaTypeHeaderValue("image/png")
            $form.Add($fileContent, "file", "boletim_santarem_01112026.png")

            $resp = $client.PostAsync($apiUrl, $form).Result
            $fileStream.Close()

            if ($resp.IsSuccessStatusCode) {
                Write-Host "[OK] Entregue com sucesso para $cleanChat!" -ForegroundColor Green
            } else {
                Write-Host "[ERRO] Status $($resp.StatusCode) para $cleanChat" -ForegroundColor Red
            }
        } catch {
            Write-Host "[ERRO] $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}

