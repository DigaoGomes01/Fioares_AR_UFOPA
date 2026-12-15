# =============================================================================
# CONSULTA DE MÉTRICAS — REDE FIOARES BRASIL (SITE CLOUDFLARE PAGES + GITHUB)
# Uso: .\consultar_metricas.ps1 [-Dias 30] [-Json]
# =============================================================================
param(
    [int]$Dias = 30,
    [string]$SiteUrl = "https://airqualitystmufopa.pages.dev",
    [string]$GithubRepo = "DigaoGomes01/Fioares_AR_UFOPA",
    [switch]$Json
)

$ErrorActionPreference = 'Continue'
$BaseDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Carrega METRICS_API_KEY da variável de ambiente ou do arquivo .env local
$MetricsKey = $env:METRICS_API_KEY
if (-not $MetricsKey) {
    $envPath = Join-Path $BaseDir ".env"
    if (Test-Path $envPath) {
        foreach ($line in (Get-Content -Path $envPath -Encoding UTF8)) {
            $trim = $line.Trim()
            if (-not $trim -or $trim.StartsWith("#")) { continue }
            if ($trim -match '^METRICS_API_KEY\s*=\s*(.+)$') {
                $MetricsKey = $Matches[1].Trim().Trim('"').Trim("'")
                break
            }
        }
    }
}

$siteData = $null
$siteError = $null

# 2. Consulta endpoint privado no Cloudflare Pages (/api-metricas/resumo)
if (-not $MetricsKey) {
    $siteError = "METRICS_API_KEY não encontrada no arquivo .env local."
} else {
    $endpoint = "$($SiteUrl.TrimEnd('/'))/api-metricas/resumo?dias=$Dias"
    try {
        $resp = Invoke-WebRequest -Uri $endpoint -Headers @{
            "Authorization" = "Bearer $MetricsKey"
            "Accept"        = "application/json"
        } -UseBasicParsing -TimeoutSec 20
        $contentType = "$($resp.Headers['Content-Type'])"
        if ($contentType -notmatch 'application/json') {
            $siteError = "O novo _worker.js ainda não foi publicado em $SiteUrl (faça o deploy do site_fioares.zip ou push para o Cloudflare Pages)."
        } else {
            $siteData = $resp.Content | ConvertFrom-Json
        }
    } catch {
        $statusCode = $null
        $respBody = $null
        if ($_.Exception.Response) {
            try { $statusCode = [int]$_.Exception.Response.StatusCode } catch {}
            try {
                $stream = $_.Exception.Response.GetResponseStream()
                $reader = New-Object System.IO.StreamReader($stream)
                $respBody = $reader.ReadToEnd()
            } catch {}
        }
        if ($respBody) {
            try {
                $parsedErr = $respBody | ConvertFrom-Json
                if ($parsedErr.error) { $siteError = "HTTP $statusCode - $($parsedErr.error)" }
            } catch {
                $siteError = "HTTP $statusCode - $respBody"
            }
        }
        if (-not $siteError) {
            $siteError = "Falha ao consultar $endpoint ($($_.Exception.Message))"
        }
    }
}

# 3. Consulta estatísticas do GitHub (se gh CLI estiver disponível)
$ghData = $null
if (Get-Command gh -ErrorAction SilentlyContinue) {
    try {
        $viewsRaw = gh api "repos/$GithubRepo/traffic/views" 2>$null
        $clonesRaw = gh api "repos/$GithubRepo/traffic/clones" 2>$null
        $releasesRaw = gh api "repos/$GithubRepo/releases" 2>$null
        $repoRaw = gh api "repos/$GithubRepo" 2>$null

        if ($viewsRaw -and $clonesRaw) {
            $viewsObj = $viewsRaw | ConvertFrom-Json
            $clonesObj = $clonesRaw | ConvertFrom-Json
            $repoObj = if ($repoRaw) { $repoRaw | ConvertFrom-Json } else { $null }
            $releasesObj = if ($releasesRaw) { $releasesRaw | ConvertFrom-Json } else { @() }

            $releaseDownloads = 0
            $releaseList = @()
            foreach ($rel in $releasesObj) {
                $dl = 0
                foreach ($asset in $rel.assets) {
                    $dl += [int]$asset.download_count
                }
                $releaseDownloads += $dl
                $releaseList += [PSCustomObject]@{
                    tag       = $rel.tag_name
                    downloads = $dl
                }
            }

            $ghData = [PSCustomObject]@{
                repo              = $GithubRepo
                stars             = if ($repoObj) { [int]$repoObj.stargazers_count } else { 0 }
                forks             = if ($repoObj) { [int]$repoObj.forks_count } else { 0 }
                views_14d         = [int]$viewsObj.count
                unique_views_14d  = [int]$viewsObj.uniques
                clones_14d        = [int]$clonesObj.count
                unique_clones_14d = [int]$clonesObj.uniques
                release_downloads = $releaseDownloads
                releases          = $releaseList
            }
        }
    } catch {}
}

