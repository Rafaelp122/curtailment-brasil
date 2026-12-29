# Visão do Projeto — Monitor de Impacto Horário do Curtailment no SEB

- **Status:** `Aprovado` <!-- Gate 1 aprovado em 2026-12-28 após revisão de domínio (PAR, escopo e critérios de sucesso). -->

<!-- Gate 1 puro (solo-spec-kit v0.5): foco no problema, valor, metas e Non-Goals — sem detalhes prematuros de stack, tabelas ou regras de código. -->

## Problema e Contexto

- **Dor atual (Negócio):** entre 2023 e 2026, o *curtailment* (`constrained-off`) renovável no Sistema Interligado Nacional saltou para a faixa de **30 a 39 TWh/ano** (levantamentos públicos de 2025–2026, a confirmar na fonte primária) e passou a ser majoritariamente causado por Razão Energética (`ENE`, ~71% em 2026). Com o *spread* intradiário do PLD no SE/CO ampliado para cerca de **R$ 226/MWh** em 2026 e piso de **R$ 57,31/MWh**, avaliar cortes por médias ou taxas planas distorce o impacto financeiro em sinais opostos (superestima perdas solares concentradas no vale do meio-dia e subestima perdas eólicas na ponta noturna) e mistura causas operativas com regimes de risco distintos (`ENE`, `CNF`, `REL`, `PAR`).
- **Dor atual (Dados abertos e transparência):** quem consulta os portais públicos diretamente enfrenta início assimétrico das séries (eólica desde out/2021; solar desde abr/2024), mudanças de layout, semântica distinta entre ausência de restrição e corte total, blocos semi-horários (30 min) diante de preços horários (1 h) e revisões retroativas silenciosas no histórico publicado.
- **Impacto se nada for feito:** decisões de análise e projetos de portfólio continuam apoiados em médias distorcidas, datasets sintéticos ou caixas-pretas não auditáveis que falham em responder quanto foi perdido, quando foi perdido e quão confiável é o dado base.
- **Evidência / origem da ideia:** pesquisa regulatória e de mercado realizada em dezembro de 2026 (auditada na spike real de `2026-12-28`, registrada em [docs/spikes/2026-12-28-ons-ccee-profiling.md](./spikes/2026-12-28-ons-ccee-profiling.md)) combinada à necessidade de um **Produto de Dados Aberto** transferível para além do setor elétrico — ilustrando **precificação dinâmica sob restrição de capacidade**.

## Usuário / Público-Alvo

- **Usuário principal:** recrutadores técnicos, engenheiros de dados e lideranças técnicas avaliando um projeto ponta a ponta de portfólio em Engenharia de Dados com impacto direto no caixa.
- **Usuários secundários:** analistas do mercado de energia, investidores e pesquisadores que precisam de séries horárias auditáveis e reproduzíveis do *curtailment* no Brasil.

## Critérios de Sucesso Mensuráveis

| Métrica | Situação Atual (Baseline) | Meta da v1 | Prazo / Como Medir |
| --- | --- | --- | --- |
| Reprodutibilidade ponta a ponta | Inexistente (projeto novo) | `1` comando reproduz extração, transformação e geração do snapshot tratado sem credenciais privadas | Execução limpa documentada na entrega da v1 |
| Cobertura analítica da v1 | Inexistente (projeto novo) | Série horária *dual-source* (`abr/2024–dez/2026`) sem lacunas silenciosas nos meses fechados do cruzamento restrição × PLD | Teste automatizado sobre meses fechados publicados |
| Integridade e conservação numérica | Inexistente (projeto novo) | Conservação física e identidade de covariância verificadas automaticamente com tolerância explícita definida após *profiling* | Suíte automatizada offline rodando em até `60 s` no CI |
| Clareza executiva e auditabilidade | Inexistente (projeto novo) | Leitura do problema, resultado e tese transferível em até `60 s` no `README.md` + snapshot tratado publicado por data de extração | Revisão humana + release versionada no GitHub |

## Non-Goals (Fora da v1)

- [ ] Previsão estatística ou *Machine Learning* (*forecasting* de cortes futuros).
- [ ] Replicação dos modelos oficiais de despacho ou formação de preço do setor elétrico.
- [ ] Contabilização individual oficial da `CCEE`, medições individuais de faturamento ou receita de contratos bilaterais privados.
- [ ] Bases complementares de geração total, cadastro de outorgas e detalhamento individual por usina dentro da v1.
- [ ] Matriz de sensibilidade (`5%–30%`), Preço/Fator de Captura (Potencial vs. Verificado) e índice de severidade de domingo (movidos para v1.1/v2).
- [ ] Proxies jurídicos de ressarcimento do Regime 1 (franquia em minutos), Regime 2 retroativo com IPCA e simulação de barra infinita da NT nº 183/2026 (movidos para v1.1/v2).
- [ ] Dashboard web interativo, bot agendado de alerta via Issue sobre revisões retroativas (candidato a v1.1), processamento distribuído em cluster e *streaming* em tempo real.

## Restrições Solo

- **Orçamento mensal máximo (infra e APIs):** `R$ 0/mês` (execução local + GitHub público/Releases, sem cartão de crédito).
- **Tempo disponível por semana / manutenção tolerada:** ritmo flexível por sessões em lote (sem carga fixa semanal obrigatória); manutenção sob demanda após publicação (`0 h/semana` obrigatórias).
- **Prazo-alvo da primeira entrega utilizável:** v1 publicada em incrementos curtos após validação dos dados primários (*spike*), fechamento de Gates 2–3 e conclusão das fatias verticais.
- **Restrições técnicas e legais:** licença MIT; 100% ancorado em dados públicos oficiais (`ONS`, `CCEE` e limites públicos anuais de PLD da `ANEEL`); nenhuma credencial restrita nem dados pessoais (PII) ou dumps brutos no histórico Git.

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
| Versiona snapshots tratados por data de extração para permitir auditar revisões retroativas entre cargas | Não mistura contexto apenas eólico (out/2021–mar/2024) nas médias consolidadas *dual-source* (abr/2024–dez/2026) |

### Riscos e Premissas *(a validar no Spike real pós-Gate 1)*

| Tipo | Descrição | Mais arriscada? | Validação / Ação |
| --- | --- | :---: | --- |
| Premissa | Os arquivos públicos mensais do ONS contêm coluna final de energia não realizada (além dos campos de minutos por motivo, informativos para a v1.1) | [x] | Confirmar schema real em 6 meses representativos no *spike* (`P-02`) |
| Risco | A pesquisa preliminar (PDF local) contém inconsistências internas e números de terceiros sobre revisão retroativa em 23/12/2026 | [x] | Auditar datas de modificação e metadados diretamente na origem (`P-01`) |
| Premissa | A base principal de restrições cobre todos os parques e todas as 48 meias-horas do dia (permitindo calcular taxa sobre potencial sem base extra) | [x] | Comparar cobertura mensal no *spike* (`P-03`) |
| Risco | Defasagem de publicação mensal do preço frente à base diária de restrições e variação de convenção de hora (`0..23` vs `1..24`) | [x] | Medir no *spike* (`P-04`) |
| Risco | Ausência de restrição vs comando de corte total e presença de restrições de Parecer de Acesso (`PAR`) geram ambiguidade na classificação de intervalo restrito | [x] | Construir matriz `2×2` de nulidade no *spike* (`P-02`) |

<!-- Gate 1: ../checklists/quality-gates.md#gate-1--enquadramento -->
