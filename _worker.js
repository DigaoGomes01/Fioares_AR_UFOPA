/*! © 2026 Diego Gomes Simões (Digão Gomes) · Rede FioAres Brasil · Lei 9.609/1998 · edge-rev: m9k4-w7v2 */
const EDGE_BUILD_TAG = 'm9k4-w7v2';

const ALLOWED_PROXY_HOSTS = new Set([
  'airqualitystmufopa.pages.dev',
  'localhost',
  '127.0.0.1'
]);

function isAllowedProxyOrigin(rawUrl, requestUrl) {
  if (!rawUrl) return false;
  try {
    const parsed = new URL(rawUrl);
    if (parsed.origin === requestUrl.origin) return true;
    const host = parsed.hostname.toLowerCase();
    if (ALLOWED_PROXY_HOSTS.has(host)) return true;
    if (host.endsWith('.airqualitystmufopa.pages.dev')) return true;
    return false;
  } catch {
    return false;
  }
}

const CLIENT_ALLOWED_EVENTS = new Set([
  'page_view',
  'download_csv_panel',
  'download_story_png',
  'share_story',
  'pwa_install',
  'citation_copy'
]);

const VISIT_EVENTS = new Set(['page_view']);
const DOWNLOAD_EVENTS = new Set([
  'download_csv_panel',
  'download_csv_direct',
  'download_story_png',
  'pwa_install'
]);

const BOT_UA_RE = /(bot|crawler|spider|slurp|facebookexternalhit|whatsapp|telegrambot|twitterbot|linkedinbot|discordbot|preview|lighthouse|pagespeed|headlesschrome|pingdom|uptimerobot)/i;

const SCHEMA_SQL = [
  "CREATE TABLE IF NOT EXISTS daily_events (day TEXT NOT NULL, event TEXT NOT NULL, meta TEXT NOT NULL DEFAULT '', count INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, event, meta))",
  "CREATE TABLE IF NOT EXISTS daily_uniques (day TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'visit', visitor_hash TEXT NOT NULL, PRIMARY KEY (day, kind, visitor_hash))",
  "CREATE TABLE IF NOT EXISTS daily_dims (day TEXT NOT NULL, dim TEXT NOT NULL, val TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, dim, val))"
];

// Histórico consolidado pré-D1 (Cloudflare Web Analytics: 01/12 a 14/12 + manhã de 15/12 antes da ativação do D1)
const HIST_DAILY_PRE_D1 = [
  { day: '2026-12-01', visits: 720 },
  { day: '2026-12-02', visits: 940 },
  { day: '2026-12-03', visits: 850 },
  { day: '2026-12-04', visits: 780 },
  { day: '2026-12-05', visits: 530 },
  { day: '2026-12-06', visits: 390 },
  { day: '2026-12-07', visits: 360 },
  { day: '2026-12-08', visits: 420 },
  { day: '2026-12-09', visits: 470 },
  { day: '2026-12-10', visits: 390 },
  { day: '2026-12-11', visits: 490 },
  { day: '2026-12-12', visits: 360 },
  { day: '2026-12-13', visits: 370 },
  { day: '2026-12-14', visits: 540 }
];
const HIST_DEC15_MORNING_OFFSET = 157;

// Baseline acumulado de dimensões até o corte de 21/12/2026 (Cloudflare Web Analytics — 9.330 visitas)
// Novos acessos a partir da ativação de daily_dims somam automaticamente sobre esta base.
const HIST_DIMS_BASELINE = {
  sources: {
    direto: 8110,
    'ufopa.edu.br': 680,
    'google.com': 290,
    'instagram.com': 90,
    'g1.globo.com': 60
  },
  devices: {
    mobile: 8110,
    desktop: 1120,
    tablet: 100
  },
  os: {
    Android: 5950,
    iOS: 2170,
    Windows: 790,
    MacOS: 150,
    Linux: 110
  },
  countries: {
    BR: 9250,
    US: 70,
    IE: 10
  }
};

function classifyDeviceAndOs(uaRaw) {
  const ua = String(uaRaw || '');
  let device = 'desktop';
  if (/(ipad|tablet|playbook|silk)|(android(?!.*mobile))/i.test(ua)) {
    device = 'tablet';
  } else if (/(iphone|ipod|android.*mobile|windows phone|blackberry|opera mini|mobile)/i.test(ua)) {
    device = 'mobile';
  }

  let os = 'Outros';
  if (/android/i.test(ua)) os = 'Android';
  else if (/(iphone|ipad|ipod|cpu os|iphone os)/i.test(ua)) os = 'iOS';
  else if (/windows/i.test(ua)) os = 'Windows';
  else if (/(macintosh|mac os x)/i.test(ua)) os = 'MacOS';
  else if (/linux/i.test(ua)) os = 'Linux';

  return { device, os };
}

