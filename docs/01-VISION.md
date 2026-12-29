# Visão do Projeto — Monitor de Impacto Horário do Curtailment no SEB

- **Status:** `Rascunho` <!-- Mude para `Aprovado` após revisão humana do Gate 1. -->

<!-- Gate 1 puro (solo-spec-kit v0.5): foco no problema, valor, metas e Non-Goals — sem detalhes prematuros de stack, tabelas ou regras de código. -->

## Problema e Contexto

- **Dor atual (Negócio):** entre 2023 e 2026, o *curtailment* (`constrained-off`) renovável no Sistema Interligado Nacional saltou para a faixa de **30 a 39 TWh/ano** (levantamentos de mercado de 2025–2026, a confirmar na fonte primária) e passou a ser majoritariamente não ressarcível por Razão Energética (`ENE`, ~71% em 2026). Com o *spread* intradiário do PLD no SE/CO ampliado para cerca de **R$ 226/MWh** em 2026 e piso de **R$ 57,31/MWh**, avaliar cortes por médias ou taxas planas distorce o impacto financeiro em sinais opostos (superestima perdas solares concentradas no vale do meio-dia e subestima perdas eólicas na ponta noturna) e mistura parcelas irrecuperáveis com parcelas potencialmente ressarcíveis.
- **Dor atual (Dados abertos e transparência):** quem consulta os portais públicos diretamente enfrenta início assimétrico das séries (eólica desde out/2021; solar desde abr/2024), mudanças de layout, semântica distinta entre ausência de restrição e corte total, blocos semi-horários (30 min) diante de preços horários (1 h) e revisões retroativas silenciosas no histórico publicado.
- **Impacto se nada for feito:** decisões de análise e projetos de portfólio continuam apoiados em médias distorcidas, datasets sintéticos ou caixas-pretas não auditáveis que falham em responder quanto foi perdido, quando foi perdido e quão confiável é o dado base.
- **Evidência / origem da ideia:** pesquisa regulatória e de mercado realizada em dezembro de 2026 (material local não versionado em `referencias/`, com números pendentes de confirmação nas fontes primárias oficiais de ONS e CCEE) combinada à necessidade de um **Produto de Dados Aberto** transferível para além do setor elétrico — ilustrando **precificação dinâmica sob restrição de capacidade**.

## Usuário / Público-Alvo

- **Usuário principal:** recrutadores técnicos, engenheiros de dados e lideranças técnicas avaliando um projeto ponta a ponta de portfólio em Engenharia de Dados com impacto direto no caixa.
- **Usuários secundários:** analistas do mercado de energia, investidores e pesquisadores que precisam de séries horárias auditáveis e reproduzíveis do *curtailment* no Brasil.

## Critérios de Sucesso Mensuráveis

| Métrica | Situação Atual (Baseline) | Meta da v1 | Prazo / Como Medir |
| --- | --- | --- | --- |
| Reprodutibilidade ponta a ponta | não medido ainda | `1` comando reproduz extração, transformação e geração do snapshot tratado sem credenciais privadas | Execução limpa documentada na entrega da v1 |
| Integridade e conservação numérica | não medido ainda | Conservação física e identidade de covariância verificadas automaticamente com tolerância explícita definida após profiling | Suíte automatizada offline rodando em até `60 s` no CI |
| Clareza executiva e auditabilidade | não medido ainda | Leitura do problema, resultado e tese transferível em até `60 s` no `README.md` + snapshot tratado publicado por data de extração | Revisão humana + release versionada no GitHub |

## Non-Goals (Fora da v1)

