# 0001 — DuckDB e manifest SHA-256 sem pyarrow no núcleo

- **Status:** `Proposed`
- **Data:** 2026-12-26

## Contexto e Problema

Os portais do setor elétrico combinam arquivos Parquet no S3 do ONS (com `ETag` multipart `-N`, que não corresponde ao MD5 puro do arquivo) e CSVs brasileiros em `latin1` com separador `;` e vírgula decimal (`CCEE` e `ANEEL`). Precisamos manter o núcleo `src/ingestion/` enxuto (`RNF-05`), garantir idempotência real entre execuções e evitar dependências pesadas duplicadas apenas para converter ou validar arquivos.

## Motivadores (Decision Drivers)

- `RNF-01` (Custo `R$ 0/mês`), `RNF-03` (Confiabilidade / idempotência / quarentena) e `RNF-05` (Manutenção) em [04-ARCHITECTURE.md](../04-ARCHITECTURE.md).
- Guardrail de `AGENTS.md`: núcleo plano sem `pyarrow`, `pandas` nem `polars` obrigatórios e sem `StateStoreProtocol`.

## Opções Consideradas

- **Opção A (proposta):** `src/ingestion/` usa apenas `httpx` + `tenacity` + `manifest.jsonl` append-only com `SHA-256` local calculado no stream; o `DuckDB` (já presente na camada analítica) valida CSV/Parquet nativamente e faz toda a leitura *Medallion* via `dbt-duckdb`.
- **Opção B:** `pyarrow` ou `pandas` obrigatórios no núcleo Python, persistência em `SQLite` e `JSON` em paralelo e comparação de `ETag` HTTP como critério principal de skip.

## Decisão e Justificativa

Propomos **Opção A**, porque elimina `pyarrow`/`pandas`/`polars` do núcleo de ingestão, substitui dois armazenamentos redundantes (`SQLite` + `JSON`) por um único log imutável (`manifest.jsonl`) que acumula estado e linhagem, e evita falsos positivos ou negativos causados por `ETag` multipart no S3 ou por proxies da CCEE e ANEEL.

## Consequências

- **Boas:** menos dependências em `src/ingestion/`, auditoria natural por linha no `manifest.jsonl`, leitura nativa de `;` / `latin1` / vírgula decimal e Parquet no `DuckDB`.
- **Ruins / Trade-offs:** para validar conteúdo baixado em `storage.py`, o extra `[analytics]` (`duckdb`) precisa estar instalado; `manifest.jsonl` não é indicado para escrita concorrente (mitigado por concorrência `1` na v1); eventual reuso como biblioteca leve fora deste repo exigirá manter a validação desacoplada do runner `dbt`.

## Como Verificar (Confirmation)

- Inspecionar `[project].dependencies` em `pyproject.toml` (somente `httpx` e `tenacity` na Fase 2).
- Teste `test_second_sync_same_sha256_skips_download` simulando `ETag` multipart diferente (`abc-2` vs `xyz-3`) com mesmo conteúdo e verificando `status == "skipped"`.
- Confirmar no *spike* (`P-01`) o comportamento real de `HEAD` e `ETag` nos 3 portais antes de promover este ADR para `Accepted`.