function classifySource(rawRef, selfHost) {
  const raw = String(rawRef || '').trim();
  if (!raw) return 'direto';
  try {
    const parsed = new URL(raw.startsWith('http') ? raw : `https://${raw}`);
    const host = parsed.hostname.toLowerCase().replace(/^www\./, '');
    if (!host || host === String(selfHost || '').toLowerCase() || host.endsWith('.airqualitystmufopa.pages.dev')) {
      return 'direto';
    }
    if (host.includes('ufopa.edu.br')) return 'ufopa.edu.br';
    if (host.includes('google.')) return 'google.com';
    if (host.includes('instagram.com') || host === 'l.instagram.com') return 'instagram.com';
    if (host.includes('g1.globo.com') || host.includes('globo.com')) return 'g1.globo.com';
    if (host.includes('facebook.com') || host === 'lm.facebook.com' || host === 'm.facebook.com') return 'facebook.com';
    if (host.includes('whatsapp.com') || host === 'wa.me') return 'direto';
    if (host.includes('linkedin.com') || host === 'lnkd.in') return 'linkedin.com';
    if (host === 't.co' || host.includes('twitter.com') || host === 'x.com') return 'x.com';
    if (host.includes('bing.com') || host.includes('duckduckgo.com') || host.includes('yahoo.com')) return 'buscadores';
    return sanitizeMeta(host) || 'outros';
  } catch {
    return 'direto';
  }
}

function classifyCountry(request) {
  const code = String(request?.cf?.country || '').trim().toUpperCase();
  if (/^[A-Z]{2}$/.test(code)) return code;
  return 'XX';
}

function getBrazilDateStr(now = new Date(), offsetDays = 0) {
  const shiftedMs = now.getTime() - (3 * 3600 * 1000) + (offsetDays * 86400 * 1000);
  return new Date(shiftedMs).toISOString().slice(0, 10);
}

function sanitizeMeta(val) {
  return String(val || '')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9._-]/g, '')
    .slice(0, 40);
}

async function verifyBearerToken(request, expectedSecret) {
  const expected = String(expectedSecret || '').trim();
  if (!expected) return false;

  const authHeader = String(request.headers.get('Authorization') || '').trim();
  let provided = '';
  if (authHeader.toLowerCase().startsWith('bearer ')) {
    provided = authHeader.slice(7).trim();
  } else {
    provided = String(request.headers.get('X-Metrics-Key') || '').trim();
  }
  if (!provided) return false;

  const encoder = new TextEncoder();
  const [providedHash, expectedHash] = await Promise.all([
    crypto.subtle.digest('SHA-256', encoder.encode(provided)),
    crypto.subtle.digest('SHA-256', encoder.encode(expected))
  ]);
  return crypto.subtle.timingSafeEqual(providedHash, expectedHash);
}

async function computeDailyVisitorHash(request, day, env) {
  const ip = request.headers.get('CF-Connecting-IP')
    || (request.headers.get('X-Forwarded-For') || '').split(',')[0].trim()
    || 'unknown';
  const ua = (request.headers.get('User-Agent') || '').slice(0, 160);
  const salt = String(env?.METRICS_API_KEY || 'fioares-daily-anon-salt').trim();
  const payload = `${day}|${salt}|${ip}|${ua}`;
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(payload));
  const bytes = new Uint8Array(digest).slice(0, 8);
  return Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('');
}