- [ ] Previsão estatística ou *Machine Learning* (*forecasting* de cortes futuros).
- [ ] Replicação dos modelos oficiais de despacho ou formação de preço (`NEWAVE`, `DECOMP`, `DESSEM`).
- [ ] Contabilização individual oficial da `CCEE`, medições do `SMF` ou receita de contratos bilaterais privados (`PPA`/`ECONT`).
- [ ] Incorporação de `geracao_usina_2_ho`, cadastro `SIGA/ANEEL` e bases de detalhamento por usina (`*_detail_tm`) dentro da v1.
- [ ] Matriz de sensibilidade (`5%–30%`), Preço/Fator de Captura (Potencial vs. Verificado) e índice de severidade de domingo (movidos para v1.1/v2).
- [ ] Proxies jurídicos de ressarcimento do Regime 1 (franquia em minutos), Regime 2 retroativo com IPCA e simulação de barra infinita da NT nº 183/2026 (movidos para v1.1/v2).
- [ ] Dashboard web interativo, agendamento contínuo em nuvem, `PySpark` e `Kafka`.

## Restrições Solo

- **Orçamento mensal máximo (infra e APIs):** `R$ 0/mês` (execução local + GitHub público/Releases, sem cartão de crédito).
- **Tempo disponível por semana / manutenção tolerada:** ritmo solo incremental de 3 a 4 semanas para fechar a v1 enxuta e retomável após 90 dias.
- **Prazo-alvo da primeira entrega utilizável:** v1 publicada após validação dos dados primários (*spike*), fechamento de Gates 2–3 e conclusão das fatias verticais.
- **Restrições técnicas e legais:** licença MIT; 100% ancorado em dados públicos oficiais (`ONS`, `CCEE`, `ANEEL`); nenhuma credencial restrita nem dados pessoais (PII) ou dumps brutos no histórico Git.

---

## Aprofundamento *(resumo executivo)*

### Matriz É / Não É / Faz / Não Faz

| **É** | **Não É** |
| --- | --- |
| Um *Open Data Product* horário focado em *curtailment* renovável (`EOL` e `UFV`) e erro de agregação preço × volume | Um relatório acadêmico sobre regulação nem um *wrapper* genérico de portais públicos |
| Uma demonstração transferível de precificação dinâmica sob restrição de capacidade | Uma apuração contábil oficial de ressarcimento `ESS` da `CCEE` |

| **Faz** | **Não Faz** |
| --- | --- |
| Quantifica perda física e exposição marginal horária ao PLD por fonte, subsistema e razão (`ENE`, `CNF`, `REL`, `PAR`) | Não atribui PLD nodal por usina nem trata médias como equivalentes ao perfil horário |
| Versiona snapshots tratados por data de extração e evidencia revisões retroativas históricas | Não mistura contexto apenas eólico (out/2021–mar/2024) nas médias consolidadas dual-source (abr/2024–dez/2026) |

### Riscos e Premissas *(a validar no Spike real pós-Gate 1)*

| Tipo | Descrição | Mais arriscada? | Validação / Ação |
| --- | --- | :---: | --- |
| Premissa | Os arquivos públicos mensais do ONS contêm coluna final de energia não realizada e campos de minutos por motivo (`0..30`) | [x] | Confirmar schema real em 6 meses representativos no *spike* (`P-02`) |
| Risco | A pesquisa preliminar (PDF local) contém inconsistências internas e números de terceiros sobre revisão retroativa em 23/12/2026 | [x] | Auditar datas de modificação e metadados diretamente na origem (`P-01`) |
| Premissa | A base principal de restrições cobre todos os parques e todas as 48 meias-horas do dia (permitindo calcular taxa sobre potencial sem base extra) | [x] | Comparar cobertura mensal no *spike* (`P-03`) |
| Risco | Defasagem de publicação mensal do preço frente à base diária de restrições e variação de convenção de hora (`0..23` vs `1..24`) | [ ] | Medir no *spike* (`P-04`) |
| Risco | Ausência de restrição vs comando de corte total e presença de paradas programadas (`PAR`) geram ambiguidade na classificação de intervalo restrito | [ ] | Construir matriz `2×2` de nulidade no *spike* (`P-02`) |

<!-- Gate 1: ../checklists/quality-gates.md#gate-1--enquadramento -->
