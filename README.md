# Rede FioAres Brasil — Painel Ao Vivo 24h | Qualidade do Ar na Amazônia

[![CONAMA 506/2024](https://img.shields.io/badge/CONAMA-506%2F2024-1b7f4d)](https://conama.mma.gov.br/)
[![CONAMA 518/2026](https://img.shields.io/badge/CONAMA-518%2F2026-c37c00)](https://conama.mma.gov.br/)
[![PWA](https://img.shields.io/badge/PWA-Installable-0f766e)](#instalação-como-aplicativo-pwa)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Plataforma web (PWA) e pipeline automatizado 24h de monitoramento, análise estatística e divulgação cidadã da qualidade do ar nas **5 estações amazônicas da Rede FioAres Brasil** (Fiocruz / Ministério do Meio Ambiente e Mudança do Clima — MMA / Ufopa), em conformidade com as **Resoluções CONAMA nº 506/2024** (padrões e IQAr) e **CONAMA nº 518/2026** (episódios críticos de poluição do ar) e diretrizes da **OMS**.

---

## Principais Funcionalidades

- **Monitoramento das 5 Estações Amazônicas:** Santarém (PA — Ufopa), Belém (PA), Amazonas (AM), Rondônia (RO) e Acre (AC), com atualização contínua via proxy edge (`_worker.js` no Cloudflare Pages) para a API oficial da Fiocruz.
- **Classificação Normativa Dupla:** Cálculo determinístico de **IQAr** conforme **CONAMA nº 506/2024** e alertas de episódios críticos (**Atenção, Alerta e Emergência**) conforme **CONAMA nº 518/2026**, com comparação direta às diretrizes de MP₂,₅ da OMS.
- **Análise Temporal e Meteorológica:**
  - Comparativo entre as 5 estações (média e pico de MP₂,₅);
  - Termômetro / régua visual de qualidade do ar;
  - Perfil diurno ("Qual o melhor e o pior horário do dia?");
  - Resumo dia a dia + quadro geral colorido hora a hora (heatmap);
  - Correlação Temperatura × Umidade Relativa;
  - Visualização 3D interativa (`site_publicado/index_3d.html`).
- **Tradução para Linguagem Cidadã (PT/EN):** Interface bilíngue (Português/Inglês) com guia prático de saúde para população geral e grupos sensíveis.
- **Gerador de Boletim Story 1080×1920 em 1 Clique (v3.0):** Gera ao vivo no navegador o boletim vertical padrão broadcast (foto aérea de Santarém, Panorama do Dia, gráfico horário de MP₂,₅ com linha OMS 15 µg/m³, rosca de distribuição horária e quadro de episódios críticos CONAMA nº 518/2026) pronto para WhatsApp e Instagram.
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
