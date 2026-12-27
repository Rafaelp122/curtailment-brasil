# Visão do Projeto

<!-- Gate 1 em revisão (Fase 1). Nenhuma linha de código de pipeline existe ainda. -->

## Problema e Contexto

- **Dor atual:** projetos de portfólio em Engenharia de Dados frequentemente usam datasets sintéticos ou limpos demais e ignoram problemas reais de ingestão e modelagem do setor elétrico brasileiro (arquivos Parquet no S3 com `ETag` multipart, CSVs em `latin1` com ponto e vírgula, `ceg` nulo em conjuntos, resolução semi-horária vs horária e snapshots sem histórico retroativo).
- **Impacto se nada for feito:** quem estuda Engenharia de Dados investe semanas em *wrappers* genéricos de API sem demonstrar SQL analítico, modelagem dimensional Kimball, testes de reconciliação nem resultado de negócio compreensível em menos de 1 minuto.
- **Evidência / origem da ideia:** avaliação comparativa realizada antes do bootstrap frente ao pacote `dados-abertos-setor-eletrico` (`diegonerii`, que já pagina e expõe métodos assíncronos em `pandas`), à demanda recorrente de vagas brasileiras por `dbt` + SQL + qualidade de dados e à relevância financeira do *curtailment* (`constrained-off`) de renováveis no Brasil (REN ANEEL nº 1.030/2022 e nº 1.073/2023).

## Usuário / Público-Alvo

- **Usuário principal:** recrutadores técnicos, *hiring managers* e engenheiros de dados brasileiros avaliando um projeto ponta a ponta de portfólio em Engenharia de Dados.
- **Usuários secundários:** analistas do setor elétrico interessados em consultar estimativas auditáveis de energia cortada por submercado e por razão de restrição, além do próprio autor como laboratório prático de `DuckDB`, `dbt-duckdb` e `ODCS v3.2.0`.

## Critérios de Sucesso Mensuráveis

| Métrica | Situação Atual (Baseline) | Meta da v1 | Prazo / Como Medir |
| --- | --- | --- | --- |
| Bytes rebaixados em reexecução idempotente | Baixa 100% dos arquivos em cada execução | `0` bytes promovidos quando o `SHA-256` local não mudou | Log do `manifest.jsonl` em 2 execuções consecutivas |
| Reconciliação de `corte_mwh` nos joins dimensionais | Não verificado (risco de perda silenciosa em `ceg` nulo) | Diferença `≤ 0,001 MWh` entre `int_coff_semi_horario` e `mart_curtailment_mensal` | Teste singular `dbt` rodando em CI |
| Tempo de setup e suíte offline | N/A (repositório em Fase 1) | Setup local em até 10 min e `just verify` offline em até 60 s | Execução limpa em CI (GitHub Actions) |

## Non-Goals (Fora da v1)

- [ ] Integração com sistemas restritos ou autenticados (`SCDE`, `CliqCCEE`, `InfoMercado`, `SINtegre`, `BBCE`).
- [ ] Backfill retroativo do cadastro `SIGA` da ANEEL (a fonte publica apenas o snapshot atual; `SCD Tipo 2` vale apenas de `T0` em diante).
- [ ] Alocação nodal do `PLD` por usina como fato físico ou cálculo do ressarcimento oficial liquidado pela `CCEE` (o projeto entrega estimativa bruta valorada ao `PLD` do submercado).
- [ ] Séries históricas anteriores a 2021 (quando o `PLD` era semanal por patamar, não horário).
- [ ] Biblioteca genérica publicada no PyPI cobrindo todo o catálogo CKAN de ONS, CCEE e ANEEL.
- [ ] Provisionamento em cloud (`GCP`/Terraform), `PySpark`, orquestrador (`Airflow`/`Dagster`) e streaming (`Kafka`) dentro da v1.

## Restrições Solo

- **Orçamento mensal máximo (infra e APIs):** `R$ 0/mês` (execução 100% local e GitHub Actions público, sem cartão de crédito).
- **Tempo disponível por semana / manutenção tolerada:** ritmo solo de 3 a 4 semanas para a v1, mantendo o núcleo de ingestão com menos de 400 linhas para retomada após 90 dias.
- **Prazo-alvo da primeira entrega utilizável:** v1 publicada com gráfico de *curtailment* em MWh e reais, contratos `ODCS v3.2.0` e CI verde após aprovação da Fase 1.
- **Restrições técnicas e legais:** licença MIT; apenas dados públicos abertos; nenhuma dependência obrigatória de `pandas`, `polars` ou `pyarrow` no núcleo `src/ingestion/`; zero dados pessoais (PII) ou dumps brutos no repositório Git.

---

## Aprofundamento *(em revisão)*

### Matriz É / Não É / Faz / Não Faz

| **É** | **Não É** |
| --- | --- |
| Um pipeline analítico ponta a ponta focado em *curtailment* renovável (`ONS` + `CCEE` + `ANEEL`) | Um *wrapper* genérico em Python para todos os datasets CKAN do setor elétrico |
| Um projeto de portfólio com contratos `ODCS v3.2.0`, testes de reconciliação e explicitação de limitações | Uma apuração contábil oficial de ressarcimento `ESS` da `CCEE` |

| **Faz** | **Não Faz** |
| --- | --- |
| Calcula `corte_mwh`, percentual de corte e estimativa bruta em `R$` por submercado e por `cod_razaorestricao` | Não atribui `PLD` individual por usina nem oculta registros com `ceg` nulo |
| Reexecuta cargas com `SHA-256` local, validação de conteúdo e quarentena | Não depende de `ETag` do S3 como prova única de integridade |

### Riscos e Premissas

| Tipo | Descrição | Mais arriscada? | Validação / Ação |
| --- | --- | :---: | --- |
| Premissa | `Restricoes_coff_*` é semi-horário (30 min) e exige fator `0,5` para converter `MWmed` em `MWh` | [x] | Confirmar no *spike* da Fase 2 (`P-02`) |
| Risco | `Conjunto de Usinas`, Tipo III e `MMGD` em `geracao_usina_2_ho` chegam com `ceg` nulo ou `'-'` | [x] | Quantificar no *spike* (`P-03`) e usar `sk_ponto_geracao` com `LEFT JOIN` |
| Premissa | `val_geracaoreferenciafinal` cobre todos os intervalos restritos e diverge apenas quando há ajuste regulatório | [ ] | Medir taxa de nulos no *spike* (`P-02`) e manter coluna de auditoria com `val_geracaoreferencia` |
| Risco | `HEAD`, `ETag` e `Last-Modified` variam entre S3 do ONS, `pda-download.ccee.org.br` e ANEEL | [ ] | Testar cabeçalhos reais no *spike* (`P-01`) e ancorar idempotência em `SHA-256` local |
| Risco | Portais governamentais retornam HTTP `200` com HTML de erro ou rotacionam UUIDs CKAN | [ ] | Especificar detecção anti-HTML e descoberta por slug na spec de ingestão |

<!-- Gate 1: ../checklists/quality-gates.md#gate-1--enquadramento -->
