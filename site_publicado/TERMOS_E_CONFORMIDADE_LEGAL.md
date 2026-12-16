# Dossiê de Conformidade Legal, Governança e Blindagem Regulatória
## Rede FioAres Brasil — Painel Ao Vivo 24h | Qualidade do Ar na Amazônia

**Responsável Técnico & Desenvolvedor:** Digão Gomes  
**E-mail de Contato:** sdgomes98@gmail.com  
**Currículo Lattes:** [http://lattes.cnpq.br/0530949383805146](http://lattes.cnpq.br/0530949383805146)  
**Assinatura Digital de Autoria Técnica:** `RGlnw6NvIEdvbWVz`  
**Versão:** 3.2  
**Data de Publicação:** Dezembro de 2026  
**Jurisdição:** República Federativa do Brasil  

---

### Resumo Executivo
Este documento formaliza as **17 diretrizes de conformidade jurídica, proteção de dados e governança tecnológica** aplicadas no sistema **Painel FioAres 24h**, garantindo conformidade com a legislação brasileira e proteção total contra litígios cíveis, administrativos, regulatórios ou de propriedade intelectual.

---

### Checklist das 17 Regras de Proteção Legal

#### 1. Termos de Uso Transparentes
* **Fundamentação:** Marco Civil da Internet (Lei Federal nº 12.965/2014, art. 7º, VIII).
* **Aplicação:** Disponibilização de termos claros e acessíveis regulando as condições de acesso público e gratuito, uso pacífico da ferramenta por cidadãos e pesquisadores, vedação a tentativas de engenharia reversa predatória ou exploração comercial desautorizada.

#### 2. Política de Privacidade e Conformidade com a LGPD
* **Fundamentação:** Lei Geral de Proteção de Dados Pessoais (Lei Federal nº 13.709/2018).
* **Aplicação:** Adoção estrita dos princípios da *Minimização de Dados* e *Privacidade por Design (Privacy by Design)*. O sistema não coleta, não processa, não armazena e não comercializa dados pessoais identificáveis (como nome, CPF, e-mail, biometria ou endereços IP contínuos).

#### 3. Banner de Consentimento de Armazenamento Local e Cookies
* **Fundamentação:** Art. 7º, I da LGPD e diretrizes de transparência de cookies e dados de navegação.
* **Aplicação:** Implementação de banner flutuante claro informando que o site utiliza exclusivamente o `LocalStorage` do navegador do próprio usuário para persistir preferências (idioma e estação selecionada) e cache PWA offline, com botão expresso de aceite.

#### 4. Isenção de Responsabilidade Médica (*Medical Disclaimer*) e Caráter Preliminar dos Dados
* **Fundamentação:** Código Civil Brasileiro (arts. 186 e 927) e Lei nº 12.842/2013 (Ato Médico).
* **Aplicação:** Declaração explícita de que o Índice de Qualidade do Ar (IQAr — calculado sobre médias de 24h com representatividade mínima de 16h válidas, faixa N1 Boa de 0 a 15 µg/m³, conforme Resolução CONAMA nº 506/2024 e Guia Técnico do MMA 2026) e as concentrações horárias de MP₂,₅ possuem finalidade exclusivamente informativa e educativa. Os dados em tempo real provenientes da API FioAres/MonitorAr possuem caráter **preliminar (pré-validado)**, estando sujeitos à validação técnica posterior, e não constituem certificação documental nem laudo médico individual.

#### 5. Separação Normativa e Isenção em Episódios Críticos e Defesa Civil
* **Fundamentação:** Lei Federal nº 12.608/2012 (Política Nacional de Proteção e Defesa Civil), Resolução CONAMA nº 506/2024 e Guia Técnico MMA (2026) (IQAr — instrumento de comunicação pública), e Resolução CONAMA nº 518, de 06/11/2026 (DOU de 12/11/2026 — Planos e Valores Referenciais para Episódios Críticos de Poluição do Ar, revogando a Resolução CONAMA nº 491/2018).
* **Aplicação:** A plataforma mantém **separação conceitual, metodológica e visual absoluta** entre as categorias do **IQAr** (Boa, Moderada, Ruim, Muito Ruim e Péssima) e os valores referenciais para **episódios críticos** (Atenção ≥ 50 µg/m³, Alerta ≥ 105 µg/m³ e Emergência ≥ 150 µg/m³ para MP₂,₅ em média de 24h). A superação isolada de um valor referencial de 24h **não caracteriza automaticamente um episódio crítico**: conforme o Art. 5º da CONAMA nº 518/2026, a declaração formal exige previsão de continuidade das emissões/concentrações e condições meteorológicas desfavoráveis à dispersão nas 24h subsequentes, competindo exclusivamente aos órgãos ambientais estaduais e distrital (Arts. 4º e 5º). As orientações de saúde e atividades físicas são desvinculadas dos estados de episódios críticos, e os comunicados oficiais dos órgãos ambientais, Defesa Civil (199), Corpo de Bombeiros (193) e serviços de saúde têm precedência absoluta.

#### 6. Atribuição e Origem dos Dados Públicos Abertos
* **Fundamentação:** Lei de Acesso à Informação (Lei Federal nº 12.527/2011) e Decreto nº 8.777/2016 (Política de Dados Abertos).
* **Aplicação:** Atribuição transparente e inequívoca da fonte geradora dos dados primários de telemetria: **Rede FioAres Brasil** (Fiocruz / Ministério do Meio Ambiente e Mudança do Clima — MMA / Universidade Federal do Oeste do Pará — Ufopa).

#### 7. Autoria Técnica e Proteção de Propriedade Intelectual do Software
* **Fundamentação:** Lei do Software (Lei Federal nº 9.609/1998) e Lei de Direitos Autorais (Lei Federal nº 9.610/1998).
* **Aplicação:** Registro de titularidade moral e patrimonial da engenharia de software, rotinas analíticas, código-fonte front-end e estilização sob autoria técnica de **Digão Gomes** (`RGlnw6NvIEdvbWVz`).

#### 8. Conformidade de Licenças de Código Aberto (*Open Source Compliance*)
* **Fundamentação:** Lei nº 9.609/1998 e termos de licença de terceiros.
* **Aplicação:** Citação expressa das licenças livres utilizadas no projeto:
  * **Chart.js:** Licença MIT (Copyright © 2014-2026 Chart.js Contributors);
  * **Google Fonts (Inter):** Licenciada sob SIL Open Font License, Version 1.1.

#### 9. Transparência de Algoritmos e Inteligência Artificial (*AI Transparency*)
* **Fundamentação:** Diretrizes de Governança de Inteligência Artificial da OCDE e Marco Legal de IA do Brasil.
* **Aplicação:** Declaração transparente de que o processamento estatístico, a agregação temporal e a geração de boletins e resumos contam com modelos analíticos automatizados, sempre com auditoria e validação técnica humana.

#### 10. Canal de Atendimento ao Titular e Encarregado (*DPO / Data Protection*)
* **Fundamentação:** Art. 41 da Lei Federal nº 13.709/2018 (LGPD).
* **Aplicação:** Disponibilização de canal oficial para dúvidas, auditoria de métricas e comunicações relacionadas à governança de dados e privacidade, com prazo de resposta estipulado de até 5 dias úteis (Contato direto via e-mail: `sdgomes98@gmail.com` ou pelo [Currículo Lattes](http://lattes.cnpq.br/0530949383805146)).

#### 11. Acessibilidade Digital e Usabilidade
* **Fundamentação:** Lei Brasileira de Inclusão da Pessoa com Deficiência (Lei Federal nº 13.146/2015, art. 63) e diretrizes internacionais WCAG 2.1 nível AA.
* **Aplicação:** Estruturação semântica da página, contrastes cromáticos de alto padrão, atributos `aria-label` em botões e modais, navegabilidade completa por teclado e suporte a leitores de tela.

#### 12. Ausência de Trackers Invasivos e Proibição de Venda de Dados
* **Fundamentação:** Princípios de segurança e proteção do consumidor (Código de Defesa do Consumidor e Marco Civil da Internet).
* **Aplicação:** Garantia de que a aplicação não incorpora scripts de terceiros voltados para publicidade comportamental, fingerprinting do dispositivo, espionagem de cliques (*keyloggers/session replay*) ou comercialização com data brokers.

#### 13. Segurança de Chaves de API e Infraestrutura
* **Fundamentação:** Boas práticas de segurança da informação (ISO/IEC 27001).
* **Aplicação:** Nenhuma chave de API privada, token de banco de dados corporativo ou credencial de acesso confidencial é exposta no código-fonte cliente da aplicação.

#### 14. Portabilidade de Dados e Livre Exportação Cidadã
* **Fundamentação:** Art. 18, V da LGPD e princípios de ciência aberta.
* **Aplicação:** Disponibilização da rotina nativa de exportação de dados em CSV (`exportFullDatabaseCSV`) em um clique, permitindo a qualquer pesquisador ou cidadão baixar a totalidade das séries históricas coletadas.

#### 15. Resiliência e SLA de Conexão (*Disclaimer* de Disponibilidade Técnica)
* **Fundamentação:** Código Civil (arts. 393 - caso fortuito ou força maior).
* **Aplicação:** Isenção de responsabilidade caso haja instabilidade em sensores físicos de campo, oscilações na rede de internet local ou interrupções programadas para manutenção nos servidores do MMA/Fiocruz.

#### 16. Uso Justo de Marcas Institucionais (*Nominative Fair Use*)
* **Fundamentação:** Lei de Propriedade Industrial (Lei Federal nº 9.279/1996, art. 132).
* **Aplicação:** Menção às siglas e entidades públicas (Fiocruz, MMA, Ufopa) estritamente a título de indicação nominal e factual da proveniência dos dados abertos, sem sugerir qualquer endosso comercial ou apropriação indevida de marca.

#### 17. Vigência, Histórico de Versões e Foro de Eleição
* **Fundamentação:** Código de Processo Civil (art. 63).
* **Aplicação:** Estipulação da versão (v3.2 — atualizada com as diretrizes do Ministério da Saúde, Guia Técnico MMA 2026 com faixa N1 Boa de 0–15 µg/m³ em 24h, separação conceitual/visual entre IQAr e CONAMA nº 518/2026, e sinalização de dados preliminares sujeitos à validação), vigência contínua a partir de Dezembro de 2026 e eleição das leis brasileiras para a resolução de quaisquer litígios decorrentes do uso da plataforma.
