# Roadmap — Story Map e Fatias Verticais

- **Status:** `Rascunho` <!-- Reavaliar após Gate 2 (retirar Spike e Contratos das fatias verticais). -->

## Espinha Dorsal da Jornada (Backbone)

1. **Etapa 1 — Validar fontes reais:** executar *profiling* nos portais de ONS, CCEE e ANEEL antes de travar schemas.
2. **Etapa 2 — Ingerir com confiabilidade:** baixar os 4 datasets com segurança de rede, idempotência por `SHA-256` e contratos `ODCS v3.2.0`.
3. **Etapa 3 — Transformar e reconciliar:** modelar camadas *Medallion* (`staging` → `intermediate` → `marts`) em `DuckDB` + `dbt-duckdb`.
4. **Etapa 4 — Analisar e publicar:** responder à pergunta de negócio em `MWh` e `R$` com SQL avançado, gráfico no `README.md` e CI offline verde.

## Linha de Corte do MVP (v1 — Fase 2, após aprovação da Fase 1)

| Ordem | Etapa da Espinha | Fatia Vertical (1–3 dias) | Critério de Saída Observável | Issue / Spec |
| --- | --- | --- | --- | --- |
| 1 | Etapa 1 | **Spike real nos 4 datasets** (`Restricoes_coff_*`, `geracao_usina_2_ho`, `PLD_HORARIO`, `SIGA`) | Relatório local respondendo `P-01..P-05` e ADRs `0001`/`0002` promovidos para `Accepted` | [ingestao-idempotente.md](./specs/ingestao-idempotente.md) |
| 2 | Etapa 2 | **Contratos finais `ODCS v3.2.0` + STTM** (12 colunas RFC 4180) | `just check --strict-prose` verde sobre colunas e exemplos reais do *spike* | [bus-matrix.md](./data/bus-matrix.md) |
| 3 | Etapa 2 | **Ingestão plana (`src/ingestion/`)** com `httpx` síncrono, guarda SSRF, anti-HTML-200, quarentena, `manifest.jsonl` e CLI `argparse` | Reexecução pula download com mesmo `SHA-256`; falha cai em quarentena preservando arquivo válido; `pytest` offline verde | [ingestao-idempotente.md](./specs/ingestao-idempotente.md) |
| 4 | Etapa 3 | **Transformação `dbt-duckdb`** com fixtures sintéticas, `SCD Tipo 2` prospectivo do `SIGA`, Star Schema e 3 testes singulares de reconciliação | `dbt build` e `sqlfluff lint` verdes com diferença `≤ 0,001 MWh` no join com `SIGA` | [bus-matrix.md](./data/bus-matrix.md) |
| 5 | Etapa 4 | **SQL avançado + Relatório + Docker + CI** (`CTEs`, *Window Functions*, `EXPLAIN ANALYZE`, gráfico `R$`, `README.md` de 60 s e `check.yml`) | `just verify` offline verde em até 60 s e Gate 6 concluído | [04-ARCHITECTURE.md](./04-ARCHITECTURE.md) |

---

<!-- ======================== LINHA DE CORTE DA v1 ======================== -->

## Estacionamento (Icebox / Pós-v1)

| Ideia / Fatia | Etapa da Espinha | Por que ficou fora da v1 | Quando Revisitar |
| --- | --- | --- | --- |
| Orquestração local com `Dagster` ou `Airflow` (backfill por competência) | Etapa 2 | Não é necessária para provar o núcleo analítico e `dbt` na v1 | Após `main` verde e `README.md` publicado |
| `GCP` Always Free protegido + `Terraform` (`us-central1`, `maximum_bytes_billed`, cleanup Artifact Registry, `WIF/OIDC`, Budget Alert) | Etapa 3 / 4 | Exige cartão de crédito e travas FinOps fora do objetivo `R$ 0` inicial | Quando mirar vagas que exigem cloud em produção |
| Benchmark isolado `DuckDB` vs `Polars` vs `PySpark` no histórico multi-ano de `geracao_usina_2_ho` | Etapa 4 | Usar `Spark` no pipeline principal de poucos GBs seria desperdício de custo | Como módulo comparativo após a v1 |
| Extração de `src/ingestion/` para biblioteca PyPI (`setor-eletrico-dados`) | Etapa 2 | Só se justifica após existir segundo consumidor real | Se surgir novo pipeline consumindo os mesmos conectores |
| Streaming (`Kafka`), `Data Mesh` e `Delta`/`Iceberg` | Etapa 3 / 4 | Fontes oficiais publicam em lote horário ou semi-horário | Fora do domínio deste caso de uso |

<!-- Gate 3: ../checklists/quality-gates.md#gate-3--recorte-e-fatiamento -->
