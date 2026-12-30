# Arquitetura Macro, Metas de Qualidade e Runbook

- **Status:** `Aprovado` <!-- Gate 2 aprovado em 2026-12-28 (GitHub Actions + Releases; pós-spike real). -->

## Diagrama de Contexto e Módulos

Execução oficial da v1 em **runner efêmero do GitHub Actions** (zero arquivos residuais na máquina local) com publicação na **GitHub Release** (`data-vYYYY-MM-DD`).

```mermaid
flowchart LR
    ONS["ONS S3 Público (Parquet / HEAD+ETag)"] --> GHA["GitHub Actions Runner (src/ingestion)"]
    CCEE["CCEE via asymptora/dados (Release .csv.gz + SHA-256)"] --> GHA
    PREV["Release anterior (manifest.jsonl)"] --> GHA
    GHA --> RAW[("Bronze: data/raw + manifest.jsonl + audit_revisions.jsonl")]
    GHA --> QUAR[("Artifact de quarentena em falha")]
    SEED["Seed ANEEL (Limites PLD, Git)"] --> SIL["Silver: DuckDB + dbt (staging + intermediate)"]
    RAW --> SIL
    FIX["tests/fixtures (CI offline)"] --> SIL
    SIL --> GOLD["Gold: dbt marts (Fatos + Marts + SCD2)"]
    GOLD --> REL["GitHub Release (Parquet Gold + manifest + SHA256SUMS)"]
    REL --> AN["analysis (relatório + README 60s)"]
```

### Mapeamento Explícito das Camadas (`Medallion` × `dbt`)

| Camada Medallion | Equivalente no Projeto (`dbt` / Python) | Papel | Contrato / Qualidade |
| --- | --- | --- | --- |
| **Bronze (`raw`)** | `src/ingestion/` (`data/raw/` + `manifest.jsonl` + `audit_revisions.jsonl`) | Cópia fiel das fontes ONS/CCEE, validada por `SHA-256`, segurança HTTP e allowlist `25`/`6`. | `ODCS` + `STTM` (`bronze_manifest` e `audit_revisions`) |
| **Silver (`staging` + `intermediate`)** | `dbt/models/staging/` (`stg_ons_curtailment`, `stg_ccee_pld_horario`) e `dbt/models/intermediate/` (`int_curtailment_hourly`) | Limpeza, `din_instante` naive já em `America/Sao_Paulo` (sem conversão UTC→BRT), `SUBMERCADO → N/NE/SE/S`, `is_restricted`, `has_telemetry_gap`, `GNRaf × 0,5`, `SUM()` de `30 min → 1 h` e `LEFT JOIN` com `PLD` (`has_pld`). | Testes `dbt` (sem YAML `ODCS` separado — Opção A) |
| **Gold (`marts`)** | `dbt/models/marts/` (`gold_curtailment_hourly`, `gold_aggregation_error`) + `dbt/snapshots/` (`SCD2` apenas em `snap_pld_limites_aneel`) | Tabelas finais prontas para consumo analítico e exportação em Parquet na GitHub Release. | `ODCS` + `STTM` (`gold_*`) + testes `dbt` |

## Módulos Internos Previstos (`src/ingestion/` — Escopo S plano)

Sem `adapters/`, sem `RepositoryPort` e sem `StateStoreProtocol`:

| Módulo | Responsabilidade Única |
| --- | --- |
| `config.py` | Configuração via variáveis de ambiente, allowlist de hosts e allowlists explícitas de colunas (`25` ONS, `6` CCEE). |
| `http.py` | Cliente `httpx` com `https` obrigatório, validação de redirect e IP global, `Retry-After` com backoff e jitter, streaming com `max_bytes` e rejeição de HTML `200`. |
| `manifest.py` | Leitura e escrita append-only de `manifest.jsonl` e detecção de divergência (`audit_revisions.jsonl`). |
| `storage.py` | Validação de path (`is_relative_to`), gravação atômica (`.tmp` + `os.replace`), cálculo de `SHA-256` em stream, validação estrutural via `DuckDB` e quarentena. |
| `sources.py` | Listagem do bucket S3 do ONS (`HEAD` como gatilho via `ETag`/`LastModified`) e resolução do espelho `asymptora/dados` (`estado/ccee.json` + `.csv.gz` com `SHA-256` conferido). |
| `cli.py` | Interface `argparse` (`sync`, `--source`, `--competencia`, `--force-refresh`) com exit codes `0`, `1` e `2`. |

