# Arquitetura Macro, Metas de Qualidade e Runbook

<!-- Gate 2 / Gate 5 em revisão (Fase 1). Decisões estruturais detalhadas vivem em ./adr/. -->

## Diagrama de Contexto e Módulos

```mermaid
flowchart LR
    ONS["Portal ONS (CKAN + S3)"] --> ING["src/ingestion (httpx + tenacity)"]
    CCEE["Portal CCEE (CKAN + CSV)"] --> ING
    ANEEL["Portal ANEEL (CKAN + SIGA)"] --> ING
    ING --> RAW[("data/raw + manifest.jsonl")]
    ING --> QUAR[("data/quarantine")]
    RAW --> DBT["DuckDB + dbt-duckdb"]
    FIX["data/fixtures (CI offline)"] --> DBT
    DBT --> MART["Marts (Star Schema + SCD2)"]
    MART --> AN["analysis (SQL avancado + grafico)"]
```

## Mapa de Fronteiras e Integrações

| Origem → Destino | Direção | Modo | Tipo de Contrato | Link / Local do Contrato |
| --- | --- | --- | --- | --- |
| Usuário → CLI `src/ingestion` | Entrada | Flags (`argparse`) | Exit codes (`0`, `1`, `2`) + `--help` | Planejado na Fase 2 ([ingestao-idempotente.md](./specs/ingestao-idempotente.md)) |
| ONS / CCEE / ANEEL → `src/ingestion` | Entrada | Lote HTTP (`https`) | `ODCS v3.2.0` *(template ativo até o spike)* | [data-contract-template.yaml](./data/_templates/data-contract-template.yaml) |
| `src/ingestion` → `dbt-duckdb` | Interna | Arquivos locais + `manifest.jsonl` | Esquema `STTM` + `SHA-256` local | [bus-matrix.md](./data/bus-matrix.md) e [sttm-template.csv](./data/_templates/sttm-template.csv) |
| `dbt-duckdb` → `analysis/` | Saída | SQL em `DuckDB` | Tabelas analíticas testadas (`dbt test`) | Planejado na Fase 2 (`marts/`) |

## Requisitos Não Funcionais de Sobrevivência (RNFs)

| ID | Categoria | Condição / Estímulo | Meta Verificável | Como Validar |
| --- | --- | --- | --- | --- |
| `RNF-01` | Custo | Execução normal e CI público da v1 | `R$ 0/mês`, zero cartão de crédito vinculado | Inspeção de dependências e workflow GitHub Actions |
| `RNF-02` | Segurança | URL maliciosa em metadados CKAN, redirect interno ou path traversal | `100%` bloqueado (`https` + allowlist em todo hop + IP global + `is_relative_to`) e zero segredos no repo | Testes unitários com `respx` e `tmp_path` |
| `RNF-03` | Confiabilidade | HTTP `200` com HTML falso, CSV truncado ou erro de rede transitório | Arquivo inválido movido para `data/quarantine/` preservando a última versão íntegra; retry limitado em `429`/`5xx` com `Retry-After` e jitter | Testes unitários simulando falha e reexecução idempotente |
| `RNF-04` | Desempenho | Execução da suíte offline e `dbt build` com fixtures | Download em streaming com teto de bytes (`max_bytes`) e `just verify` completo em até `60 s` | Medição local e tempo do job no GitHub Actions |
| `RNF-05` | Manutenção | Retomada do código após 90 dias sem contexto prévio | Setup local em até `10 min`, núcleo `src/ingestion/` plano com menos de `400` linhas e zero `pyarrow`/`pandas` obrigatórios | Execução limpa via `uv` e revisão de módulos |

## Operação e Runbook Mínimo *(planejado para a Fase 2)*

- **Ambiente e execução:** execução local em Python `3.12` gerenciado por `uv` (e reprodutível via `docker compose`).
- **Variáveis de ambiente previstas (nenhum segredo):** `CURTAILMENT_DATA_DIR`, `CURTAILMENT_TIMEOUT_S`, `CURTAILMENT_MAX_RETRIES`, `DBT_DUCKDB_PATH`, `CURTAILMENT_RAW_DIR`.
- **Recuperação e reprocessamento:** remover o banco `DuckDB` derivado e rodar `dbt build` reconstrói toda a camada analítica; para forçar nova coleta de uma competência específica, usar `--force-refresh`.
- **Logs, erros e quarentena:** erros vão para `stderr` com exit code explícito; arquivos rejeitados ficam isolados em `data/quarantine/` com motivo gravado no `manifest.jsonl`.

## Decisões Estruturais (ADRs)

- Índice de ADRs: [docs/adr/README.md](./adr/README.md)
- Glossário e fronteiras de linguagem: [docs/02-GLOSSARY.md](./02-GLOSSARY.md)
- Referência de qualidade: [checklists/quality-gates.md](../checklists/quality-gates.md)
