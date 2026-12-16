# Rede FioAres Brasil — Painel Ao Vivo 24h | Qualidade do Ar na Amazônia

[![CONAMA 506/2024](https://img.shields.io/badge/CONAMA-506%2F2024-1b7f4d)](https://conama.mma.gov.br/)
[![CONAMA 518/2026](https://img.shields.io/badge/CONAMA-518%2F2026-c37c00)](https://conama.mma.gov.br/)
[![PWA](https://img.shields.io/badge/PWA-Installable-0f766e)](#instalação-como-aplicativo-pwa)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Plataforma web (PWA) e pipeline automatizado 24h de monitoramento, análise estatística e divulgação cidadã da qualidade do ar nas **5 estações amazônicas da Rede FioAres Brasil** (Fiocruz / Ministério do Meio Ambiente e Mudança do Clima — MMA / Ufopa), alinhada à **Resolução CONAMA nº 506/2024**, ao **Guia Técnico do MMA (2026)** (IQAr sobre médias de 24h com representatividade mínima de 16h válidas e faixa N1 Boa de 0–15 µg/m³), às diretrizes diárias da **OMS (2021)** e, em seção independente, aos valores referenciais da **Resolução CONAMA nº 518/2026** (episódios críticos de poluição atmosférica). *Os dados em tempo real possuem caráter preliminar (pré-validado) e estão sujeitos à validação técnica posterior.*

---

## Principais Funcionalidades

- **Monitoramento das 5 Estações Amazônicas:** Santarém (PA — Ufopa), Belém (PA), Amazonas (AM), Rondônia (RO) e Acre (AC), com atualização contínua via proxy edge (`_worker.js` no Cloudflare Pages) para a API oficial da Fiocruz.
- **Separação Normativa (IQAr × Episódios Críticos):** Cálculo determinístico do **IQAr** conforme **CONAMA nº 506/2024 e Guia Técnico MMA (2026)** (média móvel/diária de 24h ≥ 16h válidas; N1 Boa: 0–15 µg/m³), estritamente separado em seção independente dos valores referenciais de 24h da **CONAMA nº 518/2026** (Atenção ≥ 50, Alerta ≥ 105 e Emergência ≥ 150 µg/m³), com esclarecimento explícito do Art. 5º (dependência de previsão de continuidade/dispersão desfavorável e declaração exclusiva pelos órgãos ambientais).
- **Análise Temporal e Meteorológica:**
  - Comparativo estatístico entre as 5 estações (média do período e maior média diária representativa de 24h frente à diretriz diária OMS de 15 µg/m³);
  - Régua visual do IQAr atual (média móvel de 24h representativa);
  - Perfil horário médio de MP₂,₅ (identificando o horário com menor concentração média de MP₂,₅, sem aplicar categorias do IQAr a registros horários);
  - Resumo diário (24h, ≥16h válidas) + série horária e quadro geral em escala descritiva horária;
  - Correlação Temperatura × Umidade Relativa;
  - Visualização 3D interativa (`site_publicado/index_3d.html`).
- **Tradução para Linguagem Cidadã (PT/EN):** Interface bilíngue (Português/Inglês) com orientações de saúde e atividades físicas baseadas exclusivamente no IQAr (24h), desvinculadas de episódios críticos.
- **Gerador de Resumo Diário Story 1080×1920 em 1 Clique (v3.2):** Gera ao vivo no navegador o resumo vertical (Panorama do Dia com IQAr 24h representativo e comparação com a diretriz diária OMS de 15 µg/m³, série horária descritiva de MP₂,₅, distribuição horária descritiva e quadro independente de referências CONAMA nº 518/2026 com nota do Art. 5º).
- **Arquitetura Ultraleve & Open Graph (v3.0):** Histórico desacoplado em `cache_dados.js` (HTML ~88% mais leve no 4G) + capa oficial `og-cover-fioares.png` (1200×630) para prévia profissional em redes sociais e mensageiros.
- **Ciência Aberta e Portabilidade:** Download direto da série histórica completa em CSV com cabeçalhos CORS liberados (`/dados.csv`, `/data.csv`, `/fioares_amazon_air_quality_2026.csv`), cópia de citação ABNT em 1 clique e registro no Zenodo (DOI).
- **PWA Instalável:** Suporte a instalação em Android, iOS e Desktop (`manifest.json` + `sw.js`).
- **Pipeline de Automação 24h:** Scripts PowerShell e Python para sincronização da API FioAres, atualização do cache embutido, geração de boletins visuais e envio opcional de alertas.

---

## Estrutura do Repositório

```text
.
├── site_publicado/              # Build estático pronto para Cloudflare Pages
│   ├── index.html               # Painel principal Ao Vivo 24h (PWA)
│   ├── index_3d.html            # Visualização 3D das estações
│   ├── _worker.js               # Cloudflare Worker (Proxy API Fiocruz + CORS CSV + Hardening)
│   ├── manifest.json / sw.js    # Configuração PWA e Service Worker
│   └── *.csv                    # Séries históricas abertas (PT/EN)
├── _worker.js                   # Cloudflare Pages Worker (raiz)
├── atualizar_dados_fioares.ps1  # Atualizador automático da API Fiocruz + cálculo CONAMA 506/2024
├── sincronizador_24h_fioares.ps1# Loop de sincronização contínua 24h
├── gerar_boletim_8h.ps1         # Automação de boletim diário
├── gerar_boletim_gemini.py      # Geração automatizada de boletins visuais
├── enviar_alerta.ps1            # Disparo opcional de alertas (Telegram / WhatsApp)
├── TERMOS_E_CONFORMIDADE_LEGAL.md # Dossiê de 17 diretrizes (LGPD, Marco Civil, CONAMA)
├── CITATION.cff                 # Metadados acadêmicos de citação
└── LICENSE                      # Licença MIT
```

---

## Configuração Rápida (Desenvolvimento / Automação)

1. Copie `.env.example` para `.env` e preencha apenas as chaves opcionais que desejar utilizar.
2. Instale as dependências Python (para os scripts de boletins):
   ```bash
   pip install -r requirements.txt
   ```
3. Para atualizar manualmente os dados das 5 estações a partir da API oficial da Rede FioAres:
   ```powershell
   .\atualizar_dados_fioares.ps1
   ```
4. Para publicar em produção, conecte o diretório `site_publicado/` ao **Cloudflare Pages** (o arquivo `_worker.js` habilita automaticamente o proxy `/api-fioares/` e os cabeçalhos de segurança).

---

## Autoria e Citação

- **Responsável Técnico & Desenvolvedor:** Diego Gomes Simões (Digão Gomes)
- **Currículo Lattes:** [http://lattes.cnpq.br/0530949383805146](http://lattes.cnpq.br/0530949383805146)
- **Contato:** sdgomes98@gmail.com
- **Origem dos Dados Primários:** Rede FioAres Brasil (Fiocruz / MMA / Ufopa)

Consulte o arquivo [`CITATION.cff`](CITATION.cff) para citação acadêmica (ABNT / BibTeX / Zenodo) e [`TERMOS_E_CONFORMIDADE_LEGAL.md`](TERMOS_E_CONFORMIDADE_LEGAL.md) para detalhes de governança, LGPD e isenção de responsabilidade.