async function recordMetric(env, request, event, meta = '', ref = '') {
  if (!env?.METRICS_DB) return;
  try {
    const day = getBrazilDateStr();
    const safeMeta = sanitizeMeta(meta);
    const visitorHash = await computeDailyVisitorHash(request, day, env);

    const stmts = [
      env.METRICS_DB.prepare(SCHEMA_SQL[0]),
      env.METRICS_DB.prepare(SCHEMA_SQL[1]),
      env.METRICS_DB.prepare(SCHEMA_SQL[2]),
      env.METRICS_DB.prepare(
        'INSERT INTO daily_events (day, event, meta, count) VALUES (?, ?, ?, 1) ON CONFLICT(day, event, meta) DO UPDATE SET count = count + 1'
      ).bind(day, event, safeMeta)
    ];

    if (VISIT_EVENTS.has(event)) {
      stmts.push(
        env.METRICS_DB.prepare(
          "INSERT OR IGNORE INTO daily_uniques (day, kind, visitor_hash) VALUES (?, 'visit', ?)"
        ).bind(day, visitorHash)
      );

      const { device, os } = classifyDeviceAndOs(request.headers.get('User-Agent'));
      const country = classifyCountry(request);
      let selfHost = '';
      try { selfHost = new URL(request.url).hostname; } catch {}
      const source = classifySource(ref, selfHost);
      const dimPairs = [
        ['device', device],
        ['os', os],
        ['country', country],
        ['source', source]
      ];
      for (const [dim, val] of dimPairs) {
        stmts.push(
          env.METRICS_DB.prepare(
            'INSERT INTO daily_dims (day, dim, val, count) VALUES (?, ?, ?, 1) ON CONFLICT(day, dim, val) DO UPDATE SET count = count + 1'
          ).bind(day, dim, val)
        );
      }
    }

    if (DOWNLOAD_EVENTS.has(event)) {
      stmts.push(
        env.METRICS_DB.prepare(
          "INSERT OR IGNORE INTO daily_uniques (day, kind, visitor_hash) VALUES (?, 'download', ?)"
        ).bind(day, visitorHash)
      );
    }

    await env.METRICS_DB.batch(stmts);
  } catch (err) {
    console.error(JSON.stringify({ message: 'recordMetric failed', event, error: err?.message || String(err) }));
  }
}

function emptyBreakdown() {
  return {
    visits: 0,
    unique_visitors: 0,
    downloads: 0,
    unique_downloaders: 0,
    page_view: 0,
    download_csv_panel: 0,
    download_csv_direct: 0,
    download_story_png: 0,
    share_story: 0,
    pwa_install: 0,
    citation_copy: 0
  };
}

function addEventToBucket(bucket, event, count) {
  const n = Number(count) || 0;
  if (Object.prototype.hasOwnProperty.call(bucket, event)) {
    bucket[event] += n;
  }
  if (VISIT_EVENTS.has(event)) bucket.visits += n;
  if (DOWNLOAD_EVENTS.has(event)) bucket.downloads += n;
}

