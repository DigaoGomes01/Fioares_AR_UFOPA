#!/usr/bin/env node
// Verificação automatizada (sem rede) das marcas de autoria, paridade de publicação e bloqueio do Worker.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { pathToFileURL } from 'node:url';

const ROOT = process.cwd();
const CONFIG_PATH = path.join(ROOT, 'docs', 'marcas-autoria.json');

let failures = 0;
let passed = 0;

function ok(msg) {
  passed += 1;
  console.log(`  [OK] ${msg}`);
}

function fail(msg) {
  failures += 1;
  console.error(`  [FALHA] ${msg}`);
}

if (!fs.existsSync(CONFIG_PATH)) {
  console.error(`Arquivo de configuração não encontrado: ${CONFIG_PATH}`);
  process.exit(1);
}

const config = JSON.parse(fs.readFileSync(CONFIG_PATH, 'utf8'));

console.log('\n1) Verificando isolamento da tabela de marcas (fora de site_publicado/)');
const leakedPath = path.join(ROOT, 'site_publicado', 'marcas-autoria.json');
const leakedDocs = path.join(ROOT, 'site_publicado', 'docs');
if (!fs.existsSync(leakedPath) && !fs.existsSync(leakedDocs)) {
  ok('Tabela privada não está presente em site_publicado/');
} else {
  fail('Tabela privada encontrada dentro de site_publicado/!');
}

const gitignore = fs.readFileSync(path.join(ROOT, '.gitignore'), 'utf8');
if (gitignore.includes('docs/marcas-autoria.json')) {
  ok('docs/marcas-autoria.json protegido no .gitignore');
} else {
  fail('docs/marcas-autoria.json NÃO está no .gitignore');
}

console.log('\n2) Verificando presença de todas as marcas e assinaturas no fonte e em site_publicado/');
const fileCache = new Map();
function readRel(relPath) {
  if (!fileCache.has(relPath)) {
    const abs = path.join(ROOT, relPath);
    fileCache.set(relPath, fs.existsSync(abs) ? fs.readFileSync(abs, 'utf8') : null);
  }
  return fileCache.get(relPath);
}

for (const item of [...config.assinaturas_existentes, ...config.marcas]) {
  for (const rel of item.arquivos) {
    const content = readRel(rel);
    if (content === null) {
      fail(`Arquivo ausente: ${rel} (marca ${item.codigo})`);
    } else if (content.includes(item.codigo)) {
      ok(`${item.codigo} encontrado em ${rel}`);
    } else {
      fail(`Marca ${item.codigo} AUSENTE em ${rel} (${item.modulo})`);
    }
  }
}

console.log('\n3) Verificando frases-assinatura literais');
for (const frase of config.frases_assinatura) {
  for (const rel of frase.arquivos) {
    const content = readRel(rel);
    if (content && content.includes(frase.texto)) {
      ok(`Frase encontrada em ${rel}: "${frase.texto.slice(0, 52)}..."`);
    } else {
      fail(`Frase AUSENTE em ${rel}: "${frase.texto}"`);
    }
  }
}

console.log('\n4) Verificando paridade SHA-256 entre raiz e site_publicado/');
const mirrored = ['index.html', '_worker.js', 'sw.js', 'icon.svg', 'cache_dados.js', 'story_bgs.js'];
for (const name of mirrored) {
  const hRoot = crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT, name))).digest('hex');
  const hPub = crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT, 'site_publicado', name))).digest('hex');
  if (hRoot === hPub) {
    ok(`Paridade OK: ${name}`);
  } else {
    fail(`Divergência entre raiz e site_publicado/ em ${name}`);
  }
}

console.log('\n5) Testando regras de bloqueio e cabeçalho do _worker.js (sem rede)');
const workerMod = await import(pathToFileURL(path.join(ROOT, '_worker.js')).href);
const worker = workerMod.default;
const fakeCtx = { waitUntil: () => {} };
const fakeEnv = {
  ASSETS: {
    fetch: async () => new Response('ok', { status: 200, headers: { 'Content-Type': 'text/html' } })
  }
};

// 5a) Bloqueio de site clonado externo em /api-fioares/
const resCloneOrigin = await worker.fetch(
  new Request('https://airqualitystmufopa.pages.dev/api-fioares/estacoes', {
    method: 'GET',
    headers: {
      Origin: 'https://clone-suspeito.pages.dev',
      'Sec-Fetch-Site': 'cross-site'
    }
  }),
  fakeEnv,
  fakeCtx
);
if (resCloneOrigin.status === 403 && !resCloneOrigin.headers.get('Access-Control-Allow-Origin')) {
  ok('Clone externo com Origin não autorizado bloqueado com HTTP 403 (sem CORS *)');
} else {
  fail(`Esperado 403 sem CORS para clone externo; recebeu ${resCloneOrigin.status}`);
}

// 5b) Bloqueio de Referer de terceiro
const resCloneReferer = await worker.fetch(
  new Request('https://airqualitystmufopa.pages.dev/api-fioares/estacoes', {
    method: 'GET',
    headers: {
      Referer: 'https://copia-nao-autorizada.vercel.app/'
    }
  }),
  fakeEnv,
  fakeCtx
);
if (resCloneReferer.status === 403) {
  ok('Requisição com Referer de terceiro bloqueada com HTTP 403');
} else {
  fail(`Esperado 403 para Referer externo; recebeu ${resCloneReferer.status}`);
}

// 5c) Preflight OPTIONS do domínio oficial autorizado com Origin exato (nunca *)
const resOfficialOptions = await worker.fetch(
  new Request('https://airqualitystmufopa.pages.dev/api-fioares/estacoes', {
    method: 'OPTIONS',
    headers: {
      Origin: 'https://airqualitystmufopa.pages.dev'
    }
  }),
  fakeEnv,
  fakeCtx
);
if (
  resOfficialOptions.status === 204 &&
  resOfficialOptions.headers.get('Access-Control-Allow-Origin') === 'https://airqualitystmufopa.pages.dev' &&
  resOfficialOptions.headers.get(config.header_worker.nome) === config.header_worker.valor
) {
  ok('Domínio oficial autorizado no OPTIONS com Origin estrito + X-Telemetry-Build');
} else {
  fail(`Falha no OPTIONS oficial: status=${resOfficialOptions.status}, acao=${resOfficialOptions.headers.get('Access-Control-Allow-Origin')}`);
}

// 5d) Resposta de asset estático contém X-Telemetry-Build e headers de segurança
const resAsset = await worker.fetch(
  new Request('https://airqualitystmufopa.pages.dev/index.html', { method: 'GET' }),
  fakeEnv,
  fakeCtx
);
if (
  resAsset.status === 200 &&
  resAsset.headers.get(config.header_worker.nome) === config.header_worker.valor &&
  resAsset.headers.get('X-Frame-Options') === 'SAMEORIGIN'
) {
  ok('Asset estático mantém hardening + header X-Telemetry-Build');
} else {
  fail('Asset estático sem X-Telemetry-Build ou hardening esperado');
}

console.log(`\nResumo: ${passed} verificações OK, ${failures} falhas.\n`);
process.exit(failures > 0 ? 1 : 0);
