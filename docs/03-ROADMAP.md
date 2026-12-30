# Roadmap — Story Map e Fatias Verticais

- **Status:** `Aprovado` <!-- Gate 3 aprovado em 2026-12-29 (3 fatias verticais INVEST + mapeamento Medallion × dbt). -->

## Pré-requisitos Concluídos (Fora das Fatias Verticais)

- **Spike real `ONS S3` + `CCEE CKAN`:** concluída em `2026-12-28` — relatório versionado em [2026-12-28-ons-ccee-profiling.md](./spikes/2026-12-28-ons-ccee-profiling.md), respondendo `P-01..P-05`.
- **Contratos `ODCS v3.2.0` + `STTM`:** criados em `docs/data/` com exemplos reais da spike ([bus-matrix.md](./data/bus-matrix.md)), prontos para revisão neste Gate 3.

## Espinha Dorsal da Jornada (Backbone)

1. **Etapa 1 — Ingerir e auditar revisões:** coletar `ONS S3` (`HEAD`/`ETag` gatilho) e `CCEE CKAN` (`GET` direto) com segurança de rede, allowlist explícita e `SHA-256` local (`manifest.jsonl` + `audit_revisions.jsonl`).
2. **Etapa 2 — Transformar e provar invariantes:** modelar **Bronze (`raw`) → Silver (`dbt staging` + `intermediate`) → Gold (`dbt marts`)** em `DuckDB` + `dbt-duckdb` com `SCD Tipo 2` em `snap_pld_limites_aneel` (seed `ANEEL`) e testes automatizados de conservação e covariância.
3. **Etapa 3 — Publicar em nuvem sem resíduo local:** executar em runner efêmero do `GitHub Actions`, publicar snapshot Gold em `GitHub Release` (`data-vYYYY-MM-DD`) e entregar `README.md` executivo legível em `60 s`.

## Linha de Corte do MVP (v1 — 3 Fatias Verticais INVEST)

| Ordem | Etapa da Espinha | Fatia Vertical (1–3 dias) | Critério de Saída Observável | Spec / Contrato |
| --- | --- | --- | --- | --- |
| 1 | Etapa 1 | **Ingestão idempotente e trilha de revisões (`src/ingestion/`)** — `httpx` + `tenacity`, allowlist `25`/`6`, SSRF/redirect/IP global, anti-HTML-200, `max_bytes = 50 MB`, quarentena, `manifest.jsonl`, `audit_revisions.jsonl` e CLI `argparse` | Reexecução sem mudança pula download no ONS (`HEAD`/`304`); mudança simulada de `SHA-256` grava entrada em `audit_revisions.jsonl`; falha vai para `data/quarantine/` preservando arquivo íntegro; `pytest` offline verde | [ingestao-idempotente.md](./specs/ingestao-idempotente.md) + [bronze-manifest.odcs.yaml](./data/contracts/bronze-manifest.odcs.yaml) + [audit-revisions.odcs.yaml](./data/contracts/audit-revisions.odcs.yaml) |
| 2 | Etapa 2 | **Camada `DuckDB` + `dbt-duckdb` + `SQLFluff` + invariantes** — seed `ANEEL` (`2024–2026`, já confirmado em `02-GLOSSARY.md`) + `dbt snapshot` (`SCD2` em `snap_pld_limites_aneel`), modelos **Silver** (`staging` + `intermediate`) → **Gold** (`marts`), fixtures sintéticas offline em `tests/fixtures/` e `6` testes singulares obrigatórios + limite `ANEEL` (`ADR 0002`) | `dbt build`, `sqlfluff lint` e `pytest` offline verdes em até `60 s`, com `COVAR_POP` dentro de `rtol=1e-9, atol=1e-3`, `has_telemetry_gap` preservado como `NULL` na Silver e `has_pld = TRUE` em `100%` dos meses fechados | [bus-matrix.md](./data/bus-matrix.md) + [gold-curtailment-hourly.odcs.yaml](./data/contracts/gold-curtailment-hourly.odcs.yaml) + [gold-aggregation-error.odcs.yaml](./data/contracts/gold-aggregation-error.odcs.yaml) |
| 3 | Etapa 3 | **Execução em nuvem (`GitHub Actions` + `Release`) e vitrine executiva** — workflow `workflow_dispatch` (carrega `manifest.jsonl` da Release anterior, sobe quarentena em falha), publicação dos Parquets Gold + `manifest.jsonl` + `audit_revisions.jsonl` + `SHA256SUMS.txt` em `data-vYYYY-MM-DD`, relatório em `analysis/` e `README.md` de `60 s` | Execução real limpa no GitHub Actions publica a primeira Release `data-vYYYY-MM-DD` com zero arquivos residuais locais e validação de soma/covariância aprovada | [04-ARCHITECTURE.md](./04-ARCHITECTURE.md) |

> *Status vivo de execução:* após aprovação do Gate 3, o acompanhamento diário migra exclusivamente para as Issues (`vertical-slice.yml`, `bug.yml`).

---

<!-- ======================== LINHA DE CORTE DA v1 ======================== -->

## Estacionamento (Icebox / Pós-v1)

| Ideia / Evolução | Etapa da Espinha | Por que ficou fora da v1 | Quando Revisitar |
| --- | --- | --- | --- |
| Bot agendado de alerta via Issue (`schedule: cron` + `gh issue create`) sobre revisões ONS/CCEE | Etapa 1 / 3 | Reexecução sob demanda basta na v1; exige validação prévia de retry a IP americano no Actions | `v1.1` (logo após a 1ª Release verde) |
| Matriz de sensibilidade (`5%–30%`), Preço/Fator de Captura e índice de severidade de domingo | Etapa 3 | Expansão analítica fora do núcleo mínimo de erro de perfil horário | `v1.1` |
| Proxies regulatórios: Regime 1 (franquia em minutos — `num_minutos_*` já confirmados desde `2021_10`), Regime 2 (`Lei 15.269`/`Portaria 140` + IPCA) e Regime 3 (`NT 183/2026`) | Etapa 2 / 3 | Exigem premissas jurídicas e dados fora da v1 (`01-VISION.md` Non-Goals) | `v1.1` / `v2` |
| Bases complementares: `geracao_usina_2_ho` (`Tipo III` e `MMGD`), `SIGA/ANEEL` (`ceg` ausente em `92,81%–93,85%` na base principal), `*_detail_tm` (`888,3 MB`) e `intrasemihora` (`23,0 MB` EOL + `5,8 MB` UFV em Parquet) | Etapa 1 / 2 | Não alteram o resultado centralizado da v1 (`99,6%` EOL / `99,3%` UFV já cobertos) | `v2` |
| Módulo opcional `infra/terraform/` (GCP Cloud Storage + Cloud Run Job + Scheduler + IAM mínimo, validado com `terraform validate`) ou repo consumidor `seb-data-platform` | Etapa 3 | Nuvem real exige cartão de crédito (conflita com `R$ 0` sem cartão na v1) e evita IaC nunca aplicada | Quando decidir vincular cartão com Budget Alert |
| Dashboard web interativo consumindo diretamente o Parquet Gold da Release | Etapa 3 | Relatório + `README.md` de `60 s` atendem à meta executiva da v1 | Pós-`v1.1` |
| Orquestração dedicada (`Dagster`/`Airflow`), `PySpark`, `Kafka`, `Data Mesh` e `Delta`/`Iceberg` | Etapa 1 / 2 | Volume (`~255 MB`) e publicação em lote não justificam cluster nem streaming | Fora do escopo atual |

<!-- Gate 3: ../checklists/quality-gates.md#gate-3--recorte-e-fatiamento -->
