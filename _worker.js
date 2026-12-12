export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // Proxy para a API FioAres Fiocruz (evita CORS e encaminha direto à API Oficial)
    if (url.pathname.startsWith('/api-fioares/')) {
      if (request.method === 'OPTIONS') {
        return new Response(null, {
          status: 204,
          headers: {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, HEAD, POST, OPTIONS',
            'Access-Control-Allow-Headers': '*',
            'Access-Control-Max-Age': '86400',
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
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
            'Access-Control-Allow-Headers': '*',
            'Cache-Control': response.ok ? 'public, max-age=60, s-maxage=60' : 'no-store'
          }
        });
      } catch (err) {
        return new Response(JSON.stringify({ error: 'Erro ao conectar à API Fiocruz: ' + err.message }), {
          status: 502,
          headers: {
            'Content-Type': 'application/json; charset=utf-8',
            'Access-Control-Allow-Origin': '*'
          }
        });
      }
    }

    // Serve arquivos CSV com suporte global CORS e cabeçalhos corretos para Python, R e cURL
    if (url.pathname === '/dados.csv' || url.pathname === '/data.csv' || url.pathname === '/fioares_amazon_air_quality_2026.csv') {
      const assetResponse = await env.ASSETS.fetch(request);
      const newHeaders = new Headers(assetResponse.headers);
      newHeaders.set('Access-Control-Allow-Origin', '*');
      newHeaders.set('Access-Control-Allow-Methods', 'GET, HEAD, OPTIONS');
      newHeaders.set('Content-Type', 'text/csv; charset=utf-8');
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
    return new Response(assetResponse.body, {
      status: assetResponse.status,
      headers: secHeaders
    });
  }
};
