#!/usr/bin/env node
// Detector de cópias/marcas de autoria em sites de terceiros.
// Uso: node scripts/procura-marcas.mjs <url>
import fs from 'node:fs';
import path from 'node:path';

const targetArg = process.argv[2];
if (!targetArg || targetArg === '-h' || targetArg === '--help') {
  console.log('Uso: node scripts/procura-marcas.mjs <url>');
  console.log('Ex.: node scripts/procura-marcas.mjs https://site-suspeito.exemplo.com/');
  process.exit(targetArg ? 0 : 1);
}

let baseUrl;
try {
  baseUrl = new URL(targetArg.startsWith('http') ? targetArg : `https://${targetArg}`);
} catch {
  console.error(`URL inválida: ${targetArg}`);
  process.exit(1);
}

const configPath = path.join(process.cwd(), 'docs', 'marcas-autoria.json');
if (!fs.existsSync(configPath)) {
  console.error(`Tabela privada não encontrada em ${configPath}`);
  process.exit(1);
}
const config = JSON.parse(fs.readFileSync(configPath, 'utf8'));

const UA = 'Mozilla/5.0 (compatible; FioAres-AuthCheck/1.0)';

async function fetchResource(urlStr) {
  try {
    const res = await fetch(urlStr, {
      redirect: 'follow',
      headers: { 'User-Agent': UA }
    });
    const text = await res.text();
    return { ok: res.ok, status: res.status, headers: res.headers, text, url: res.url };
  } catch (err) {
    return { ok: false, status: 0, headers: new Headers(), text: '', url: urlStr, error: err.message };
  }
}

function extractLocalRefs(html, originUrl) {
  const found = new Set();
  const attrRe = /(?:src|href)=["']([^"'#]+)["']/gi;
  let m;
  while ((m = attrRe.exec(html)) !== null) {
    const raw = m[1].trim();
    if (!raw || raw.startsWith('data:') || raw.startsWith('mailto:') || raw.startsWith('javascript:')) continue;
    try {
      const resolved = new URL(raw, originUrl);
      if (resolved.origin !== originUrl.origin) continue;
      if (/\.(js|mjs|css|svg|json|html)$/i.test(resolved.pathname)) {
        found.add(resolved.href);
      }
    } catch {
      // ignora URLs malformadas
    }
  }
  // Recursos padrão comuns em clones do portal
  for (const extra of ['sw.js', 'cache_dados.js', 'story_bgs.js', 'icon.svg', 'manifest.json', 'index_3d.html']) {
    found.add(new URL(extra, originUrl).href);
  }
  return Array.from(found);
}

console.log(`\nVarrendo ${baseUrl.href} ...`);
const mainRes = await fetchResource(baseUrl.href);
if (!mainRes.ok && !mainRes.text) {
  console.error(`Não foi possível baixar ${baseUrl.href}: status=${mainRes.status} ${mainRes.error || ''}`);
  process.exit(2);
}

const corpus = [{ label: mainRes.url, text: mainRes.text, headers: mainRes.headers }];
const refs = extractLocalRefs(mainRes.text, new URL(mainRes.url));

for (const refUrl of refs) {
  if (refUrl === mainRes.url) continue;
  const r = await fetchResource(refUrl);
  if (r.ok && r.text) {
    corpus.push({ label: r.url, text: r.text, headers: r.headers });
  }
}

console.log(`Recursos analisados: ${corpus.length}`);

const hits = [];

// 1) Cabeçalho HTTP do Worker
const hdrName = config.header_worker.nome;
const hdrVal = config.header_worker.valor;
for (const item of corpus) {
  const got = item.headers.get(hdrName);
  if (got && got.includes(hdrVal)) {
    hits.push({ tipo: 'HEADER HTTP', codigo: `${hdrName}: ${got}`, modulo: 'Edge Worker', onde: item.label });
  }
}

// 2) Marcas e assinaturas
for (const marca of [...config.assinaturas_existentes, ...config.marcas]) {
  for (const item of corpus) {
    if (item.text.includes(marca.codigo)) {
      hits.push({ tipo: 'MARCA', codigo: marca.codigo, modulo: marca.modulo, onde: item.label });
    }
  }
}

// 3) Frases-assinatura
for (const frase of config.frases_assinatura) {
  for (const item of corpus) {
    if (item.text.includes(frase.texto)) {
      hits.push({ tipo: 'FRASE', codigo: frase.texto, modulo: 'Texto autoral', onde: item.label });
    }
  }
}

console.log('\n================ RESULTADO DA VARREDURA ================');
if (hits.length === 0) {
  console.log('Nenhuma marca ou frase-assinatura encontrada nesta URL.');
} else {
  console.log(`ENCONTRADAS ${hits.length} OCORRÊNCIAS DE AUTORIA:\n`);
  for (const h of hits) {
    console.log(`- [${h.tipo}] ${h.codigo}`);
    console.log(`    Módulo: ${h.modulo}`);
    console.log(`    Encontrado em: ${h.onde}`);
  }
}
console.log('========================================================\n');