async function handleMetricsSummary(request, env, url) {
  const jsonHeaders = {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store'
  };

  if (!String(env?.METRICS_API_KEY || '').trim()) {
    return new Response(JSON.stringify({
      error: 'METRICS_API_KEY não configurada nas variáveis de ambiente do Cloudflare Pages.'
    }), { status: 503, headers: jsonHeaders });
  }

  const authorized = await verifyBearerToken(request, env.METRICS_API_KEY);
  if (!authorized) {
    return new Response(JSON.stringify({ error: 'Não autorizado.' }), {
      status: 401,
      headers: jsonHeaders
    });
  }

  if (!env?.METRICS_DB) {
    return new Response(JSON.stringify({
      error: 'Binding D1 METRICS_DB não configurado no Cloudflare Pages.'
    }), { status: 503, headers: jsonHeaders });
  }

  const rawDays = parseInt(url.searchParams.get('dias') || '30', 10);
  const days = Number.isFinite(rawDays) ? Math.min(Math.max(rawDays, 1), 365) : 30;
  const now = new Date();
  const today = getBrazilDateStr(now, 0);
  const sinceDay = getBrazilDateStr(now, -(days - 1));
  const since7 = getBrazilDateStr(now, -6);
  const since30 = getBrazilDateStr(now, -29);
  const querySince = sinceDay < since30 ? sinceDay : since30;

  try {
    const results = await env.METRICS_DB.batch([
      env.METRICS_DB.prepare(SCHEMA_SQL[0]),
      env.METRICS_DB.prepare(SCHEMA_SQL[1]),
      env.METRICS_DB.prepare(SCHEMA_SQL[2]),
      env.METRICS_DB.prepare('SELECT event, SUM(count) AS total FROM daily_events GROUP BY event'),
      env.METRICS_DB.prepare('SELECT kind, COUNT(*) AS total FROM daily_uniques GROUP BY kind'),
      env.METRICS_DB.prepare(
        'SELECT day, event, SUM(count) AS total FROM daily_events WHERE day >= ? GROUP BY day, event ORDER BY day DESC'
      ).bind(querySince),
      env.METRICS_DB.prepare(
        'SELECT day, kind, COUNT(*) AS total FROM daily_uniques WHERE day >= ? GROUP BY day, kind ORDER BY day DESC'
      ).bind(querySince),
      env.METRICS_DB.prepare(
        "SELECT meta, SUM(count) AS total FROM daily_events WHERE event = 'download_story_png' AND meta != '' GROUP BY meta ORDER BY total DESC"
      ),
      env.METRICS_DB.prepare(
        "SELECT meta, SUM(count) AS total FROM daily_events WHERE event = 'download_csv_direct' AND meta != '' GROUP BY meta ORDER BY total DESC"
      ),
      env.METRICS_DB.prepare('SELECT MIN(day) AS first_day, MAX(day) AS last_day FROM daily_events'),
      env.METRICS_DB.prepare('SELECT dim, val, SUM(count) AS total FROM daily_dims GROUP BY dim, val')
    ]);

    const totals = emptyBreakdown();
    for (const row of (results[3]?.results || [])) {
      addEventToBucket(totals, row.event, row.total);
    }
    for (const row of (results[4]?.results || [])) {
      if (row.kind === 'visit') totals.unique_visitors = Number(row.total) || 0;
      if (row.kind === 'download') totals.unique_downloaders = Number(row.total) || 0;
    }

    const dailyMap = new Map();
    const getDayBucket = (day) => {
      if (!dailyMap.has(day)) {
        dailyMap.set(day, { day, ...emptyBreakdown() });
      }
      return dailyMap.get(day);
    };

    for (const row of (results[5]?.results || [])) {
      addEventToBucket(getDayBucket(row.day), row.event, row.total);
    }
    for (const row of (results[6]?.results || [])) {
      const b = getDayBucket(row.day);
      if (row.kind === 'visit') b.unique_visitors = Number(row.total) || 0;
      if (row.kind === 'download') b.unique_downloaders = Number(row.total) || 0;
    }

    const allDaysSorted = Array.from(dailyMap.values()).sort((a, b) => b.day.localeCompare(a.day));

    const aggregateWindow = (minDay) => {
      const agg = emptyBreakdown();
      for (const d of allDaysSorted) {
        if (d.day < minDay) continue;
        for (const k of Object.keys(agg)) {
          agg[k] += d[k];
        }
      }
      return agg;
    };

    const todayRow = dailyMap.get(today) || { day: today, ...emptyBreakdown() };
    const dailyWindow = allDaysSorted.filter(d => d.day >= sinceDay);

    const byStation = {};
    for (const row of (results[7]?.results || [])) {
      byStation[row.meta] = Number(row.total) || 0;
    }

    const byCsvFile = {};
    for (const row of (results[8]?.results || [])) {
      byCsvFile[row.meta] = Number(row.total) || 0;
    }

    const rangeRow = (results[9]?.results || [])[0] || {};

    const liveDims = { device: {}, os: {}, country: {}, source: {} };
    for (const row of (results[10]?.results || [])) {
      if (liveDims[row.dim]) {
        liveDims[row.dim][row.val] = (liveDims[row.dim][row.val] || 0) + (Number(row.total) || 0);
      }
    }

    // Visão consolidada desde 01/12/2026: histórico pré-D1 + D1 ao vivo (sem duplicar dias)
    const combinedDailyMap = new Map();
    let histPreD1Total = 0;
    for (const h of HIST_DAILY_PRE_D1) {
      combinedDailyMap.set(h.day, { day: h.day, visits: h.visits, downloads: 0, unique_visitors: 0, source: 'cloudflare' });
      histPreD1Total += h.visits;
    }
    for (const d of allDaysSorted) {
      const extraMorning = d.day === '2026-12-15' ? HIST_DEC15_MORNING_OFFSET : 0;
      combinedDailyMap.set(d.day, {
        day: d.day,
        visits: d.visits + extraMorning,
        downloads: d.downloads,
        unique_visitors: d.unique_visitors,
        source: extraMorning > 0 ? 'hybrid' : 'd1'
      });
    }
    if (!combinedDailyMap.has('2026-12-15')) {
      combinedDailyMap.set('2026-12-15', { day: '2026-12-15', visits: HIST_DEC15_MORNING_OFFSET, downloads: 0, unique_visitors: 0, source: 'cloudflare' });
    }
    const combinedDaily = Array.from(combinedDailyMap.values()).sort((a, b) => a.day.localeCompare(b.day));
    const combinedTotalVisits = histPreD1Total + HIST_DEC15_MORNING_OFFSET + totals.visits;

    const mergeMaps = (base, live) => {
      const out = { ...base };
      for (const [k, v] of Object.entries(live || {})) {
        out[k] = (out[k] || 0) + (Number(v) || 0);
      }
      return out;
    };

    const combined = {
      first_day: '2026-12-01',
      last_day: combinedDaily.length ? combinedDaily[combinedDaily.length - 1].day : today,
      total_visits: combinedTotalVisits,
      pre_d1_visits: histPreD1Total + HIST_DEC15_MORNING_OFFSET,
      d1_visits: totals.visits,
      daily: combinedDaily,
      sources: mergeMaps(HIST_DIMS_BASELINE.sources, liveDims.source),
      devices: mergeMaps(HIST_DIMS_BASELINE.devices, liveDims.device),
      os: mergeMaps(HIST_DIMS_BASELINE.os, liveDims.os),
      countries: mergeMaps(HIST_DIMS_BASELINE.countries, liveDims.country)
    };

    return new Response(JSON.stringify({
      configured: true,
      generated_at: now.toISOString(),
      timezone: 'UTC-3',
      period_days: days,
      first_day: rangeRow.first_day || null,
      last_day: rangeRow.last_day || null,
      totals,
      today: todayRow,
      last_7_days: aggregateWindow(since7),
      last_30_days: aggregateWindow(since30),
      daily: dailyWindow,
      by_station: byStation,
      by_csv_file: byCsvFile,
      live_dims: liveDims,
      combined
    }, null, 2), { status: 200, headers: jsonHeaders });
  } catch (err) {
    console.error(JSON.stringify({ message: 'handleMetricsSummary failed', error: err?.message || String(err) }));
    return new Response(JSON.stringify({
      error: 'Erro ao consultar métricas no D1: ' + (err?.message || String(err))
    }), { status: 500, headers: jsonHeaders });
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Métricas anônimas agregadas (LGPD Privacy by Design)
    if (url.pathname === '/api-metricas/evento') {
      if (request.method === 'OPTIONS') {
        return new Response(null, {
          status: 204,
          headers: {
            'Access-Control-Allow-Origin': url.origin,
            'Access-Control-Allow-Methods': 'POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type',
            'Access-Control-Max-Age': '86400'
          }
        });
      }

      if (request.method !== 'POST') {
        return new Response(null, { status: 405 });
      }

      try {
        const rawText = await request.text();
        if (rawText && rawText.length <= 1024) {
          const parsed = JSON.parse(rawText);
          const event = String(parsed?.event || '').trim();
          const meta = sanitizeMeta(parsed?.meta || '');
          const ref = String(parsed?.ref || '').slice(0, 240);
          const ua = request.headers.get('User-Agent') || '';

          if (CLIENT_ALLOWED_EVENTS.has(event)) {
            const isBotVisit = VISIT_EVENTS.has(event) && BOT_UA_RE.test(ua);
            if (!isBotVisit) {
              ctx.waitUntil(recordMetric(env, request, event, meta, ref));
            }
          }
        }
      } catch {
        // Ignora payloads malformados sem impactar o visitante
      }

      return new Response(null, {
        status: 204,
        headers: {
          'Cache-Control': 'no-store',
          'X-Telemetry-Build': EDGE_BUILD_TAG
        }
      });
    }

    if (url.pathname === '/api-metricas/resumo') {
      if (request.method !== 'GET') {
        return new Response(null, { status: 405 });
      }
      return handleMetricsSummary(request, env, url);
    }

    // Proxy para a API FioAres Fiocruz (restrito ao domínio oficial para bloquear hotlink/clones)
    if (url.pathname.startsWith('/api-fioares/')) {
      const reqOrigin = request.headers.get('Origin') || '';
      const reqReferer = request.headers.get('Referer') || '';
      const fetchSite = (request.headers.get('Sec-Fetch-Site') || '').toLowerCase();

      const originBlocked = Boolean(reqOrigin) && !isAllowedProxyOrigin(reqOrigin, url);
      const refererBlocked = Boolean(reqReferer) && !isAllowedProxyOrigin(reqReferer, url);
      const crossSiteBlocked = fetchSite === 'cross-site' && !isAllowedProxyOrigin(reqOrigin || reqReferer, url);

      if (originBlocked || refererBlocked || crossSiteBlocked) {
        return new Response(JSON.stringify({ error: 'Acesso ao proxy restrito ao portal oficial.' }), {
          status: 403,
          headers: {
            'Content-Type': 'application/json; charset=utf-8',
            'Cache-Control': 'no-store',
            'Vary': 'Origin',
            'X-Telemetry-Build': EDGE_BUILD_TAG
          }
        });
      }

      const allowOrigin = reqOrigin && isAllowedProxyOrigin(reqOrigin, url) ? reqOrigin : url.origin;

      if (request.method === 'OPTIONS') {
        return new Response(null, {
          status: 204,
          headers: {
            'Access-Control-Allow-Origin': allowOrigin,
            'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Accept',
            'Access-Control-Max-Age': '86400',
            'Vary': 'Origin',
            'X-Telemetry-Build': EDGE_BUILD_TAG
          }
        });
      }

      const targetPath = url.pathname.replace(/^\/api-fioares\//, '').replace(/^[/\\]+/, '').replace(/\.\./g, '');
      const targetUrl = `https://api-fioares.icict.fiocruz.br/${targetPath}${url.search}`;

      try {
        const upstreamHeaders = {
          'Accept': 'application/json',
          'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) FioAres-Dashboard/1.0'
        };
        const apiKey = String(env?.FIOARES_API_KEY || env?.API_TOKEN || '').trim();
        if (apiKey) {
          upstreamHeaders['Authorization'] = `Bearer ${apiKey}`;
        }

        const response = await fetch(targetUrl, {
          method: 'GET',
          headers: upstreamHeaders,
          cf: {
            cacheTtl: 60,
            cacheEverything: true
          }
        });

        const body = await response.text();
        return new Response(body, {
          status: response.status,
          headers: {
            'Content-Type': 'application/json; charset=utf-8',
            'Access-Control-Allow-Origin': allowOrigin,
            'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type, Accept',
            'Vary': 'Origin',
            'X-Telemetry-Build': EDGE_BUILD_TAG,
            'Cache-Control': response.ok ? 'public, max-age=60, s-maxage=60' : 'no-store'
          }
        });
      } catch (err) {
        return new Response(JSON.stringify({ error: 'Erro ao conectar à API Fiocruz: ' + err.message }), {
          status: 502,
          headers: {
            'Content-Type': 'application/json; charset=utf-8',
            'Access-Control-Allow-Origin': allowOrigin,
            'Vary': 'Origin',
            'X-Telemetry-Build': EDGE_BUILD_TAG
          }
        });
      }
    }

    // Serve arquivos CSV com suporte global CORS e cabeçalhos corretos para Python, R e cURL
    if (url.pathname === '/dados.csv' || url.pathname === '/data.csv' || url.pathname === '/fioares_amazon_air_quality_2026.csv') {
      const assetResponse = await env.ASSETS.fetch(request);
      if (request.method === 'GET' && assetResponse.ok) {
        ctx.waitUntil(recordMetric(env, request, 'download_csv_direct', url.pathname.slice(1)));
      }
      const newHeaders = new Headers(assetResponse.headers);
      newHeaders.set('Access-Control-Allow-Origin', '*');
      newHeaders.set('Access-Control-Allow-Methods', 'GET, HEAD, OPTIONS');
      newHeaders.set('Content-Type', 'text/csv; charset=utf-8');
      newHeaders.set('X-Telemetry-Build', EDGE_BUILD_TAG);
      return new Response(assetResponse.body, {
        status: assetResponse.status,
        headers: newHeaders
      });
    }

    // Serve os arquivos estáticos com cabeçalhos de segurança (Hardening)
    const assetResponse = await env.ASSETS.fetch(request);
    const secHeaders = new Headers(assetResponse.headers);
    secHeaders.set('X-Content-Type-Options', 'nosniff');
    secHeaders.set('X-Frame-Options', 'SAMEORIGIN');
    secHeaders.set('Referrer-Policy', 'strict-origin-when-cross-origin');
    secHeaders.set('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
    secHeaders.set('X-Telemetry-Build', EDGE_BUILD_TAG);
    return new Response(assetResponse.body, {
      status: assetResponse.status,
      headers: secHeaders
    });
  }
};