if ($Json) {
    [PSCustomObject]@{
        site       = $siteData
        site_error = $siteError
        github     = $ghData
    } | ConvertTo-Json -Depth 8
    exit 0
}

Write-Host ""
Write-Host "=========================================================================" -ForegroundColor Cyan
Write-Host "  MÉTRICAS REDE FIOARES BRASIL — ACESSOS E DOWNLOADS" -ForegroundColor Green
Write-Host "  Site:   $SiteUrl" -ForegroundColor Gray
Write-Host "  GitHub: https://github.com/$GithubRepo" -ForegroundColor Gray
Write-Host "=========================================================================" -ForegroundColor Cyan

Write-Host "`n[1] SITE PUBLICADO (CLOUDFLARE PAGES / D1)" -ForegroundColor Yellow
if ($siteError) {
    Write-Host "  [!] Indisponível: $siteError" -ForegroundColor Red
} elseif ($siteData) {
    $t = $siteData.totals
    $h = $siteData.today
    $s7 = $siteData.last_7_days
    $s30 = $siteData.last_30_days
    $desde = if ($siteData.first_day) { $siteData.first_day } else { "ainda sem registros" }

    Write-Host "  Período registrado desde: $desde (fuso $($siteData.timezone))" -ForegroundColor Gray
    Write-Host ""
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "Janela", "Visitas", "Únicos/dia", "Downloads", "Baixaram(ún.)") -ForegroundColor White
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "------------------------", "----------", "------------", "------------", "--------------") -ForegroundColor DarkGray
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "Hoje ($($h.day))", $h.visits, $h.unique_visitors, $h.downloads, $h.unique_downloaders)
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "Últimos 7 dias", $s7.visits, $s7.unique_visitors, $s7.downloads, $s7.unique_downloaders)
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "Últimos 30 dias", $s30.visits, $s30.unique_visitors, $s30.downloads, $s30.unique_downloaders)
    Write-Host ("  {0,-24} {1,10} {2,12} {3,12} {4,14}" -f "TOTAL GERAL", $t.visits, $t.unique_visitors, $t.downloads, $t.unique_downloaders) -ForegroundColor Green

    Write-Host "`n  Detalhamento total por ação:" -ForegroundColor Cyan
    Write-Host "    - Visitas ao painel principal: $($t.page_view)"
    Write-Host "    - Visitas ao painel 3D:        $($t.page_view_3d)"
    Write-Host "    - Downloads CSV (botão site):  $($t.download_csv_panel)"
    Write-Host "    - Downloads CSV (URL direta):  $($t.download_csv_direct)"
    Write-Host "    - Downloads Story PNG:         $($t.download_story_png)"
    Write-Host "    - Compartilhamentos Story:     $($t.share_story)"
    Write-Host "    - Instalações do App (PWA):    $($t.pwa_install)"
    Write-Host "    - Cópias de Citação ABNT:      $($t.citation_copy)"

    if ($siteData.daily -and $siteData.daily.Count -gt 0) {
        Write-Host "`n  Histórico diário (últimos $($siteData.daily.Count) dias com atividade):" -ForegroundColor Cyan
        Write-Host ("    {0,-12} {1,8} {2,8} {3,10} {4,8} {5,8} {6,8}" -f "Dia", "Visitas", "Únicos", "Downloads", "CSV", "Story", "PWA") -ForegroundColor White
        foreach ($d in ($siteData.daily | Select-Object -First 14)) {
            $csvTot = ([int]$d.download_csv_panel) + ([int]$d.download_csv_direct)
            Write-Host ("    {0,-12} {1,8} {2,8} {3,10} {4,8} {5,8} {6,8}" -f $d.day, $d.visits, $d.unique_visitors, $d.downloads, $csvTot, $d.download_story_png, $d.pwa_install)
        }
    }
}

Write-Host "`n[2] GITHUB ($GithubRepo)" -ForegroundColor Yellow
if ($ghData) {
    Write-Host "  - Visualizações (14 dias):  $($ghData.views_14d) ($($ghData.unique_views_14d) visitantes únicos)"
    Write-Host "  - Clones (14 dias):         $($ghData.clones_14d) ($($ghData.unique_clones_14d) clonadores únicos)"
    Write-Host "  - Downloads de Releases:    $($ghData.release_downloads) no total"
    Write-Host "  - Stars / Forks:            $($ghData.stars) stars · $($ghData.forks) forks"
} else {
    Write-Host "  [!] GitHub CLI (gh) indisponível ou sem autenticação." -ForegroundColor DarkYellow
}
Write-Host ""