## Mapa de Fronteiras e Integrações

| Origem → Destino | Direção | Modo | Tipo de Contrato | Link / Local do Contrato |
| --- | --- | --- | --- | --- |
| GitHub Actions / Usuário → CLI `src/ingestion` | Entrada | Flags (`argparse`) | Exit codes (`0`, `1`, `2`) + `--help` | [ingestao-idempotente.md](./specs/ingestao-idempotente.md) |
| ONS S3 (`ons-aws-prod-opendata.s3.amazonaws.com`) → `src/ingestion` | Entrada | Lote HTTPS (`HEAD` gatilho + `GET` Parquet) | Allowlist explícita de `25` colunas + `bronze_manifest` | [bronze-manifest.odcs.yaml](./data/contracts/bronze-manifest.odcs.yaml) · [audit-revisions.odcs.yaml](./data/contracts/audit-revisions.odcs.yaml) |
| CCEE via espelho `asymptora/dados` (`raw.githubusercontent.com` + `github.com` / `release-assets.githubusercontent.com`) → `src/ingestion` | Entrada | Lote HTTPS (`estado/ccee.json` + `GET` `.csv.gz` original da CCEE, `CC BY 4.0` / `MIT`) | Allowlist explícita de `6` colunas + descompressão limitada a `max_bytes` + `SHA-256` vs `estado/ccee.json` + `bronze_manifest` | [bronze-manifest.odcs.yaml](./data/contracts/bronze-manifest.odcs.yaml) · [audit-revisions.odcs.yaml](./data/contracts/audit-revisions.odcs.yaml) |
| Seed ANEEL (`dbt/seeds/`) → `dbt-duckdb` | Interna | CSV versionado no Git | `dbt test` + `dbt snapshot` (`SCD Tipo 2`, apenas `snap_pld_limites_aneel`) | [02-GLOSSARY.md](./02-GLOSSARY.md#referência-regulatória-mínima) |
| `src/ingestion` → `dbt-duckdb` | Interna | Arquivos em `data/raw/<source>/<competencia>/` + `manifest.jsonl` *(no CI offline: `tests/fixtures/dbt/`)* | Esquema `STTM` + metadados `local_sha256`/`schema_hash`/`row_count` validados em `resolve_manifest_files` (rechecagem dos bytes em disco fica para o workflow da Fatia 3) + leitura guiada pelo último registro íntegro | [bus-matrix.md](./data/bus-matrix.md) |
| `dbt-duckdb` → GitHub Releases e `analysis/` | Saída | Parquet Gold + `manifest.jsonl` + `audit_revisions.jsonl` + `SHA256SUMS.txt` | `dbt test` + `pytest` + `SQLFluff` | [01-VISION.md](./01-VISION.md) |

### Comportamentos Reais Verificados na Spike ([relatório](./spikes/2026-12-28-ons-ccee-profiling.md))

- **ONS S3:** `63` Parquets eólicos (`210,1 MB`, `2021_10`–`2026_12`, `6/63` `ETag` multipart `-2`) e `33` fotovoltaicos (`38,0 MB`, `2024_04`–`2026_12`, `0/33` multipart). `HEAD` retorna `200`, `If-None-Match` retorna `304`, e `LastModified = 2026-12-23` aparece em `60/60` eólicos e `30/30` solares até `2026-09`.
- **CCEE (`asymptora/dados`):** no smoke real de `2026-12-30` (`run 52681966641`), `dadosabertos.ccee.org.br` e `pda-download.ccee.org.br` retornaram `HTTP/2 403` da Akamai CDN (`akamai-grn`) para clientes HTTP não-navegador. A ingestão passou a ler `estado/ccee.json` e os `.csv.gz` brutos originais da CCEE publicados em Releases de `asymptora/dados` (`MIT` / `CC BY 4.0`), validando `max_bytes` na descompressão e conferindo `SHA-256` local contra `estado/ccee.json`.
- **Join ONS × CCEE:** `din_instante` do ONS é `TIMESTAMP` naive já em `America/Sao_Paulo` (**não** converter de UTC para BRT). `LEFT JOIN` defensivo em `(id_subsistema, data_hora_brt)` (`CAST(HORA AS INTEGER)` cobrindo `'00'` e `'0'`, `SUBMERCADO` mapeado para `N`/`NE`/`SE`/`S`) com flag `has_pld`; teste singular exige `100%` de cobertura nos meses fechados.
- **Schema drift e nulos:** allowlist explícita das `25` colunas do ONS (sem `union_by_name=true` cego) e flag `has_telemetry_gap` quando intervalo restrito traz `GNRaf` e `Geração de Referência Final` nulos (`0,43%` a `21,63%` por motivo nas amostras da spike).

## Requisitos Não Funcionais de Sobrevivência (RNFs)

| ID | Categoria | Condição / Estímulo | Meta Verificável | Como Validar |
| --- | --- | --- | --- | --- |
| `RNF-01` | Custo | Execução no GitHub Actions, CI offline e publicação de Releases da v1 | `R$ 0/mês`, zero cartão de crédito vinculado (repositório público no GitHub com Actions grátis) | Inspeção de dependências e workflows GitHub Actions |
| `RNF-02` | Segurança | URL maliciosa em metadados CKAN, redirect interno ou *path traversal* | `100%` bloqueado (`https` + allowlist de hosts em todo redirect + IP global + `is_relative_to`) e zero segredos ou PII no repo | Testes unitários com `respx` e `tmp_path` |
| `RNF-03` | Confiabilidade | HTTP `200` com HTML falso, CSV/Parquet truncado, coluna fora da allowlist ou falha `429`/`5xx` (inclusive throttling a IP americano no Actions) | Arquivo inválido movido para `data/quarantine/` preservando a última versão íntegra; retry limitado com `Retry-After` e jitter; gravação atômica (`.tmp` + `os.replace`); identidade via `SHA-256` local | Testes unitários de falha, smoke real no GitHub Actions e reexecução idempotente |
| `RNF-04` | Desempenho | Download em streaming e execução offline de CI (`pytest`, `SQLFluff`, `dbt build` em fixtures) | Teto configurável de bytes por arquivo (`50 MB` padrão na v1; maior Parquet v1 tem `5,7 MB`) e suíte offline completa em até `60 s` | Medição local e tempo do job no GitHub Actions |
| `RNF-05` | Manutenção | Retomada do código após `90` dias sem contexto prévio | Setup em até `10 min` via `uv sync --locked --extra analytics` (Python `3.12` via `.python-version`, local ou Codespaces); `src/ingestion/` plano (`742` linhas após espelho `asymptora/dados` `.csv.gz` com `gunzip_bounded`) e zero `pandas`, `polars` ou `pyarrow` diretos em `[project].dependencies` | Execução limpa via `uv` e revisão de módulos |

## Operação e Runbook Mínimo

- **Ambiente oficial de execução:** workflow do **GitHub Actions** ([publish-release.yml](../.github/workflows/publish-release.yml), `workflow_dispatch` manual na v1 com `dry_run` e `force_refresh`; agenda semanal opcional na `v1.1`). Execução local em Python `3.12` + `uv` permanece suportada como fallback de desenvolvimento.
- **Verificação pré-`dbt`, exportação e relatório:** [publish_pipeline.py](../scripts/publish_pipeline.py) executa `verify-raw` (revalida `SHA-256` em disco, bloqueia `status=quarantined` na execução ativa e detecta renomeação remota com `status=skipped`), `export-release` (exporta Parquets Gold com `ZSTD`, valida invariantes `ODCS`, omite `audit_revisions.jsonl` se `0` bytes para evitar `HTTP 400` no GitHub Releases, gera `SHA256SUMS.txt` e `release_summary.md`) e `render-report` (gera [analysis/README.md](../analysis/README.md) a partir da Release publicada).
- **Primeira execução real (`2026-12-30`):** workflow `publish-release.yml` (`run 52751424819`) concluiu em **`1m11s`**, processando `102` recursos (`63` EOL + `33` UFV + `6` CCEE, `0` em quarentena, `0` revisões) e publicando `data-v2026-12-30` (`8.815.983` linhas horárias, `gold_curtailment_hourly.parquet` `96 MB` ZSTD, `gold_aggregation_error.parquet` `15 KB`).
- **Targets `dbt` e leitura guiada pelo `Manifest`:** executar sempre a partir da raiz do repositório. O target `ci` (padrão offline) lê `tests/fixtures/dbt/raw/` guiado por `tests/fixtures/dbt/manifest.jsonl` (`dbt/target/curtailment.duckdb`); o target `prod` exige `mkdir -p data` prévio (o `DuckDB` não cria diretório pai) e `--vars` explícito apontando `manifest_path` e `raw_dir` para produção (a macro `resolve_manifest_files` bloqueia `tests/fixtures` em `prod`). A macro valida campos obrigatórios (`local_sha256`, `schema_hash`, `row_count`), bloqueia curingas `glob` (`*`, `?`, `[`, `]`) e seleciona apenas o último registro `ok` ou `revised` por `(source, competencia)` — no ONS pelo basename de `source_url`, na CCEE por `pld_horario_<competencia>.csv`. *(Pré-requisito da Fatia 3: revalidar `SHA-256` em disco pré-`dbt` e tratar renomeação remota com `status=skipped` ou redirect ONS em `sources.py`.)*
- **Estado entre execuções efêmeras:** o workflow baixa `manifest.jsonl` da última Release (`data-v*`) antes da coleta, compara os novos `SHA-256`, grava eventuais divergências em `audit_revisions.jsonl` e publica o novo `manifest.jsonl` junto aos Parquets Gold.
- **Variáveis de ambiente previstas (nenhum segredo):** `CURTAILMENT_DATA_DIR`, `CURTAILMENT_RAW_DIR`, `CURTAILMENT_TIMEOUT_S`, `CURTAILMENT_MAX_RETRIES`, `CURTAILMENT_MAX_BYTES`, `DBT_DUCKDB_PATH`.
- **Recuperação e reprocessamento:** cada execução parte de workspace limpo e reconstrói `DuckDB` + `dbt build`; para forçar nova coleta de uma competência, usar `--force-refresh`.
- **Logs, erros e quarentena:** erros vão para `stderr` com exit code explícito (`0`, `1`, `2`); em falha no Actions, arquivos rejeitados em `data/quarantine/` sobem como artifact temporário de diagnóstico com motivo registrado no `manifest.jsonl`.
- **Evoluções estacionadas (`v1.1` / Icebox):** bot agendado de alerta via Issue (`schedule: cron` + `gh issue create`) e módulo opcional `infra/terraform/` (fora da v1 para manter zero cartão de crédito e evitar IaC não aplicada).

## Decisões Estruturais (ADRs)

- Índice de ADRs: [docs/adr/README.md](./adr/README.md)
- Glossário e referência regulatória: [docs/02-GLOSSARY.md](./02-GLOSSARY.md)
- Evidência da spike: [docs/spikes/2026-12-28-ons-ccee-profiling.md](./spikes/2026-12-28-ons-ccee-profiling.md)
- Referência de qualidade: [checklists/quality-gates.md](../checklists/quality-gates.md)
